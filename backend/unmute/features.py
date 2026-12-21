"""Turn raw landmark frames into model input. Shared by training and the live app.

Input:  frames (T, N_POINTS, 3) from landmarks.py, NaN where nothing was detected.
Output: (WINDOW, FEATURE_DIM) float32.

Per frame we use:
  * every point's (x, y) relative to the shoulder midpoint, scaled by shoulder width
    (so position in the camera image and distance to the camera do not matter)
  * each hand's 21 points relative to its own wrist, scaled by hand size (hand shape)
  * two flags: left hand seen, right hand seen
"""
from __future__ import annotations

import numpy as np

from .landmarks import N_POINTS, SLICES

WINDOW = 32  # frames per model input (~1.07 s at 30 fps), same as the live sliding window

L_SHOULDER, R_SHOULDER = 11, 12
FEATURE_DIM = N_POINTS * 2 + 2 * 21 * 2 + 2

# Left/right pairs used to mirror a clip (left-handed signers).
_POSE_PAIRS = [(1, 4), (2, 5), (3, 6), (7, 8), (9, 10), (11, 12), (13, 14), (15, 16), (17, 18),
               (19, 20), (21, 22), (23, 24), (25, 26), (27, 28), (29, 30), (31, 32)]
_FACE_PAIRS = [(3, 6), (4, 5), (7, 10), (8, 9), (11, 12), (15, 16)]  # positions within FACE_IDX


def _mirror_perm() -> np.ndarray:
    perm = np.arange(N_POINTS)
    for a, b in _POSE_PAIRS:
        perm[a], perm[b] = b, a
    lh, rh = SLICES["left_hand"], SLICES["right_hand"]
    perm[lh], perm[rh] = np.arange(rh.start, rh.stop), np.arange(lh.start, lh.stop)
    f0 = SLICES["face"].start
    for a, b in _FACE_PAIRS:
        perm[f0 + a], perm[f0 + b] = f0 + b, f0 + a
    return perm


MIRROR_PERM = _mirror_perm()


def mirror(frames: np.ndarray) -> np.ndarray:
    """Flip a clip horizontally and swap left/right body parts."""
    out = frames[:, MIRROR_PERM].copy()
    out[..., 0] = 1.0 - out[..., 0]
    return out


def resample(frames: np.ndarray, length: int) -> np.ndarray:
    """Linearly resample a clip to `length` frames (NaN-safe: nearest frame for gaps)."""
    t = len(frames)
    if t == length:
        return frames
    if t == 1:
        return np.repeat(frames, length, axis=0)
    pos = np.linspace(0, t - 1, length)
    lo = np.floor(pos).astype(int)
    hi = np.minimum(lo + 1, t - 1)
    w = (pos - lo)[:, None, None]
    a, b = frames[lo], frames[hi]
    out = a * (1 - w) + b * w
    # Where one side is missing, take the nearest frame instead of producing NaN.
    nearest = np.where(w < 0.5, a, b)
    out = np.where(np.isnan(out), nearest, out)
    return out.astype(np.float32)


def fit_window(frames: np.ndarray, length: int = WINDOW) -> np.ndarray:
    """Center-crop or pad (with NaN = nothing detected) a clip to exactly `length` frames."""
    t = len(frames)
    if t >= length:
        s = (t - length) // 2
        return frames[s : s + length]
    pad_before = (length - t) // 2
    out = np.full((length, *frames.shape[1:]), np.nan, dtype=np.float32)
    out[pad_before : pad_before + t] = frames
    return out


def _body_frame(frames: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Shoulder center (T,2) and shoulder width (T,), filled forward/backward when missing."""
    ls, rs = frames[:, L_SHOULDER, :2], frames[:, R_SHOULDER, :2]
    center = (ls + rs) / 2
    width = np.linalg.norm(ls - rs, axis=1)
    ok = ~np.isnan(width) & (width > 1e-3)
    if not ok.any():
        return np.full((len(frames), 2), 0.5, np.float32), np.full(len(frames), 0.3, np.float32)
    idx = np.where(ok, np.arange(len(frames)), -1)
    idx = np.maximum.accumulate(idx)
    first = np.argmax(ok)
    idx[idx < 0] = first
    return center[idx], width[idx]


def to_features(frames: np.ndarray) -> np.ndarray:
    """(T, N_POINTS, 3) -> (T, FEATURE_DIM) float32, zeros where not detected."""
    frames = frames.astype(np.float32)
    center, width = _body_frame(frames)
    body = (frames[..., :2] - center[:, None, :]) / width[:, None, None]

    hands, flags = [], []
    for name in ("left_hand", "right_hand"):
        h = frames[:, SLICES[name], :2]
        wrist = h[:, :1]
        size = np.linalg.norm(h[:, 9] - h[:, 0], axis=1)[:, None, None]  # wrist -> middle knuckle
        hands.append((h - wrist) / np.maximum(size, 1e-3))
        flags.append(~np.isnan(h[:, 0, 0]))

    feats = np.concatenate([
        body.reshape(len(frames), -1),
        hands[0].reshape(len(frames), -1),
        hands[1].reshape(len(frames), -1),
        np.stack(flags, axis=1).astype(np.float32),
    ], axis=1)
    feats = np.nan_to_num(feats, nan=0.0, posinf=0.0, neginf=0.0)
    return np.clip(feats, -10, 10).astype(np.float32)


def window_features(frames: np.ndarray) -> np.ndarray:
    """Live-app entry point: last WINDOW raw frames -> (WINDOW, FEATURE_DIM)."""
    return to_features(fit_window(frames[-WINDOW:]))
