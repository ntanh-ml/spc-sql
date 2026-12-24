"""Step 1: make the simulated bottle-cap diameters and store them in SQLite.

3 machines x 5 days x 2 shifts x 24 subgroups x 5 caps = 3,600 readings (fixed random seed).
Day 1 is Phase I (no fault inside). Days 2-5 are Phase II, with one known fault per machine.
Every number below was chosen by the author. Nothing comes from a real factory.

Run:  python sinh_du_lieu.py
"""
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
DB = HERE / "du_lieu" / "nap_chai.db"

SEED = 2026
N = 5                       # caps in one subgroup
GROUPS_PER_SHIFT = 24       # one subgroup every 20 minutes, 8 hours
DAYS = 5
GROUPS_PER_DAY = 2 * GROUPS_PER_SHIFT
GROUPS_PER_MACHINE = DAYS * GROUPS_PER_DAY

SIGMA = 0.035               # mm, normal cap-to-cap spread
LSL, TARGET, USL = 29.85, 30.00, 30.15
MACHINES = {1: ("M1", 30.000), 2: ("M2", 30.010), 3: ("M3", 29.995)}   # id: (name, normal mean)

# machine_id, kind, first group, last group, size, note.  Size is in units of SIGMA (spread: a factor).
EVENTS = [
    (1, "shift", 97, 144, 0.7, "平均值突然偏移 +0.7σ"),
    (2, "spread", 145, 192, 1.8, "標準差變成 1.8 倍"),
    (3, "drift", 193, 240, 2.0, "平均值慢慢漂移，最後到 +2.0σ"),
]


def fault_profile(kind: str, size: float, length: int) -> tuple[np.ndarray, np.ndarray]:
    """Return (mean offset in sigma, sigma factor) for each subgroup of a fault."""
    offset, factor = np.zeros(length), np.ones(length)
    if kind == "shift":
        offset[:] = size
    elif kind == "spread":
        factor[:] = size
    elif kind == "drift":
        offset = size * np.arange(1, length + 1) / length
    elif kind != "none":
        raise ValueError(kind)
    return offset, factor


def make_diameters(machine_id: int, rng: np.random.Generator) -> np.ndarray:
    """All readings of one machine, shape (subgroups, 5), rounded to 0.001 mm like a gauge."""
    offset, factor = np.zeros(GROUPS_PER_MACHINE), np.ones(GROUPS_PER_MACHINE)
    for mid, kind, first, last, size, _ in EVENTS:
        if mid == machine_id:
            part = slice(first - 1, last)
            offset[part], factor[part] = fault_profile(kind, size, last - first + 1)
    mean = MACHINES[machine_id][1] + offset * SIGMA
    noise = rng.standard_normal((GROUPS_PER_MACHINE, N))
    return np.round(mean[:, None] + noise * (SIGMA * factor)[:, None], 3)


def build(db_path) -> sqlite3.Connection:
    """Create all tables and fill them. Running it again gives the same data."""
    con = sqlite3.connect(db_path)
    con.executescript((HERE / "luoc_do.sql").read_text(encoding="utf-8"))
    con.executemany("INSERT INTO machine VALUES (?, ?)", [(i, name) for i, (name, _) in MACHINES.items()])
    con.execute("INSERT INTO spec VALUES (1, '瓶蓋直徑', 'mm', ?, ?, ?)", (LSL, TARGET, USL))

    rng = np.random.default_rng(SEED)
    start = datetime(2026, 1, 5, 8, 0)
    lots, groups, readings = [], [], []
    for machine_id, (name, _) in MACHINES.items():
        diameters = make_diameters(machine_id, rng)
        for i in range(GROUPS_PER_MACHINE):
            day, in_day = divmod(i, GROUPS_PER_DAY)
            shift_no, in_shift = divmod(in_day, GROUPS_PER_SHIFT)
            shift_start = start + timedelta(days=day, hours=8 * shift_no)
            if in_shift == 0:
                lot_no = f"{name}-{shift_start:%m%d}-{'AB'[shift_no]}"
                lots.append((len(lots) + 1, lot_no, machine_id, 1, f"{shift_start:%Y-%m-%d}",
                             ("早班", "晚班")[shift_no], 1 if day == 0 else 2))
            group_id = len(groups) + 1
            groups.append((group_id, len(lots), i + 1, f"{shift_start + timedelta(minutes=20 * in_shift):%Y-%m-%d %H:%M}"))
            readings += [(group_id, k + 1, float(x)) for k, x in enumerate(diameters[i])]

    con.executemany("INSERT INTO lot VALUES (?, ?, ?, ?, ?, ?, ?)", lots)
    con.executemany("INSERT INTO subgroup VALUES (?, ?, ?, ?)", groups)
    con.executemany("INSERT INTO measurement VALUES (?, ?, ?)", readings)
    con.executemany("INSERT INTO injected_event VALUES (?, ?, ?, ?, ?, ?, ?)",
                    [(k + 1, *event) for k, event in enumerate(EVENTS)])
    con.commit()
    return con


if __name__ == "__main__":
    DB.parent.mkdir(exist_ok=True)
    con = build(DB)
    for table in ("machine", "spec", "lot", "subgroup", "measurement", "injected_event"):
        print(f"{table:15s}{con.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]:6d} rows")
    con.close()
