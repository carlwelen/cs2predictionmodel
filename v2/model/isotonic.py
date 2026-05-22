"""
Isotonic regression for probability calibration via the Pool Adjacent
Violators (PAV) algorithm.

After fitting on out-of-sample (p_raw, y) pairs, `apply(p)` returns a
monotone-mapped probability that is empirically calibrated.

Stdlib only.
"""
from __future__ import annotations
import bisect
from dataclasses import dataclass, field


def _pav(x: list[float], y: list[float]) -> list[float]:
    """In-place PAV: sort by x, then enforce non-decreasing y by pooling."""
    n = len(x)
    # weights / fitted values / start indices
    fitted = list(y)
    weight = [1.0] * n
    start = list(range(n))
    i = 0
    while i < n - 1:
        if fitted[i] <= fitted[i + 1]:
            i += 1
            continue
        # pool i and i+1
        new_w = weight[i] + weight[i + 1]
        new_v = (fitted[i] * weight[i] + fitted[i + 1] * weight[i + 1]) / new_w
        fitted[i] = new_v
        weight[i] = new_w
        # remove i+1
        del fitted[i + 1]
        del weight[i + 1]
        del start[i + 1]
        n -= 1
        if i > 0:
            i -= 1
    # Expand back to original length
    out = [0.0] * len(x)
    for idx, s in enumerate(start):
        end = start[idx + 1] if idx + 1 < len(start) else len(x)
        for k in range(s, end):
            out[k] = fitted[idx]
    return out


@dataclass
class Isotonic:
    xs: list[float] = field(default_factory=list)
    ys: list[float] = field(default_factory=list)

    def fit(self, p_raw: list[float], y: list[int]) -> "Isotonic":
        # Sort by p_raw ascending
        order = sorted(range(len(p_raw)), key=lambda i: p_raw[i])
        sorted_x = [p_raw[i] for i in order]
        sorted_y = [float(y[i]) for i in order]
        fitted = _pav(sorted_x, sorted_y)
        # Keep deduplicated breakpoints (PAV produces step function)
        self.xs = sorted_x
        self.ys = fitted
        return self

    def apply(self, p: float) -> float:
        if not self.xs:
            return p
        # Binary search for p
        i = bisect.bisect_left(self.xs, p)
        if i <= 0:
            return self.ys[0]
        if i >= len(self.xs):
            return self.ys[-1]
        # Linear interpolation between two adjacent fitted values
        x0, x1 = self.xs[i - 1], self.xs[i]
        y0, y1 = self.ys[i - 1], self.ys[i]
        if x1 == x0:
            return y1
        return y0 + (y1 - y0) * (p - x0) / (x1 - x0)
