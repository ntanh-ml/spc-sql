"""Step 4: repeat the experiment thousands of times. The plan is in THIET_KE.md (written first).

Writes ket_qua/mo_phong.json.  One process, under a minute, small memory.      Run:  python mo_phong.py
"""
import json
from pathlib import Path

import numpy as np

import spc
from sinh_du_lieu import fault_profile

HERE = Path(__file__).parent
SEED = 2026
PHASE1, LEAD, FAULT, PHASE2 = 48, 48, 48, 144
RUNS_A, RUNS_BC, CHUNK = 10_000, 5_000, 500
X_RULES = ["W1", "W2", "W3", "W4", "N3"]
SETS = {"W1+R1": ["W1", "R1"], "W1-W4": ["W1", "W2", "W3", "W4"], "all": X_RULES + ["R1"]}
CASES = [("none", 0.0)] + [("shift", s) for s in (0.4, 0.7, 1.2)] \
    + [("spread", s) for s in (1.4, 1.8, 2.4)] + [("drift", s) for s in (1.0, 2.0, 3.0)]


def first_true(flag):
    """1-based position of the first True in each row, inf when there is none."""
    return np.where(flag.any(axis=1), flag.argmax(axis=1) + 1.0, np.inf)


def experiment_a(rng, length=4000, runs=RUNS_A):
    """Average run length with known limits, to compare with published values."""
    firsts = {k: [] for k in X_RULES}
    for _ in range(runs // CHUNK):
        found = spc.rule_signals(rng.standard_normal((CHUNK, length)))
        for k in X_RULES:
            firsts[k].append(first_true(found[k]))
    firsts = {k: np.concatenate(v) for k, v in firsts.items()}
    out = {}
    for name, rules in {"W1": ["W1"], "W1+W2": ["W1", "W2"], "W1+W3": ["W1", "W3"], "W1+W4": ["W1", "W4"],
                        "W1-W4": SETS["W1-W4"]}.items():
        length_of_run = np.min([firsts[k] for k in rules], axis=0)
        done = np.isfinite(length_of_run)
        out[name] = {"arl": float(length_of_run[done].mean()),
                     "standard_error": float(length_of_run[done].std(ddof=1) / np.sqrt(done.sum())),
                     "runs_without_signal": int((~done).sum())}
    return out


def monitor(rng, offset, factor):
    """CHUNK runs: limits from fresh Phase I data, then monitor subgroups with the given offset / spread."""
    xbar1, r1 = spc.xbar_r(rng.standard_normal((CHUNK, PHASE1, spc.N)))
    center, rbar = xbar1.mean(axis=1, keepdims=True), r1.mean(axis=1, keepdims=True)
    noise = rng.standard_normal((CHUNK, len(offset), spc.N))
    xbar, r = spc.xbar_r(offset[:, None] + noise * factor[:, None])
    found = spc.rule_signals((xbar - center) / (spc.A2 * rbar / 3), r / rbar)
    for name, rules in SETS.items():
        found[name] = np.any([found[k] for k in rules], axis=0)
    return found


def experiment_b(rng):
    """False alarms in 144 normal subgroups."""
    points, runs = {}, {}
    for _ in range(RUNS_BC // CHUNK):
        for k, flag in monitor(rng, np.zeros(PHASE2), np.ones(PHASE2)).items():
            points[k] = points.get(k, 0) + flag.sum()
            runs[k] = runs.get(k, 0) + flag.any(axis=1).sum()
    return {k: {"false_points_per_100_groups": float(100 * points[k] / (RUNS_BC * PHASE2)),
                "runs_with_false_alarm_pct": float(100 * runs[k] / RUNS_BC)} for k in points}


def experiment_c(rng, kind, size):
    """Wait from the start of the fault to the first signal."""
    offset, factor = fault_profile(kind, size, FAULT)
    offset, factor = np.concatenate([np.zeros(LEAD), offset]), np.concatenate([np.ones(LEAD), factor])
    waits = {}
    for _ in range(RUNS_BC // CHUNK):
        for k, flag in monitor(rng, offset, factor).items():
            waits.setdefault(k, []).append(first_true(flag[:, LEAD:]))
    out = {}
    for k, parts in waits.items():
        wait = np.concatenate(parts)
        median = float(np.median(wait))
        out[k] = {"detected_pct": float(100 * np.isfinite(wait).mean()),
                  "median_wait": median if np.isfinite(median) else None}
    return out


if __name__ == "__main__":
    rng = np.random.default_rng(SEED)
    report = {"A_run_length": experiment_a(rng), "B_false_alarms": experiment_b(rng),
              "C_detection": [{"kind": k, "size": s, "rules": experiment_c(rng, k, s)} for k, s in CASES]}
    (HERE / "ket_qua" / "mo_phong.json").write_text(json.dumps(report, indent=1), encoding="utf-8")

    print("A. average run length, known limits")
    for k, v in report["A_run_length"].items():
        print(f"  {k:6s} {v['arl']:7.1f} +/- {v['standard_error']:.1f}   no signal: {v['runs_without_signal']}")
    print("B. 144 normal subgroups")
    for k, v in report["B_false_alarms"].items():
        print(f"  {k:6s} {v['false_points_per_100_groups']:5.2f} false points per 100 groups,"
              f" {v['runs_with_false_alarm_pct']:5.1f} % of runs have at least one")
    print("C. detected within 48 groups (median wait)")
    names = list(report["C_detection"][0]["rules"])
    print("  " + " " * 12 + "".join(f"{n:>13s}" for n in names))
    for case in report["C_detection"]:
        cells = [f"{v['detected_pct']:5.1f}% ({'>48' if v['median_wait'] is None else format(v['median_wait'], 'g')})"
                 for v in case["rules"].values()]
        print(f"  {case['kind']:7s}{case['size']:4.1f} " + "".join(f"{c:>13s}" for c in cells))
