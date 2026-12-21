"""Extract MediaPipe Holistic landmarks from downloaded clips.

Reads   data/raw/<dataset>/<split>/<sign>/<clip>.mp4
Writes  data/landmarks/<dataset>/<split>/<sign>/<clip>.npz   (frames: T x N_POINTS x 3, NaN = not detected)
        data/landmarks/<dataset>/index.csv                   (one row per clip, with hand coverage)

Clips that already have an .npz are skipped, so it is safe to stop and rerun.

Usage:
  python backend/scripts/extract_landmarks.py
  python backend/scripts/extract_landmarks.py --workers 4 --limit 20   # quick test
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

os.environ.setdefault("GLOG_minloglevel", "2")  # quiet MediaPipe logging

import numpy as np
from tqdm import tqdm

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from unmute.landmarks import XY_UNITS, ensure_holistic_model, hand_present, video_to_points  # noqa: E402

_landmarker_model = None


def _init_worker(model_path: str) -> None:
    global _landmarker_model
    _landmarker_model = Path(model_path)


def process(video: Path, out: Path) -> dict:
    from unmute.landmarks import create_landmarker

    # A fresh landmarker per clip so tracking never carries over between videos.
    with create_landmarker(_landmarker_model) as lm:
        frames, fps = video_to_points(video, lm)
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, frames=frames.astype(np.float16), fps=np.float32(fps), xy_units=np.str_(XY_UNITS))
    hands = hand_present(frames) if len(frames) else np.zeros(0, bool)
    return {"frames": len(frames), "fps": round(fps, 2), "hand_ratio": round(float(hands.mean()) if len(hands) else 0.0, 3)}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dataset", default="popsign_v2_1")
    p.add_argument("--raw", type=Path, default=ROOT / "data" / "raw")
    p.add_argument("--out", type=Path, default=ROOT / "data" / "landmarks")
    p.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) // 3))
    p.add_argument("--limit", type=int, default=0, help="only process this many new clips (for testing)")
    args = p.parse_args()

    src_root, dst_root = args.raw / args.dataset, args.out / args.dataset
    videos = sorted(src_root.glob("*/*/*.mp4"))
    jobs = []
    for v in videos:
        rel = v.relative_to(src_root)
        out = (dst_root / rel).with_suffix(".npz")
        if not out.exists():
            jobs.append((v, out))
    if args.limit:
        jobs = jobs[: args.limit]
    print(f"{len(videos)} clips found, {len(jobs)} to process with {args.workers} workers")

    model = ensure_holistic_model()
    failed = []
    with ProcessPoolExecutor(args.workers, initializer=_init_worker, initargs=(str(model),)) as pool:
        futures = {pool.submit(process, v, o): v for v, o in jobs}
        for fut in tqdm(as_completed(futures), total=len(futures), unit="clip"):
            try:
                fut.result()
            except Exception as e:
                failed.append(f"{futures[fut]}: {e}")

    # Rebuild the index from every .npz on disk.
    rows = []
    for npz in sorted(dst_root.glob("*/*/*.npz")):
        split, sign = npz.parent.parent.name, npz.parent.name
        with np.load(npz) as d:
            frames = d["frames"].astype(np.float32)
            fps = float(d["fps"])
        hands = hand_present(frames) if len(frames) else np.zeros(0, bool)
        rows.append({
            "split": split, "sign": sign, "signer": npz.stem.split("-", 1)[0], "clip": npz.stem,
            "frames": len(frames), "fps": round(fps, 2),
            "hand_ratio": round(float(hands.mean()) if len(hands) else 0.0, 3),
            "path": npz.relative_to(dst_root).as_posix(),
        })
    if rows:
        with open(dst_root / "index.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        ratios = np.array([r["hand_ratio"] for r in rows])
        print(f"index.csv: {len(rows)} clips, median hand coverage {np.median(ratios):.0%}, "
              f"{(ratios < 0.3).sum()} clips under 30%")
    if failed:
        print(f"{len(failed)} clips failed:")
        print("\n".join(failed[:20]))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
