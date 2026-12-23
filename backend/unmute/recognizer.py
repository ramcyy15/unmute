"""Live sign recognition: webcam frames -> stable glosses -> sentences.

How a sentence is formed:
  1. Every frame goes through MediaPipe Holistic (landmarks.py).
  2. Several times a second, the last ~1-1.5 s of frames goes to the chosen classifier
     (classifiers.py: our model or the Kaggle 1st-place model).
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
from typing import Callable

import numpy as np

from .classifiers import NONE, make_classifier
from .landmarks import create_landmarker, frame_to_both, hand_present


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
    def __init__(self, model: str = "kaggle",
                 config: RecognizerConfig | None = None,
                 on_sentence: Callable[[list[str]], None] | None = None,
                 on_glosses: Callable[[list[str]], None] | None = None):
        """on_sentence(glosses): a finished sentence. on_glosses(glosses): called each time a
        sign is added, so the caller can start preparing the speech before the pause ends."""
        self.cfg = config or RecognizerConfig()
        self.on_glosses = on_glosses
        self.classifier = make_classifier(model)  # "ours", "kaggle" or "kaggle-all" (classifiers.py)
        self.landmarker = create_landmarker()
        self.on_sentence = on_sentence
        self.state = State()
        self._frames: deque[tuple[float, np.ndarray, np.ndarray]] = deque()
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
        points, kaggle = frame_to_both(self.landmarker, frame_bgr, int((now - self._t0) * 1000))
        with self._lock:
            self._fps_times.append(now)
            if len(self._fps_times) > 1:
                self.state.fps = (len(self._fps_times) - 1) / (self._fps_times[-1] - self._fps_times[0])
            self._frames.append((now, points, kaggle))
            while self._frames and now - self._frames[0][0] > self.classifier.window_s * 1.5:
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

    def _evaluate(self, now: float) -> None:
        recent = [f for f in self._frames if now - f[0] <= self.classifier.window_s]
        if len(recent) < 4:
            return
        if hand_present(np.stack([p for _, p, _ in recent[-8:]])).sum() == 0:
            label, prob = NONE, 1.0
        else:
            out = self.classifier.classify(recent)
            if out is None:
                return
            label, prob = out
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
            # Unsure but hands visible: still mid-sign, unless the model is very unsure (hands resting).
            # (The Kaggle model has no NO_SIGN class, so resting hands still get some label.)
            if self.state.hands_visible and label != NONE and prob >= self.cfg.threshold * 0.6:
                self._last_activity = now
            self._streak_label, self._streak = NONE, 0
            if label == NONE:
                self._last_emitted = NONE  # allow the same sign again after a rest

    def _flush(self) -> None:
        glosses = list(self.state.glosses)
        self.state.glosses.clear()
        self._reset_streak()
        if glosses and self.on_sentence:
            threading.Thread(target=self.on_sentence, args=(glosses,), daemon=True).start()

    def latest_points(self) -> np.ndarray | None:
        """Newest frame's landmarks in the Kaggle 543 layout (fractions of the image), for drawing."""
        with self._lock:
            return self._frames[-1][2] if self._frames else None

    def close(self) -> None:
        self.landmarker.close()
