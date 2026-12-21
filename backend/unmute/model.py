"""Small sign classifier: per-frame projection -> temporal convolutions -> BiGRU -> class scores."""
from __future__ import annotations

from pathlib import Path

import torch
from torch import nn


class ConvBlock(nn.Module):
    def __init__(self, dim: int, kernel: int = 5, dropout: float = 0.1):
        super().__init__()
        self.conv = nn.Conv1d(dim, dim, kernel, padding=kernel // 2, groups=1)
        self.norm = nn.BatchNorm1d(dim)
        self.act = nn.GELU()
        self.drop = nn.Dropout(dropout)

    def forward(self, x):  # (B, C, T)
        return x + self.drop(self.act(self.norm(self.conv(x))))


ARCHS = ("conv_gru", "lstm", "conv_lstm")


class SignClassifier(nn.Module):
    """arch:
    conv_gru   3 temporal conv blocks -> 1-layer BiGRU (default)
    lstm       2-layer BiLSTM only (the classic sign-recognition baseline)
    conv_lstm  3 temporal conv blocks -> 1-layer BiLSTM
    """

    def __init__(self, feature_dim: int, n_classes: int, hidden: int = 192, dropout: float = 0.3,
                 arch: str = "conv_gru"):
        super().__init__()
        if arch not in ARCHS:
            raise ValueError(f"arch must be one of {ARCHS}")
        self.inp = nn.Sequential(nn.LayerNorm(feature_dim), nn.Linear(feature_dim, hidden), nn.GELU(), nn.Dropout(0.1))
        if arch == "lstm":
            self.convs = nn.Identity()
            self.rnn = nn.LSTM(hidden, hidden // 2, num_layers=2, batch_first=True, bidirectional=True, dropout=0.1)
        else:
            self.convs = nn.Sequential(ConvBlock(hidden), ConvBlock(hidden), ConvBlock(hidden))
            rnn = nn.GRU if arch == "conv_gru" else nn.LSTM
            self.rnn = rnn(hidden, hidden // 2, batch_first=True, bidirectional=True)
        self.head = nn.Sequential(nn.Dropout(dropout), nn.Linear(hidden * 2, n_classes))

    def forward(self, x):  # (B, T, F)
        h = self.inp(x)
        h = self.convs(h.transpose(1, 2)).transpose(1, 2)
        h, _ = self.rnn(h)
        pooled = torch.cat([h.mean(dim=1), h.amax(dim=1)], dim=1)
        return self.head(pooled)


def save_checkpoint(path: Path, model: SignClassifier, labels: list[str], config: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"state_dict": model.state_dict(), "labels": labels, "config": config}, path)


def load_checkpoint(path: Path, device: str = "cpu") -> tuple[SignClassifier, list[str], dict]:
    ckpt = torch.load(path, map_location=device, weights_only=False)
    cfg = ckpt["config"]
    arch = cfg.get("arch", "conv_gru")
    model = SignClassifier(cfg["feature_dim"], len(ckpt["labels"]), hidden=cfg.get("hidden", 192), arch=arch)
    state = ckpt["state_dict"]
    if arch == "conv_gru":  # checkpoints from before --arch named the GRU "gru"
        state = {("rnn." + k[4:] if k.startswith("gru.") else k): v for k, v in state.items()}
    model.load_state_dict(state)
    model.eval()
    return model, ckpt["labels"], cfg
