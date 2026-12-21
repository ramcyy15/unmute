"""Landmark extraction shared by the training scripts and the live app.

Training data and live webcam frames must go through this same code, so that
the model sees identical features in both places.
"""
from __future__ import annotations

import urllib.request
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = ROOT / "models"

HOLISTIC_URL = (
    "https://storage.googleapis.com/mediapipe-models/holistic_landmarker/"
    "holistic_landmarker/float16/latest/holistic_landmarker.task"
)

# Frames are resized so the longer side is this many pixels before detection.
FRAME_MAX_SIDE = 640
# Videos are resampled to roughly this frame rate.
TARGET_FPS = 30

# A small set of face points is enough to know where a sign happens
# (forehead, eyes, nose, mouth, chin, cheeks) without 478 points of noise.
FACE_IDX = [10, 1, 152, 33, 133, 362, 263, 70, 105, 336, 300, 61, 291, 0, 17, 234, 454]

N_POSE, N_HAND, N_FACE = 33, 21, len(FACE_IDX)
# Per-frame layout: pose | left hand | right hand | face subset, each point (x, y, z).
N_POINTS = N_POSE + 2 * N_HAND + N_FACE
SLICES = {
    "pose": slice(0, N_POSE),
    "left_hand": slice(N_POSE, N_POSE + N_HAND),
    "right_hand": slice(N_POSE + N_HAND, N_POSE + 2 * N_HAND),
    "face": slice(N_POSE + 2 * N_HAND, N_POINTS),
}


def ensure_holistic_model() -> Path:
    """Download the MediaPipe Holistic model into models/ if it is missing."""
    path = MODELS_DIR / "holistic_landmarker.task"
    if not path.exists():
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        urllib.request.urlretrieve(HOLISTIC_URL, tmp)
        tmp.replace(path)
    return path


def create_landmarker(model_path: Path | None = None):
    """Create a Holistic landmarker in VIDEO mode (timestamps must increase)."""
    v = mp.tasks.vision
    options = v.HolisticLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(model_path or ensure_holistic_model())),
        running_mode=v.RunningMode.VIDEO,
    )
    return v.HolisticLandmarker.create_from_options(options)


def resize_frame(frame_bgr: np.ndarray, max_side: int = FRAME_MAX_SIDE) -> np.ndarray:
    scale = max_side / max(frame_bgr.shape[:2])
    if scale >= 1:
        return frame_bgr
    return cv2.resize(frame_bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)


def _fill(out: np.ndarray, sl: slice, points, idx=None) -> None:
    if not points:
        return
    if idx is not None:
        points = [points[i] for i in idx]
    out[sl] = [(p.x, p.y, p.z) for p in points]


# MediaPipe gives x as a fraction of the image width and y as a fraction of its height, so
# the same pose has different numbers on a portrait phone video and a landscape webcam.
# We store x * (width / height): both axes are then in units of the image height.
# Landmark files made this way carry XY_UNITS in their .npz (see scripts/fix_aspect.py).
XY_UNITS = "height"


def frame_to_points(landmarker, frame_bgr: np.ndarray, timestamp_ms: int) -> np.ndarray:
    """Run Holistic on one BGR frame. Returns (N_POINTS, 3) float32, NaN where not detected.
    x is in units of the image height (see XY_UNITS)."""
    return frame_to_both(landmarker, frame_bgr, timestamp_ms)[0]


def _raw(points, n: int) -> np.ndarray:
    a = np.full((n, 3), np.nan, np.float32)
    if points:
        a[:] = [(p.x, p.y, p.z) for p in points[:n]]
    return a


def kaggle_points(result) -> np.ndarray:
    """(543, 3) in the Kaggle ASL Signs layout: face 468, left hand 21, pose 33, right hand 21;
    raw MediaPipe fractions of the image, NaN where not detected."""
    return np.concatenate([_raw(result.face_landmarks, 468), _raw(result.left_hand_landmarks, 21),
                           _raw(result.pose_landmarks, 33), _raw(result.right_hand_landmarks, 21)])


def frame_to_both(landmarker, frame_bgr: np.ndarray, timestamp_ms: int) -> tuple[np.ndarray, np.ndarray]:
    """One Holistic pass -> (our N_POINTS layout, Kaggle 543 layout)."""
    rgb = cv2.cvtColor(resize_frame(frame_bgr), cv2.COLOR_BGR2RGB)
    result = landmarker.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), timestamp_ms)
    return _ours(result, rgb.shape[1] / rgb.shape[0]), kaggle_points(result)


def _ours(result, aspect: float) -> np.ndarray:
    out = np.full((N_POINTS, 3), np.nan, dtype=np.float32)
    _fill(out, SLICES["pose"], result.pose_landmarks)
    _fill(out, SLICES["left_hand"], result.left_hand_landmarks)
    _fill(out, SLICES["right_hand"], result.right_hand_landmarks)
    _fill(out, SLICES["face"], result.face_landmarks, FACE_IDX)
    out[:, 0] *= aspect
    return out


def video_to_points(video_path: Path, landmarker=None) -> tuple[np.ndarray, float]:
    """Extract landmarks from a video file, resampled to about TARGET_FPS.

    Returns (frames, fps) where frames is (T, N_POINTS, 3).
    """
    own = landmarker is None
    landmarker = landmarker or create_landmarker()
    cap = cv2.VideoCapture(str(video_path))
    try:
        src_fps = cap.get(cv2.CAP_PROP_FPS) or TARGET_FPS
        step = max(1, round(src_fps / TARGET_FPS))
        out_fps = src_fps / step
        frames, k = [], 0
        while True:
            if k % step:
                if not cap.grab():
                    break
            else:
                ok, frame = cap.read()
                if not ok:
                    break
                frames.append(frame_to_points(landmarker, frame, int(len(frames) * 1000 / out_fps)))
            k += 1
    finally:
        cap.release()
        if own:
            landmarker.close()
    arr = np.stack(frames) if frames else np.zeros((0, N_POINTS, 3), np.float32)
    return arr, out_fps


def hand_present(frames: np.ndarray) -> np.ndarray:
    """(T,) bool: at least one hand detected in each frame."""
    lh = ~np.isnan(frames[:, SLICES["left_hand"], 0]).all(axis=1)
    rh = ~np.isnan(frames[:, SLICES["right_hand"], 0]).all(axis=1)
    return lh | rh
