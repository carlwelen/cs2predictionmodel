"""Evaluation metrics: log-loss, Brier score, accuracy, ECE."""
from __future__ import annotations
import math


def log_loss(p: list[float], y: list[int]) -> float:
    s = 0.0
    for pi, yi in zip(p, y):
        pp = min(max(pi, 1e-12), 1 - 1e-12)
        s += -(yi * math.log(pp) + (1 - yi) * math.log(1 - pp))
    return s / len(p)


def brier(p: list[float], y: list[int]) -> float:
    return sum((pi - yi) ** 2 for pi, yi in zip(p, y)) / len(p)


def accuracy(p: list[float], y: list[int]) -> float:
    return sum(1 for pi, yi in zip(p, y) if (pi >= 0.5) == bool(yi)) / len(p)


def expected_calibration_error(p: list[float], y: list[int],
                                n_bins: int = 10) -> float:
    """ECE: weighted gap between bin avg confidence and bin accuracy."""
    bins = [[] for _ in range(n_bins)]
    for pi, yi in zip(p, y):
        b = min(n_bins - 1, int(pi * n_bins))
        bins[b].append((pi, yi))
    n = len(p)
    ece = 0.0
    for bucket in bins:
        if not bucket:
            continue
        avg_p = sum(b[0] for b in bucket) / len(bucket)
        avg_y = sum(b[1] for b in bucket) / len(bucket)
        ece += (len(bucket) / n) * abs(avg_p - avg_y)
    return ece


def reliability_diagram(p: list[float], y: list[int],
                         n_bins: int = 10) -> list[dict]:
    bins = [[] for _ in range(n_bins)]
    for pi, yi in zip(p, y):
        b = min(n_bins - 1, int(pi * n_bins))
        bins[b].append((pi, yi))
    out = []
    for i, bucket in enumerate(bins):
        if not bucket:
            out.append({"bin": i, "n": 0, "avg_p": 0.0, "avg_y": 0.0})
            continue
        avg_p = sum(b[0] for b in bucket) / len(bucket)
        avg_y = sum(b[1] for b in bucket) / len(bucket)
        out.append({"bin": i, "n": len(bucket),
                    "avg_p": avg_p, "avg_y": avg_y})
    return out
