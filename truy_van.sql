-- 查詢集 Queries. 執行全部 Run all:  python chay_sql.py
-- 每個查詢以「-- [名稱]」開頭。只讀資料，不改資料。Each query starts with "-- [name]" and only reads.
-- 0.577 (A2) 和 2.114 (D4) 是 n = 5 的管制圖係數，來源見 spc.py。
-- SQLite 的比較結果是 0 或 1，可以直接 SUM；SQL Server 要改成 SUM(CASE WHEN ... THEN 1 ELSE 0 END)。
-- In SQLite a comparison is 0 or 1 and can be summed; SQL Server needs CASE WHEN, and every selected column in GROUP BY.

-- [q1_xbar_r]
-- 每個子組的平均 X̄ 和全距 R（這裡只列 M1 的前 6 組）。
-- Mean and range of every subgroup (first 6 of M1).  用到 JOIN + GROUP BY
SELECT ma.machine_name                                   AS machine,
       g.group_no,
       g.measured_at,
       ROUND(AVG(m.diameter_mm), 4)                      AS xbar,
       ROUND(MAX(m.diameter_mm) - MIN(m.diameter_mm), 3) AS r
FROM measurement AS m
JOIN subgroup AS g  ON g.subgroup_id = m.subgroup_id
JOIN lot      AS l  ON l.lot_id = g.lot_id
JOIN machine  AS ma ON ma.machine_id = l.machine_id
WHERE ma.machine_name = 'M1'
GROUP BY g.subgroup_id
ORDER BY g.group_no
LIMIT 6;

-- [q2_out_of_spec]
-- 各機台、各班別的不合格率：低於規格下限、高於規格上限各幾個。
-- Out-of-spec share by machine and shift.  用到多表 JOIN + 條件加總
SELECT ma.machine_name                                  AS machine,
       l.shift,
       COUNT(*)                                         AS pieces,
       SUM(m.diameter_mm < s.lsl)                       AS below_lsl,
       SUM(m.diameter_mm > s.usl)                       AS above_usl,
       ROUND(100.0 * SUM(m.diameter_mm < s.lsl OR m.diameter_mm > s.usl) / COUNT(*), 2) AS out_pct
FROM measurement AS m
JOIN subgroup AS g  ON g.subgroup_id = m.subgroup_id
JOIN lot      AS l  ON l.lot_id = g.lot_id
JOIN spec     AS s  ON s.spec_id = l.spec_id
JOIN machine  AS ma ON ma.machine_id = l.machine_id
GROUP BY ma.machine_id, l.shift
ORDER BY ma.machine_id, l.shift;

-- [q3_phase1_limits]
-- 用第一階段的子組算 X̄ 與 R 的管制界限（與 Python 的結果互相核對）。
-- Control limits from Phase I subgroups; a unit test compares them with Python.  用到 CTE
WITH phase1 AS (
    SELECT machine_id, COUNT(*) AS subgroups, AVG(xbar) AS center, AVG(r) AS rbar
    FROM v_subgroup
    WHERE phase = 1
    GROUP BY machine_id
)
SELECT ma.machine_name                    AS machine,
       p.subgroups,
       ROUND(p.center - 0.577 * p.rbar, 5) AS lcl_x,
       ROUND(p.center, 5)                  AS center,
       ROUND(p.center + 0.577 * p.rbar, 5) AS ucl_x,
       ROUND(p.rbar, 5)                    AS rbar,
       ROUND(2.114 * p.rbar, 5)            AS ucl_r
FROM phase1 AS p
JOIN machine AS ma ON ma.machine_id = p.machine_id
ORDER BY p.machine_id;

-- [q4_before_alarm]
-- 第二階段每台機台每天的第一個警報（X̄ 或 R 超出管制界限），連同它前面 3 個子組。
-- Phase II: first point outside the limits per machine and day, plus the 3 subgroups before it.
-- 用到多個 CTE + 自己和自己 JOIN。step = 0 是警報那一組，-3 是往前第 3 組
WITH phase1 AS (
    SELECT machine_id, AVG(xbar) AS center, AVG(r) AS rbar
    FROM v_subgroup
    WHERE phase = 1
    GROUP BY machine_id
),
first_alarm AS (
    SELECT v.machine_id, v.work_date, MIN(v.group_no) AS alarm_group
    FROM v_subgroup AS v
    JOIN phase1 AS p ON p.machine_id = v.machine_id
    WHERE v.phase = 2
      AND (ABS(v.xbar - p.center) > 0.577 * p.rbar OR v.r > 2.114 * p.rbar)
    GROUP BY v.machine_id, v.work_date
)
SELECT ma.machine_name                                   AS machine,
       a.alarm_group,
       v.group_no - a.alarm_group                        AS step,
       v.measured_at,
       ROUND((v.xbar - p.center) / (0.577 * p.rbar / 3), 2) AS xbar_in_sigma,
       ROUND(v.r / p.rbar, 2)                            AS r_over_rbar
FROM first_alarm AS a
JOIN v_subgroup AS v  ON v.machine_id = a.machine_id
                     AND v.group_no BETWEEN a.alarm_group - 3 AND a.alarm_group
JOIN phase1     AS p  ON p.machine_id = a.machine_id
JOIN machine    AS ma ON ma.machine_id = a.machine_id
ORDER BY a.machine_id, a.alarm_group, v.group_no;

-- [q5_run_of_8]
-- 第二階段連續 8 組都在中心線同一側（規則 W4）：每台機台、每天有幾個點符合。
-- Phase II: points that complete a run of 8 on one side of the center line.  用到視窗函數 ROWS 7 PRECEDING
WITH phase1 AS (
    SELECT machine_id, AVG(xbar) AS center
    FROM v_subgroup
    WHERE phase = 1
    GROUP BY machine_id
),
last8 AS (
    SELECT v.machine_id, v.work_date, v.group_no,
           SUM(v.xbar > p.center) OVER w AS above,
           SUM(v.xbar < p.center) OVER w AS below
    FROM v_subgroup AS v
    JOIN phase1 AS p ON p.machine_id = v.machine_id
    WHERE v.phase = 2
    WINDOW w AS (PARTITION BY v.machine_id ORDER BY v.group_no ROWS 7 PRECEDING)
)
SELECT ma.machine_name        AS machine,
       x.work_date,
       MIN(x.group_no)        AS first_group,
       COUNT(*)               AS points
FROM last8 AS x
JOIN machine AS ma ON ma.machine_id = x.machine_id
WHERE x.above = 8 OR x.below = 8
GROUP BY x.machine_id, x.work_date
ORDER BY x.machine_id, x.work_date;

-- [q6_day_to_day]
-- 每天的平均直徑，以及和前一天的差。只看平均值，看不出變異變大（M2），要看 mean_r。
-- Daily mean and the change from the day before; more spread (M2) shows only in mean_r.  用到視窗函數 LAG
WITH daily AS (
    SELECT machine_id, work_date, AVG(xbar) AS mean_mm, AVG(r) AS mean_r
    FROM v_subgroup
    GROUP BY machine_id, work_date
)
SELECT ma.machine_name        AS machine,
       d.work_date,
       ROUND(d.mean_mm, 4)    AS mean_mm,
       ROUND(d.mean_mm - LAG(d.mean_mm) OVER (PARTITION BY d.machine_id ORDER BY d.work_date), 4) AS change_mm,
       ROUND(d.mean_r, 4)     AS mean_r
FROM daily AS d
JOIN machine AS ma ON ma.machine_id = d.machine_id
ORDER BY d.machine_id, d.work_date;

-- [q7_smallest_margin]
-- 離規格界限最近的 5 批。margin 是最靠邊那一個離界限多遠；負數代表已經超出規格。
-- The 5 lots that came closest to a spec limit; a negative margin is out of spec.  用到視窗函數 RANK
WITH lot_margin AS (
    SELECT l.lot_no,
           COUNT(*)                                                        AS pieces,
           SUM(m.diameter_mm < s.lsl OR m.diameter_mm > s.usl)             AS out_of_spec,
           ROUND(MIN(MIN(m.diameter_mm - s.lsl, s.usl - m.diameter_mm)), 3) AS margin_mm
    FROM measurement AS m
    JOIN subgroup AS g ON g.subgroup_id = m.subgroup_id
    JOIN lot      AS l ON l.lot_id = g.lot_id
    JOIN spec     AS s ON s.spec_id = l.spec_id
    GROUP BY l.lot_id
)
SELECT RANK() OVER (ORDER BY margin_mm) AS place, lot_no, pieces, out_of_spec, margin_mm
FROM lot_margin
ORDER BY margin_mm, lot_no
LIMIT 5;

-- [q8_incomplete_groups]
-- 資料檢查：不是剛好 5 個量測值的子組。沒有任何一列才正常。
-- Data check: subgroups without exactly 5 readings. An empty result is good.  用到 LEFT JOIN + HAVING
SELECT g.subgroup_id, g.lot_id, COUNT(m.sample_no) AS readings
FROM subgroup AS g
LEFT JOIN measurement AS m ON m.subgroup_id = g.subgroup_id
GROUP BY g.subgroup_id
HAVING COUNT(m.sample_no) <> 5;

-- [q9_phase1_check]
-- 第一階段檢查：建立界限的子組裡，有沒有點超出自己算出來的界限。有的話要先查原因，再決定要不要剔除。
-- Phase I check: subgroups outside the limits they helped to set. Look for a cause before removing any.  用到 CTE + CASE
WITH phase1 AS (
    SELECT machine_id, AVG(xbar) AS center, AVG(r) AS rbar
    FROM v_subgroup
    WHERE phase = 1
    GROUP BY machine_id
)
SELECT ma.machine_name                                      AS machine,
       v.group_no,
       v.measured_at,
       ROUND((v.xbar - p.center) / (0.577 * p.rbar / 3), 2) AS xbar_in_sigma,
       ROUND(v.r / p.rbar, 2)                               AS r_over_rbar,
       CASE WHEN ABS(v.xbar - p.center) > 0.577 * p.rbar THEN 'X' ELSE '' END
       || CASE WHEN v.r > 2.114 * p.rbar THEN 'R' ELSE '' END AS outside_chart
FROM v_subgroup AS v
JOIN phase1  AS p  ON p.machine_id = v.machine_id
JOIN machine AS ma ON ma.machine_id = v.machine_id
WHERE v.phase = 1
  AND (ABS(v.xbar - p.center) > 0.577 * p.rbar OR v.r > 2.114 * p.rbar)
ORDER BY v.machine_id, v.group_no;
