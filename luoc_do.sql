-- 資料表結構 Schema (SQLite)
-- 一個量測值的路徑 One reading:  measurement -> subgroup -> lot -> machine / spec
-- 模擬資料，非實廠數據 Simulated data, not from a real factory.

PRAGMA foreign_keys = ON;

DROP VIEW  IF EXISTS v_subgroup;
DROP TABLE IF EXISTS injected_event;
DROP TABLE IF EXISTS measurement;
DROP TABLE IF EXISTS subgroup;
DROP TABLE IF EXISTS lot;
DROP TABLE IF EXISTS spec;
DROP TABLE IF EXISTS machine;

-- 機台
CREATE TABLE machine (
    machine_id   INTEGER PRIMARY KEY,
    machine_name TEXT NOT NULL UNIQUE
);

-- 規格：規格下限 LSL、目標值、規格上限 USL
CREATE TABLE spec (
    spec_id   INTEGER PRIMARY KEY,
    item      TEXT NOT NULL,
    unit      TEXT NOT NULL,
    lsl       REAL NOT NULL,
    target    REAL NOT NULL,
    usl       REAL NOT NULL,
    CHECK (lsl < target AND target < usl)
);

-- 批號：一台機台一個班別一批。phase 1 = 建立管制界限，phase 2 = 用界限監控
CREATE TABLE lot (
    lot_id     INTEGER PRIMARY KEY,
    lot_no     TEXT NOT NULL UNIQUE,
    machine_id INTEGER NOT NULL REFERENCES machine(machine_id),
    spec_id    INTEGER NOT NULL REFERENCES spec(spec_id),
    work_date  TEXT NOT NULL,
    shift      TEXT NOT NULL CHECK (shift IN ('早班', '晚班')),
    phase      INTEGER NOT NULL CHECK (phase IN (1, 2))
);

-- 子組：每 20 分鐘連續取 5 個。group_no 是同一台機台從 1 開始的流水號
CREATE TABLE subgroup (
    subgroup_id INTEGER PRIMARY KEY,
    lot_id      INTEGER NOT NULL REFERENCES lot(lot_id),
    group_no    INTEGER NOT NULL,
    measured_at TEXT NOT NULL
);

-- 量測值
CREATE TABLE measurement (
    subgroup_id INTEGER NOT NULL REFERENCES subgroup(subgroup_id),
    sample_no   INTEGER NOT NULL CHECK (sample_no BETWEEN 1 AND 5),
    diameter_mm REAL NOT NULL,
    PRIMARY KEY (subgroup_id, sample_no)
);

-- 事先放進去的異常（標準答案）。只用來對答案，管制圖的計算不會讀這張表
CREATE TABLE injected_event (
    event_id    INTEGER PRIMARY KEY,
    machine_id  INTEGER NOT NULL REFERENCES machine(machine_id),
    kind        TEXT NOT NULL CHECK (kind IN ('shift', 'spread', 'drift')),
    first_group INTEGER NOT NULL,
    last_group  INTEGER NOT NULL,
    size        REAL NOT NULL,
    note        TEXT NOT NULL
);

CREATE INDEX idx_lot_machine    ON lot(machine_id, work_date);
CREATE INDEX idx_subgroup_lot   ON subgroup(lot_id);

-- 每個子組的平均 X̄ 與全距 R，後面的查詢都會用到
CREATE VIEW v_subgroup AS
SELECT l.machine_id,
       l.phase,
       l.work_date,
       l.shift,
       g.group_no,
       g.measured_at,
       COUNT(*)                                  AS n,
       AVG(m.diameter_mm)                        AS xbar,
       MAX(m.diameter_mm) - MIN(m.diameter_mm)   AS r
FROM measurement AS m
JOIN subgroup AS g ON g.subgroup_id = m.subgroup_id
JOIN lot      AS l ON l.lot_id = g.lot_id
GROUP BY g.subgroup_id;
