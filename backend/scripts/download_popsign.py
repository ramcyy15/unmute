"""Download a sample of PopSign ASL clips for the signs in vocab.json.

PopSign v2.1 (Georgia Tech, CC BY 4.0) serves each sign as a folder of MP4 clips:
  https://signdata.cc.gatech.edu/data/popsign_v2_1/game/<split>/<sign>/<clip>.mp4
Clip names start with a signer id (e.g. "122a-help-...mp4"). We pick clips
round-robin across signers so every sign covers as many people as possible.

Usage:
  python backend/scripts/download_popsign.py                      # all signs, default counts
  python backend/scripts/download_popsign.py --signs hello help   # only some signs
  python backend/scripts/download_popsign.py --train 30 --val 5 --test 5
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from tqdm import tqdm

ROOT = Path(__file__).resolve().parents[2]
BASE_URL = "https://signdata.cc.gatech.edu/data"
HREF_RE = re.compile(r'href="([^"/]+\.mp4)/?"')


def list_clips(session: requests.Session, dataset: str, category: str, split: str, sign: str) -> list[str]:
    url = f"{BASE_URL}/{dataset}/{category}/{split}/{sign}/"
    r = session.get(url, timeout=60)
    if r.status_code == 404:
        return []
    r.raise_for_status()
    return sorted(set(HREF_RE.findall(r.text)))


def pick_round_robin(clips: list[str], n: int) -> list[str]:
    """Take up to n clips, cycling through signers so each one is represented."""
    by_signer: dict[str, list[str]] = defaultdict(list)
    for c in clips:
        by_signer[c.split("-", 1)[0]].append(c)
    queues = [sorted(v) for _, v in sorted(by_signer.items())]
    picked: list[str] = []
    while len(picked) < n and any(queues):
        for q in queues:
            if q and len(picked) < n:
                picked.append(q.pop(0))
    return picked


def download(session: requests.Session, url: str, dest: Path) -> int:
    if dest.exists():
        return 0
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with session.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    tmp.replace(dest)
    return dest.stat().st_size


def main() -> int:
    vocab = json.loads((ROOT / "backend" / "vocab.json").read_text())
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--signs", nargs="*", default=vocab["signs"])
    p.add_argument("--train", type=int, default=100, help="clips per sign from the train split")
    p.add_argument("--val", type=int, default=20)
    p.add_argument("--test", type=int, default=20)
    p.add_argument("--out", type=Path, default=ROOT / "data" / "raw")
    p.add_argument("--workers", type=int, default=6)
    args = p.parse_args()

    dataset, category = vocab["dataset"], vocab["category"]
    session = requests.Session()
    session.headers["User-Agent"] = "unmute-dataset-downloader"

    jobs, missing = [], []
    for sign in tqdm(args.signs, desc="listing"):
        for split, n in (("train", args.train), ("val", args.val), ("test", args.test)):
            if n <= 0:
                continue
            clips = list_clips(session, dataset, category, split, sign)
            if not clips:
                missing.append(f"{sign}/{split}")
                continue
            for clip in pick_round_robin(clips, n):
                url = f"{BASE_URL}/{dataset}/{category}/{split}/{sign}/{clip}"
                jobs.append((url, args.out / dataset / split / sign / clip))

    todo = [j for j in jobs if not j[1].exists()]
    print(f"{len(jobs)} clips selected, {len(jobs) - len(todo)} already downloaded, {len(todo)} to fetch")
    if missing:
        print("No clips found for:", ", ".join(missing))

    total, failed = 0, []
    with ThreadPoolExecutor(args.workers) as pool, tqdm(total=len(todo), desc="downloading", unit="clip") as bar:
        futures = {pool.submit(download, session, url, dest): url for url, dest in todo}
        for fut in as_completed(futures):
            try:
                total += fut.result()
            except Exception as e:  # keep going; rerunning the script retries failures
                failed.append(f"{futures[fut]}: {e}")
            bar.update(1)
            bar.set_postfix(MB=f"{total / 1e6:.0f}")

    print(f"Downloaded {total / 1e9:.2f} GB into {args.out}")
    if failed:
        print(f"{len(failed)} downloads failed (rerun to retry):")
        print("\n".join(failed[:20]))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
