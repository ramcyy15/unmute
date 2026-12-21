"""Live sign recognition: webcam frames -> stable glosses -> sentences.

How a sentence is formed:
  1. Every frame goes through MediaPipe Holistic (landmarks.py).
  2. A few times per frame-batch, the last ~1.07 s of frames is resampled to 32 frames
     (the model was trained on 30 fps clips; the live camera may run slower) and classified.
  3. A sign is accepted only after it wins several evaluations in a row with enough
     confidence. The same sign is not repeated until something else is seen in between.
  4. When the hands rest (NO_SIGN or no hands) for `pause_s`, the buffered glosses are
     flushed as one sentence and spoken.
Push-to-Sign: while `active` is False nothing is recognized and the buffer stays empty,
so ordinary movement can never speak into a call.
"""
from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np
import torch

from .features import WINDOW, resample, to_features
from .landmarks import ROOT, create_landmarker, frame_to_points, hand_present
from .model import load_checkpoint

NONE = "none"
WINDOW_S = WINDOW / 30.0  # training clips were 30 fps


@dataclass
class RecognizerConfig:
    threshold: float = 0.6        # min probability to count a prediction
    stable_evals: int = 3         # consecutive agreeing evaluations to accept a sign
    eval_every_s: float = 0.07    # how often to run the classifier
    pause_s: float = 0.9          # hands resting this long ends the sentence
    max_glosses: int = 8          # flush early if a sentence gets this long


@dataclass
class State:
    """What the UI shows."""
    active: bool = False
    hands_visible: bool = False
    top_label: str = NONE
    top_prob: float = 0.0
    glosses: list[str] = field(default_factory=list)
    last_sentence: str = ""
    fps: float = 0.0


class SignRecognizer:
    def __init__(self, model_path: Path = ROOT / "models" / "sign_classifier.pt",
                 config: RecognizerConfig | None = None,
                 on_sentence: Callable[[list[str]], None] | None = None,
                 on_glosses: Callable[[list[str]], None] | None = None):
        """on_sentence(glosses): a finished sentence. on_glosses(glosses): called each time a
        sign is added, so the caller can start preparing the speech before the pause ends."""
        self.cfg = config or RecognizerConfig()
        self.on_glosses = on_glosses
        self.model, self.labels, _ = load_checkpoint(model_path)
        torch.set_num_threads(2)
        self.landmarker = create_landmarker()
        self.on_sentence = on_sentence
        self.state = State()
        self._frames: deque[tuple[float, np.ndarray]] = deque()
        self._t0 = time.monotonic()
        self._last_eval = 0.0
        self._streak_label, self._streak = NONE, 0
        self._last_emitted = NONE
        self._last_activity = time.monotonic()
        self._fps_times: deque[float] = deque(maxlen=30)
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ control
    def set_active(self, active: bool) -> None:
        with self._lock:
            if self.state.active and not active:
                self._flush()  # releasing Push-to-Sign ends the sentence
            self.state.active = active
            self._reset_streak()

    def clear(self) -> None:
        with self._lock:
            self.state.glosses.clear()
            self._reset_streak()

    def _reset_streak(self) -> None:
        self._streak_label, self._streak, self._last_emitted = NONE, 0, NONE

    # ------------------------------------------------------------------ frames
    def process(self, frame_bgr: np.ndarray) -> State:
        now = time.monotonic()
        points = frame_to_points(self.landmarker, frame_bgr, int((now - self._t0) * 1000))
        with self._lock:
            self._fps_times.append(now)
            if len(self._fps_times) > 1:
                self.state.fps = (len(self._fps_times) - 1) / (self._fps_times[-1] - self._fps_times[0])
            self._frames.append((now, points))
            while self._frames and now - self._frames[0][0] > WINDOW_S * 1.5:
                self._frames.popleft()
            self.state.hands_visible = bool(hand_present(points[None])[0])

            if not self.state.active:
                self.state.top_label, self.state.top_prob = NONE, 0.0
                return self.state
            if now - self._last_eval >= self.cfg.eval_every_s:
                self._last_eval = now
                self._evaluate(now)
            if self.state.glosses and now - self._last_activity > self.cfg.pause_s:
                self._flush()
            return self.state

    def _window(self, now: float) -> np.ndarray | None:
        recent = [(t, p) for t, p in self._frames if now - t <= WINDOW_S]
        if len(recent) < 4:
            return None
        frames = np.stack([p for _, p in recent])
        span = recent[-1][0] - recent[0][0]
        # Resample by time so the window always covers ~WINDOW_S seconds at 30 fps.
        n = max(2, int(round(span / WINDOW_S * WINDOW)))
        frames = resample(frames, n)
        if n < WINDOW:  # not enough history yet: pad the start with "nothing detected"
            pad = np.full((WINDOW - n, *frames.shape[1:]), np.nan, np.float32)
            frames = np.concatenate([pad, frames])
        return frames[-WINDOW:]

    def _evaluate(self, now: float) -> None:
        win = self._window(now)
        if win is None:
            return
        if hand_present(win[-8:]).sum() == 0:
            label, prob = NONE, 1.0
        else:
            with torch.no_grad():
                probs = torch.softmax(self.model(torch.from_numpy(to_features(win))[None]), dim=1)[0].numpy()
            i = int(probs.argmax())
            label, prob = self.labels[i], float(probs[i])
        self.state.top_label, self.state.top_prob = label, prob

        if label != NONE and prob >= self.cfg.threshold:
            self._last_activity = now
            if label == self._streak_label:
                self._streak += 1
            else:
                self._streak_label, self._streak = label, 1
            if self._streak == self.cfg.stable_evals and label != self._last_emitted:
                self.state.glosses.append(label)
                self._last_emitted = label
                if len(self.state.glosses) >= self.cfg.max_glosses:
                    self._flush()
                elif self.on_glosses:
                    self.on_glosses(list(self.state.glosses))  # must be quick (e.g. Speaker.prepare)
        else:
            if self.state.hands_visible and label != NONE:
                self._last_activity = now  # still moving, just not sure yet
            self._streak_label, self._streak = NONE, 0
            if label == NONE:
                self._last_emitted = NONE  # allow the same sign again after a rest

    def _flush(self) -> None:
        glosses = list(self.state.glosses)
        self.state.glosses.clear()
        self._reset_streak()
        if glosses and self.on_sentence:
            threading.Thread(target=self.on_sentence, args=(glosses,), daemon=True).start()

    def close(self) -> None:
        self.landmarker.close()
