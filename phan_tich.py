"""Step 3: control limits from Phase I, monitoring in Phase II, capability, then compare with the known faults.

Writes ket_qua/phan_tich.json.      Run:  python phan_tich.py
"""
import json
import sqlite3
from pathlib import Path

import numpy as np

import spc

HERE = Path(__file__).parent
DB = HERE / "du_lieu" / "nap_chai.db"
CARRY = 7       # rules look back up to 7 points, so the 7 groups after a fault are counted apart


def load_groups(con, machine_id):
    """Readings of one machine as (group numbers, phases, array of shape (subgroups, 5))."""
    rows = con.execute(
        """SELECT g.group_no, l.phase, m.diameter_mm
           FROM measurement m JOIN subgroup g USING (subgroup_id) JOIN lot l USING (lot_id)
           WHERE l.machine_id = ? ORDER BY g.group_no, m.sample_no""", (machine_id,)).fetchall()
    if len(rows) % spc.N or any(rows[i][0] != rows[i + spc.N - 1][0] for i in range(0, len(rows), spc.N)):
        raise ValueError("a subgroup does not have exactly 5 readings, see query q8")
    table = np.array(rows).reshape(-1, spc.N, 3)
    return table[:, 0, 0].astype(int), table[:, 0, 1].astype(int), table[:, :, 2]


def signals(groups, limits):
    xbar, r = spc.xbar_r(groups)
    return spc.rule_signals((xbar - limits.center) / limits.sigma_xbar, r / limits.rbar)


def score(number, found, first, last):
    """Compare the signals with the known fault. number: subgroup numbers of Phase II."""
    faulty = (number >= first) & (number <= last)
    normal = (number < first) | (number > last + CARRY)
    found = {**found, "any": np.any(list(found.values()), axis=0)}
    rules = {}
    for name, flag in found.items():
        hits = number[flag & faulty]
        rules[name] = {
            "wait_groups": int(hits[0] - first + 1) if len(hits) else None,     # 1 = the first faulty subgroup
            "points_in_fault": int(len(hits)),
            "false_points": int((flag & normal).sum()),
        }
    return rules, int(normal.sum()), {name: number[flag].tolist() for name, flag in found.items()}


def limits_dict(limits):
    return {"center": limits.center, "rbar": limits.rbar, "sigma_within": limits.sigma,
            "x_limits": limits.x_limits, "r_limits": limits.r_limits}


def what_if_removed(number, data, monitor):
    """What if every Phase I subgroup outside the limits were removed, and the limits computed again?

    Repeats until no point is outside. Only a comparison: the project keeps all 48 subgroups (see README).
    `monitor(limits)` returns the Phase II score with those limits.
    """
    steps, removed, keep = [], [], np.ones(len(number), bool)
    while True:
        limits = spc.phase1_limits(data[keep])
        found = signals(data[keep], limits)
        outside = {"x": number[keep][found["W1"]].tolist(), "r": number[keep][found["R1"]].tolist()}
        steps.append({"removed": list(removed), "limits": limits_dict(limits), "outside": outside,
                      "phase2_rules": monitor(limits)})
        bad = sorted(set(outside["x"] + outside["r"]))
        if not bad:
            return steps
        removed += bad
        keep &= ~np.isin(number, bad)


def analyse_machine(con, machine_id):
    group_no, phase, data = load_groups(con, machine_id)
    lsl, usl = con.execute("SELECT lsl, usl FROM spec").fetchone()
    limits = spc.phase1_limits(data[phase == 1])
    kind, first, last, size = con.execute(
        "SELECT kind, first_group, last_group, size FROM injected_event WHERE machine_id = ?", (machine_id,)).fetchone()
    in_fault = (group_no >= first) & (group_no <= last)

    # Phase I: test the subgroups against the limits they produced, before using the limits.
    in_phase1 = signals(data[phase == 1], limits)
    number = group_no[phase == 2]
    monitor = lambda lim: score(number, signals(data[phase == 2], lim), first, last)[0]
    result = {
        "limits": limits_dict(limits),
        "phase1_signals": {name: group_no[phase == 1][flag].tolist() for name, flag in in_phase1.items()},
        "phase1_if_removed": what_if_removed(group_no[phase == 1], data[phase == 1], monitor),
        "capability_phase1": spc.capability(data[phase == 1], lsl, usl),
        "capability_phase2": spc.capability(data[phase == 2], lsl, usl),
        "capability_fault_only": spc.capability(data[in_fault], lsl, usl),
        "fault": {"kind": kind, "size": size, "first_group": first, "last_group": last},
    }

    # Monitoring: the known fault is used only here, to score the signals.
    result["rules"], result["normal_groups"], result["signal_groups"] = \
        score(number, signals(data[phase == 2], limits), first, last)
    return result


if __name__ == "__main__":
    con = sqlite3.connect(DB)
    report = {name: analyse_machine(con, i) for i, name in con.execute("SELECT * FROM machine").fetchall()}
    con.close()
    (HERE / "ket_qua" / "phan_tich.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")

    for name, res in report.items():
        lim, fault = res["limits"], res["fault"]
        print(f"\n{name}: X-bar limits {lim['x_limits'][0]:.4f} / {lim['center']:.4f} / {lim['x_limits'][1]:.4f} mm,"
              f" R upper limit {lim['r_limits'][1]:.4f} mm")
        print("  Phase I signals:", {k: v for k, v in res["phase1_signals"].items() if v} or "none")
        for step in res["phase1_if_removed"][1:]:
            new = step["limits"]
            print(f"    without {step['removed']}: X-bar {new['x_limits'][0]:.4f} / {new['center']:.4f} / {new['x_limits'][1]:.4f},"
                  f" R {new['r_limits'][1]:.4f}, then outside {step['outside']}")
        for label in ("phase1", "phase2", "fault_only"):
            c = res[f"capability_{label}"]
            print(f"  {label}: " + "  ".join(f"{k} {c[k]:.2f}" for k in ("Cp", "Cpk", "Pp", "Ppk")))
        print(f"  fault: {fault['kind']} {fault['size']}, groups {fault['first_group']}-{fault['last_group']};"
              f" normal groups {res['normal_groups']}")
        for rule, v in res["rules"].items():
            print(f"    {rule:4s} wait {str(v['wait_groups']):>4s}   points in fault {v['points_in_fault']:3d}   false points {v['false_points']:3d}")
