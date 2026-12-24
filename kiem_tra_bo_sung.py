"""Optional extra checks, added AFTER the results of mo_phong.py were seen (see THIET_KE.md).

1. Exact average run length (ARL) of each rule set, from a Markov chain. No random numbers.
2. The run-length simulation again: 60,000 runs, another seed.
3. Phase I: how often do 48 NORMAL subgroups show a point outside their own limits?

Writes ket_qua/bo_sung.json.  About 20 seconds, one process.      Run:  python kiem_tra_bo_sung.py
"""
import json
import math
from pathlib import Path

import numpy as np

import mo_phong
import spc

HERE = Path(__file__).parent
SEED = 2027
RUNS_ARL, RUNS_PHASE1 = 60_000, 20_000


def exact_arl(rules):
    """Mean number of points until the first signal, for a normal process with known limits.

    A point falls in one of 6 zones: +1, +2, +3 (0-1, 1-2, 2-3 sigma above the center) or -1, -2, -3.
    The state is what the rules must remember: the last 4 zones (W2, W3) and the current run length (W4).
    With Q = probabilities of moving between states without a signal, the ARL solves (I - Q) * arl = 1.
    """
    cdf = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
    zones = {side * k: cdf(k) - cdf(k - 1) for k in (1, 2, 3) for side in (1, -1)}   # beyond 3 = W1 signal
    memory = 4 if "W3" in rules else 2 if "W2" in rules else 0

    def step(state, zone):
        """Next state, or None when a rule signals."""
        past, run = state
        side = 1 if zone > 0 else -1
        run = run + side if run * side > 0 else side
        last = past + (zone,)
        if "W2" in rules and sum(z * side >= 3 for z in last[-3:]) >= 2:
            return None
        if "W3" in rules and sum(z * side >= 2 for z in last[-5:]) >= 4:
            return None
        if "W4" in rules and abs(run) == 8:
            return None
        return (last[-memory:] if memory else ()), (run if "W4" in rules else 0)

    states, moves = {((), 0): 0}, []
    queue = list(states)
    for state in queue:                                  # the list grows while we walk through it
        for zone, p in zones.items():
            new = step(state, zone)
            if new is not None:
                if new not in states:
                    states[new] = len(states)
                    queue.append(new)
                moves.append((states[state], states[new], p))
    matrix = np.eye(len(states))
    for i, j, p in moves:
        matrix[i, j] -= p
    return float(np.linalg.solve(matrix, np.ones(len(states)))[0])


def phase1_check(rng):
    """Limits from 48 normal subgroups, then test the same 48 subgroups against those limits."""
    x_out, r_out, gap = [], [], []
    for _ in range(RUNS_PHASE1 // mo_phong.CHUNK):
        data = rng.standard_normal((mo_phong.CHUNK, mo_phong.PHASE1, spc.N))
        xbar, r = spc.xbar_r(data)
        center, rbar = xbar.mean(axis=1, keepdims=True), r.mean(axis=1, keepdims=True)
        x_out.append((np.abs(xbar - center) > spc.A2 * rbar).any(axis=1))
        r_out.append((r > spc.D4 * rbar).any(axis=1))
        gap.append(rbar[:, 0] / spc.D2 / data.std(axis=(1, 2), ddof=1))       # sigma within / overall = Pp / Cp
    x_out, r_out, gap = map(np.concatenate, (x_out, r_out, gap))
    either = float((x_out | r_out).mean())
    return {"runs": RUNS_PHASE1,
            "x_outside_pct": float(100 * x_out.mean()), "r_outside_pct": float(100 * r_out.mean()),
            "x_or_r_outside_pct": 100 * either,
            "at_least_one_of_3_machines_pct": 100 * (1 - (1 - either) ** 3),
            "pp_over_cp_percentiles_5_50_95": [float(v) for v in np.percentile(gap, [5, 50, 95])],
            "pp_over_cp_at_most_0.93_pct": float(100 * (gap <= 0.93).mean())}    # M1 in Phase I: 1.34 / 1.44 = 0.93


if __name__ == "__main__":
    rng = np.random.default_rng(SEED)
    sets = {"W1": ["W1"], "W1+W2": ["W1", "W2"], "W1+W3": ["W1", "W3"], "W1+W4": ["W1", "W4"],
            "W1-W4": ["W1", "W2", "W3", "W4"]}
    report = {"exact_arl": {name: exact_arl(rules) for name, rules in sets.items()},
              "simulated_arl": {"runs": RUNS_ARL, "seed": SEED, **mo_phong.experiment_a(rng, runs=RUNS_ARL)},
              "phase1_normal": phase1_check(rng)}
    (HERE / "ket_qua" / "bo_sung.json").write_text(json.dumps(report, indent=1), encoding="utf-8")

    print("average run length, known limits")
    for name, value in report["exact_arl"].items():
        sim = report["simulated_arl"][name]
        print(f"  {name:6s} exact {value:7.2f}   simulated {sim['arl']:7.2f} +/- {sim['standard_error']:.2f}"
              f"   no signal: {sim['runs_without_signal']}")
    print("Phase I, 48 normal subgroups against their own limits")
    for name, value in report["phase1_normal"].items():
        print(f"  {name}: {value}")
