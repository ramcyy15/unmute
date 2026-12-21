"""Sign classifiers the live recognizer can use.

  OursClassifier    our model trained on PopSign v2.1 (models/sign_classifier.pt), 37 signs + NO_SIGN
  KaggleClassifier  the winning model of Google's Kaggle "ASL Signs" competition (MIT license,
                    huggingface.co/sign/kaggle-asl-signs-1st-place), 250 signs, no NO_SIGN class

Both receive the recent frames as (time, our_points, kaggle_points) and return (label, prob).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .features import WINDOW, resample, to_features
from .landmarks import ROOT

NONE = "none"
KAGGLE_DIR = ROOT / "models" / "external" / "kaggle_islr_1st"
KAGGLE_URL = "https://huggingface.co/sign/kaggle-asl-signs-1st-place/resolve/main/"

# Kaggle signs useful in a class or meeting (its 250 signs are mostly children's words:
# animals, toys, food). Pass vocab="all" to allow every sign.
KAGGLE_CONVERSATION = [
    "hello", "bye", "yes", "no", "please", "thankyou", "wait", "finish", "not", "hear", "listen",
    "see", "look", "say", "talk", "think", "same", "where", "who", "why", "later", "now", "time",
    "tomorrow", "yesterday", "morning", "night", "sick", "fine", "happy", "sad", "mad", "sleepy",
    "hungry", "thirsty", "home", "go", "stay", "have", "haveto", "like", "will", "can", "find",
    "give", "make", "open", "close", "read", "minemy", "weus", "hesheit", "yourself", "person",
    "every", "many", "first", "because", "if", "for", "before", "after", "better", "bad", "loud",
    "quiet", "fast", "water", "food", "store", "callonphone",
]


class OursClassifier:
    name = "ours"
    window_s = WINDOW / 30.0  # training clips were 30 fps

    def __init__(self, path: Path = ROOT / "models" / "sign_classifier.pt"):
        import torch

        from .model import load_checkpoint

        torch.set_num_threads(2)
        self._torch = torch
        self.model, self.labels, _ = load_checkpoint(path)

    def classify(self, recent: list[tuple[float, np.ndarray, np.ndarray]]) -> tuple[str, float] | None:
        if len(recent) < 4:
            return None
        frames = np.stack([p for _, p, _ in recent])
        span = recent[-1][0] - recent[0][0]
        # Resample by time so the window always covers ~window_s seconds at 30 fps.
        n = max(2, int(round(span / self.window_s * WINDOW)))
        frames = resample(frames, n)
        if n < WINDOW:  # not enough history yet: pad the start with "nothing detected"
            frames = np.concatenate([np.full((WINDOW - n, *frames.shape[1:]), np.nan, np.float32), frames])
        x = self._torch.from_numpy(to_features(frames[-WINDOW:]))[None]
        with self._torch.no_grad():
            probs = self._torch.softmax(self.model(x), dim=1)[0].numpy()
        i = int(probs.argmax())
        return self.labels[i], float(probs[i])


class KaggleClassifier:
    name = "kaggle"
    window_s = 1.5  # it was trained on whole clips; ~1.5 s holds one sign at a normal pace

    def __init__(self, vocab: str | list[str] = "conversation"):
        from ai_edge_litert.interpreter import Interpreter

        ensure_kaggle_model()
        index = json.loads((KAGGLE_DIR / "sign_to_prediction_index_map.json").read_text())
        names = [None] * len(index)
        for sign, i in index.items():
            names[i] = sign
        allowed = names if vocab == "all" else [s for s in (KAGGLE_CONVERSATION if vocab == "conversation" else vocab)
                                                if s in index]
        self.labels = allowed + [NONE]
        self._idx = np.array([index[s] for s in allowed])
        self._run = Interpreter(str(KAGGLE_DIR / "model.tflite")).get_signature_runner()

    def classify(self, recent: list[tuple[float, np.ndarray, np.ndarray]]) -> tuple[str, float] | None:
        if len(recent) < 4:
            return None
        frames = np.stack([k for _, _, k in recent])
        span = recent[-1][0] - recent[0][0]
        frames = resample(frames, max(4, int(round(span * 30))))  # it was trained on ~30 fps video
        logits = self._run(inputs=frames.astype(np.float32))["outputs"][self._idx]
        probs = np.exp(logits - logits.max())
        probs /= probs.sum()  # probability among the allowed signs only
        i = int(probs.argmax())
        return self.labels[i], float(probs[i])


def ensure_kaggle_model() -> None:
    """Download the Kaggle 1st-place model (11 MB) into models/external/ if it is missing."""
    import urllib.request

    for f in ("model.tflite", "sign_to_prediction_index_map.json"):
        path = KAGGLE_DIR / f
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            print(f"Downloading {f} ...")
            urllib.request.urlretrieve(KAGGLE_URL + f, path)


def make_classifier(name: str):
    if name == "ours":
        return OursClassifier()
    if name == "kaggle":
        return KaggleClassifier()
    if name == "kaggle-all":
        return KaggleClassifier(vocab="all")
    raise ValueError(f"unknown model {name!r}: use ours, kaggle or kaggle-all")
