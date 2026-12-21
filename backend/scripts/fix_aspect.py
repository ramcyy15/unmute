"""One-time fix: convert landmark files made before XY_UNITS existed.

Old files stored x as a fraction of the video width. This multiplies x by the video's
width/height (read from the first frame, the same way extraction read it) and marks the
file with xy_units, so phone (portrait) clips and the landscape webcam match.

    python backend/scripts/fix_aspect.py
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from tqdm import tqdm

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from unmute.landmarks import XY_UNITS, resize_frame  # noqa: E402


def fix(args: tuple[str, str]) -> tuple[str, float | None]:
    npz_path, video_path = map(Path, args)
    with np.load(npz_path) as d:
        if "xy_units" in d:
            return "already", None
        data = {k: d[k] for k in d.files}
    cap = cv2.VideoCapture(str(video_path))
    ok, frame = cap.read()
    cap.release()
    if not ok:
        return "no video", None
    h, w = resize_frame(frame).shape[:2]
    frames = data["frames"].astype(np.float32)
    frames[..., 0] *= w / h
    data["frames"] = frames.astype(np.float16)
    data["xy_units"] = np.str_(XY_UNITS)
    tmp = npz_path.with_name(npz_path.stem + ".tmp.npz")
    np.savez_compressed(tmp, **data)
    tmp.replace(npz_path)
    return "fixed", w / h


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=6)
    args = p.parse_args()
    dataset = json.loads((ROOT / "backend" / "vocab.json").read_text())["dataset"]
    lm_root = ROOT / "data" / "landmarks" / dataset
    raw_root = ROOT / "data" / "raw" / dataset
    with open(lm_root / "index.csv", newline="") as f:
        jobs = [(str(lm_root / r["path"]), str(raw_root / r["split"] / r["sign"] / (r["clip"] + ".mp4")))
                for r in csv.DictReader(f)]

    counts: dict[str, int] = {}
    aspects: dict[float, int] = {}
    with ProcessPoolExecutor(args.workers) as ex:
        for status, aspect in tqdm(ex.map(fix, jobs, chunksize=8), total=len(jobs), unit="clip"):
            counts[status] = counts.get(status, 0) + 1
            if aspect:
                aspects[round(aspect, 2)] = aspects.get(round(aspect, 2), 0) + 1
    print("Result:", counts)
    print("Video shapes (width/height: clips):", dict(sorted(aspects.items())))
    return 0 if counts.get("no video", 0) == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
