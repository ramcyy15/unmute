"""Train the sign classifier on extracted PopSign landmarks.

Reads   data/landmarks/<dataset>/index.csv and the .npz files it lists
Writes  models/sign_classifier.pt   (best model on the val split)
        models/sign_classifier_report.txt  (per-sign accuracy and most-confused pairs on the test split)

Each clip is cropped to the part where hands are visible (the sign itself). The idle
frames before and after the sign, plus windows that only catch the start or end of
a sign, become the "none" class (NO_SIGN), so the live sliding window stays quiet
between signs.

Usage:
  python backend/scripts/train_classifier.py
  python backend/scripts/train_classifier.py --epochs 5    # quick check
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from unmute.features import FEATURE_DIM, WINDOW, fit_window, mirror, resample, to_features  # noqa: E402
from unmute.landmarks import XY_UNITS, hand_present  # noqa: E402
from unmute.model import ARCHS, SignClassifier, save_checkpoint  # noqa: E402

NONE = "none"
PAD = 4  # frames kept around the hand-visible part of a clip


def load_clips(index_csv: Path, min_hand_ratio: float, signs: set[str]) -> dict[str, list[dict]]:
    root = index_csv.parent
    by_split: dict[str, list[dict]] = defaultdict(list)
    with open(index_csv, newline="") as f:
        for row in csv.DictReader(f):
            if row["sign"] not in signs or float(row["hand_ratio"]) < min_hand_ratio or int(row["frames"]) < 8:
                continue
            with np.load(root / row["path"]) as d:
                frames = d["frames"].astype(np.float32)
                if "xy_units" not in d or str(d["xy_units"]) != XY_UNITS:
                    raise SystemExit(f"{row['path']} uses old coordinates: run backend/scripts/fix_aspect.py first")
            hands = np.where(hand_present(frames))[0]
            if len(hands) < 4:
                continue
            start, end = max(0, hands[0] - PAD), min(len(frames), hands[-1] + PAD + 1)
            by_split[row["split"]].append({
                "sign": row["sign"], "signer": row["signer"], "frames": frames, "start": start, "end": end,
            })
    return by_split


def none_pieces(clip: dict) -> list[np.ndarray]:
    """Pieces of a clip that should be read as NO_SIGN."""
    f, s, e = clip["frames"], clip["start"], clip["end"]
    seg = e - s
    pieces = []
    if s >= 8:
        pieces.append(f[:s])                      # idle before the sign
    if len(f) - e >= 8:
        pieces.append(f[e:])                      # idle after the sign
    k = max(2, seg // 4)
    pieces.append(f[max(0, s - WINDOW + k): s + k])   # only the first ~quarter of the sign visible
    pieces.append(f[e - k: e - k + WINDOW])           # only the last ~quarter of the sign visible
    return [p for p in pieces if len(p) >= 4]


def augment(frames: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    if rng.random() < 0.5:
        frames = mirror(frames)
    # Small rotation, scale and jitter in image space.
    ang = np.deg2rad(rng.uniform(-10, 10))
    sc = rng.uniform(0.9, 1.1)
    rot = np.array([[np.cos(ang), -np.sin(ang)], [np.sin(ang), np.cos(ang)]], np.float32) * sc
    xy = (frames[..., :2] - 0.5) @ rot.T + 0.5 + rng.uniform(-0.05, 0.05, size=2).astype(np.float32)
    xy[..., 0] *= rng.uniform(0.92, 1.08)  # slight stretch: phone and webcam lenses differ
    xy += rng.normal(0, 0.003, size=xy.shape).astype(np.float32)
    out = frames.copy()
    out[..., :2] = xy
    return out


def sample_window(seq: np.ndarray, rng: np.random.Generator | None) -> np.ndarray:
    """Speed-jitter a sequence and place it in a WINDOW-frame window (random shift when training)."""
    if rng is not None:
        length = int(np.clip(round(len(seq) * rng.uniform(0.8, 1.25)), 4, WINDOW * 2))
        seq = resample(seq, length)
        if len(seq) > WINDOW:
            s = rng.integers(0, len(seq) - WINDOW + 1)
            return seq[s : s + WINDOW]
        out = np.full((WINDOW, *seq.shape[1:]), np.nan, np.float32)
        s = rng.integers(0, WINDOW - len(seq) + 1)
        out[s : s + len(seq)] = seq
        return out
    return fit_window(seq)


class SignDataset(Dataset):
    def __init__(self, clips: list[dict], labels: list[str], train: bool, none_ratio: float, seed: int = 0):
        self.items: list[tuple[np.ndarray, int]] = []
        idx = {l: i for i, l in enumerate(labels)}
        nones = []
        for c in clips:
            self.items.append((c["frames"][c["start"] : c["end"]], idx[c["sign"]]))
            nones.extend(none_pieces(c))
        rng = np.random.default_rng(seed)
        n_none = int(len(self.items) / max(1, len(labels) - 1) * none_ratio)
        for i in rng.permutation(len(nones))[:n_none]:
            self.items.append((nones[i], idx[NONE]))
        self.train = train
        self.rng = np.random.default_rng(seed + 1)
        if not train:  # fixed windows for evaluation
            self.cache = [to_features(sample_window(seq, None)) for seq, _ in self.items]

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        seq, y = self.items[i]
        if self.train:
            x = to_features(sample_window(augment(seq, self.rng), self.rng))
        else:
            x = self.cache[i]
        return torch.from_numpy(x), y


def evaluate(model, loader, n_classes):
    model.eval()
    conf = np.zeros((n_classes, n_classes), int)
    with torch.no_grad():
        for x, y in loader:
            pred = model(x).argmax(1)
            for t, p in zip(y.tolist(), pred.tolist()):
                conf[t, p] += 1
    acc = np.trace(conf) / max(1, conf.sum())
    return acc, conf


def report(conf: np.ndarray, labels: list[str]) -> str:
    lines = ["Per-sign accuracy (test split):"]
    per = conf.diagonal() / np.maximum(conf.sum(1), 1)
    for i in np.argsort(per):
        lines.append(f"  {labels[i]:<12} {per[i]:6.1%}  ({conf[i].sum()} clips)")
    off = conf.copy()
    np.fill_diagonal(off, 0)
    lines.append("\nMost confused (true -> predicted):")
    for flat in np.argsort(off, axis=None)[::-1][:15]:
        t, p = divmod(int(flat), len(labels))
        if off[t, p] == 0:
            break
        lines.append(f"  {labels[t]:<12} -> {labels[p]:<12} {off[t, p]}")
    return "\n".join(lines)


def main() -> int:
    vocab = json.loads((ROOT / "backend" / "vocab.json").read_text())
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--index", type=Path, default=ROOT / "data" / "landmarks" / vocab["dataset"] / "index.csv")
    p.add_argument("--out", type=Path, default=ROOT / "models" / "sign_classifier.pt")
    p.add_argument("--epochs", type=int, default=60)
    p.add_argument("--batch", type=int, default=64)
    p.add_argument("--lr", type=float, default=2e-3)
    p.add_argument("--hidden", type=int, default=192)
    p.add_argument("--arch", choices=ARCHS, default="conv_gru")
    p.add_argument("--min-hand-ratio", type=float, default=0.08)
    p.add_argument("--none-ratio", type=float, default=2.0, help="NO_SIGN samples relative to an average sign")
    p.add_argument("--seed", type=int, default=0)
    args = p.parse_args()

    torch.manual_seed(args.seed)
    t0 = time.time()
    by_split = load_clips(args.index, args.min_hand_ratio, set(vocab["signs"]))
    present = sorted({c["sign"] for c in by_split["train"]})
    labels = present + [NONE]
    for split in ("train", "val", "test"):
        counts = Counter(c["sign"] for c in by_split[split])
        print(f"{split}: {sum(counts.values())} clips, {len(counts)} signs, "
              f"{len({c['signer'] for c in by_split[split]})} signers")
    missing = sorted(set(vocab["signs"]) - set(present))
    if missing:
        print("No usable training clips for:", ", ".join(missing))
    print(f"Loaded in {time.time() - t0:.0f}s")

    train_ds = SignDataset(by_split["train"], labels, True, args.none_ratio, args.seed)
    val_ds = SignDataset([c for c in by_split["val"] if c["sign"] in present], labels, False, args.none_ratio, 1)
    test_ds = SignDataset([c for c in by_split["test"] if c["sign"] in present], labels, False, args.none_ratio, 2)
    train_dl = DataLoader(train_ds, batch_size=args.batch, shuffle=True, drop_last=True)
    val_dl = DataLoader(val_ds, batch_size=256)
    test_dl = DataLoader(test_ds, batch_size=256)

    model = SignClassifier(FEATURE_DIM, len(labels), hidden=args.hidden, arch=args.arch)
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.05)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=args.lr, total_steps=args.epochs * len(train_dl))
    loss_fn = nn.CrossEntropyLoss(label_smoothing=0.1)
    config = {"feature_dim": FEATURE_DIM, "hidden": args.hidden, "arch": args.arch, "window": WINDOW, "dataset": vocab["dataset"]}

    best = -1.0
    for epoch in range(1, args.epochs + 1):
        model.train()
        t1, total, n = time.time(), 0.0, 0
        for x, y in train_dl:
            opt.zero_grad()
            loss = loss_fn(model(x), y)
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
            total += loss.item() * len(y)
            n += len(y)
        val_acc, _ = evaluate(model, val_dl, len(labels))
        mark = ""
        if val_acc > best:
            best = val_acc
            save_checkpoint(args.out, model, labels, config)
            mark = "  * saved"
        print(f"epoch {epoch:3d}  loss {total / n:.3f}  val acc {val_acc:.1%}  ({time.time() - t1:.0f}s){mark}")

    from unmute.model import load_checkpoint
    model, labels, _ = load_checkpoint(args.out)
    test_acc, conf = evaluate(model, test_dl, len(labels))
    text = f"Best val acc {best:.1%}\nTest acc {test_acc:.1%} ({conf.sum()} windows, unseen signers)\n\n" + report(conf, labels)
    args.out.with_name(args.out.stem + "_report.txt").write_text(text)
    print("\n" + text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
