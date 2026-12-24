"""SPC formulas only: X-bar / R limits, run rules, capability. No files, no database.

Constants for subgroups of n = 5, checked in two tables:
  University of York : https://www.york.ac.uk/depts/maths/histstat/tables/controlfactors.pdf
  NIST handbook      : https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc321.htm
  (NIST prints D4 = 2.115, York 2.114. The unit test computes d2 and d3 by integration: 2.1145.)
"""
from dataclasses import dataclass

import numpy as np

N = 5
D2 = 2.326      # mean of (range / sigma)
A2 = 0.577      # X-bar limits = grand mean +/- A2 * R-bar      A2 = 3 / (d2 * sqrt(n))
D3 = 0.0        # lower R limit = D3 * R-bar
D4 = 2.114      # upper R limit = D4 * R-bar

# The definitions used in this project. "Beyond" is strict (>). For W2 and W3 the newest point
# itself must also be beyond the line, so a signal always sits on a point that looks unusual.
RULES = {
    "W1": "1 個點超出 3σ 管制界限",
    "W2": "連續 3 點中有 2 點在同一側超出 2σ",
    "W3": "連續 5 點中有 4 點在同一側超出 1σ",
    "W4": "連續 8 點在中心線同一側",
    "N3": "連續 6 點一直上升或一直下降",
    "R1": "R 管制圖有 1 個點超出上限",
}


@dataclass
class Limits:
    """Limits estimated from Phase I subgroups."""
    center: float
    rbar: float

    @property
    def sigma(self):            # within-subgroup sigma, R-bar / d2
        return self.rbar / D2

    @property
    def sigma_xbar(self):       # one "zone" on the X-bar chart
        return A2 * self.rbar / 3

    @property
    def x_limits(self):
        return self.center - A2 * self.rbar, self.center + A2 * self.rbar

    @property
    def r_limits(self):
        return D3 * self.rbar, D4 * self.rbar


def xbar_r(groups):
    """Mean and range of each subgroup. groups: (..., subgroups, n)."""
    groups = np.asarray(groups, float)
    return groups.mean(axis=-1), groups.max(axis=-1) - groups.min(axis=-1)


def phase1_limits(groups) -> Limits:
    xbar, r = xbar_r(groups)
    return Limits(float(xbar.mean()), float(r.mean()))


def _count_last(flags, window):
    """How many True among the last `window` points (fewer points at the start)."""
    total = np.cumsum(flags, axis=-1, dtype=np.int32)
    total[..., window:] = total[..., window:] - total[..., :-window].copy()
    return total


def rule_signals(z, r_ratio=None) -> dict:
    """Signals of each rule, True at the point that completes the pattern.

    z       : (xbar - center) / sigma_xbar, shape (..., subgroups)
    r_ratio : R / R-bar, same shape (optional, for rule R1)
    """
    z = np.asarray(z, float)
    out = {"W1": np.abs(z) > 3}
    for name, need, window, line in (("W2", 2, 3, 2), ("W3", 4, 5, 1), ("W4", 8, 8, 0)):
        up, down = z > line, z < -line
        out[name] = (up & (_count_last(up, window) >= need)) | (down & (_count_last(down, window) >= need))
    step = np.diff(z, axis=-1)                       # 6 points in a row = 5 steps in the same direction
    trend = (_count_last(step > 0, 5) == 5) | (_count_last(step < 0, 5) == 5)
    out["N3"] = np.concatenate([np.zeros(z.shape[:-1] + (1,), bool), trend], axis=-1)
    if r_ratio is not None:
        out["R1"] = np.asarray(r_ratio) > D4
    return out


def capability_index(mean, sigma, lsl, usl):
    """(Cp, Cpk) with a given sigma. Cp ignores where the mean is; Cpk uses the closer spec limit."""
    return (usl - lsl) / (6 * sigma), min(usl - mean, mean - lsl) / (3 * sigma)


def capability(groups, lsl, usl) -> dict:
    """Cp / Cpk use the within-subgroup sigma (R-bar / d2). Pp / Ppk use the overall sigma (all readings)."""
    groups = np.asarray(groups, float)
    mean = groups.mean()
    within = xbar_r(groups)[1].mean() / D2
    overall = groups.std(ddof=1)
    cp, cpk = capability_index(mean, within, lsl, usl)
    pp, ppk = capability_index(mean, overall, lsl, usl)
    return {"mean": float(mean), "sigma_within": float(within), "sigma_overall": float(overall),
            "Cp": float(cp), "Cpk": float(cpk), "Pp": float(pp), "Ppk": float(ppk)}
