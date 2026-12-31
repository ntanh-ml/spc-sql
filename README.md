# SPC + SQL：瓶蓋直徑的 X̄–R 管制圖

[![tests](https://github.com/ntanh-ml/spc-sql/actions/workflows/tests.yml/badge.svg)](https://github.com/ntanh-ml/spc-sql/actions/workflows/tests.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**繁體中文** · [English](#english)

> **模擬資料，非實廠數據。** 這是一個練習專案：資料由程式產生，不代表工廠實務經驗。

![M3 的 X̄–R 管制圖](ket_qua/bieu_do_kiem_soat_M3.png)

**先看重點**（重複模擬，每種情況 5,000 次；詳見[結果](#結果)）

- 平均值偏移 +0.7σ：最快的規則是「5 點有 4 點超出 1σ」，中位數等 5 個子組；只看 3σ 界限要等 9 個。
- 變異變成 1.8 倍：R 管制圖最快，中位數 2 個子組。
- 規則越多，誤報越多：製程正常、監控 144 個子組時，只用 3σ 界限和 R 圖，65% 的模擬至少誤報一次；六條規則全開是 94%。
- 限制：資料是常態分布、互相獨立的模擬值，沒有用在真實製程上。

程式與文件大部分由 AI 程式助理撰寫（[說明](#授權與-ai-協助)）。

把瓶蓋直徑存進 SQLite，用 SQL 查詢，再用 Python 畫 X̄–R 管制圖、算製程能力。異常是事先放進去的，所以可以對答案：**哪一條規則抓到哪一種異常？等了幾個子組？沒有異常時會誤報（虛發警報）多少次？**

## 怎麼跑

需要 Python 3.12、NumPy、Matplotlib（SQLite 是 Python 內建的）。

```bash
pip install -r requirements.txt
python sinh_du_lieu.py    # 1. 產生資料，寫進 du_lieu/nap_chai.db
python chay_sql.py        # 2. 執行 truy_van.sql 的 9 個查詢
python phan_tich.py       # 3. 管制界限、規則、Cp / Cpk / Pp / Ppk
python mo_phong.py        # 4. 重複模擬（約 5 秒）
python ve_bieu_do.py      # 5. 畫圖
python kiem_tra_bo_sung.py   # 選用：補充核對（約 20 秒）
python -m unittest discover -s tests -v
```

| 檔案 | 做什麼 |
|---|---|
| `luoc_do.sql` | 資料表：機台、規格、批號、子組、量測值、放入的異常 |
| `sinh_du_lieu.py` | 產生模擬資料（固定亂數種子） |
| `truy_van.sql` | 9 個查詢：JOIN、GROUP BY、CTE、視窗函數 |
| `spc.py` | 只有公式：管制界限、規則、製程能力 |
| `kiem_tra_bo_sung.py` | 看到結果後補做的核對：ARL 精確值、60,000 次模擬、第一階段的誤報率 |
| `THIET_KE.md` | 模擬實驗的設計，執行前先寫好；後來補充的部分分開寫 |
| `tests/test_spc.py` | 15 個單元測試 |
| `ket_qua/` | 查詢結果、JSON、圖 |

檔名是越南文：sinh_du_lieu = 產生資料，truy_van = 查詢，phan_tich = 分析，mo_phong = 模擬，ve_bieu_do = 畫圖，kiem_tra_bo_sung = 補充核對，ket_qua = 結果。

重跑之後，git 可能顯示 `nap_chai.db` 和 `bo_sung.json` 有改變：資料表的內容相同，只是檔案的內部排列，以及小數最後幾位不同。

## 資料

3 台機台 × 5 天 × 2 班 × 24 個子組 × 5 個 = 3,600 個量測值。規格 30.00 ± 0.15 mm，正常時 σ = 0.035 mm（都是自己設定的數字）。

- **第一階段（Phase I）**：第 1 天，每台 48 個子組，用來計算管制界限。
- **第二階段（Phase II）**：第 2–5 天，每台 192 個子組，界限固定不動，只監控。
- 每台機台在第二階段放入一種異常，長度都是 48 個子組：M1 平均值偏移 +0.7σ、M2 標準差變成 1.8 倍、M3 平均值慢慢漂移到 +2.0σ。這裡的 σ 是**單個瓶蓋**的標準差（0.035 mm）；換成子組平均的標準差，+0.7σ 大約是 1.6 倍（0.7 × √5）。

## 方法

**管制界限**（n = 5）：X̄ 圖 = X̿ ± A2·R̄，R 圖上限 = D4·R̄，下限 = D3·R̄ = 0；A2 = 0.577、D3 = 0、D4 = 2.114、d2 = 2.326 [1][2]。

**規則**（X̄ 圖的 1σ、2σ、3σ 是「子組平均」的標準差，3σ = A2·R̄）：

| 代號 | 這個專案使用的定義 |
|---|---|
| W1 | 1 個點超出 3σ 管制界限 |
| W2 | 連續 3 點中有 2 點在同一側超出 2σ |
| W3 | 連續 5 點中有 4 點在同一側超出 1σ |
| W4 | 連續 8 點在中心線同一側 |
| N3 | 連續 6 點一直上升或一直下降 |
| R1 | R 管制圖有 1 個點超出上限 |

W2、W3 還要求最新的那一點自己也超出，所以警報一定落在看起來異常的點上。

W1–W4 是 Western Electric 規則 [3]；N3 是 Nelson 的第 3 條 [4]。Nelson 的「同一側」用連續 9 點，這裡用 8 點，不同軟體的設定可能不一樣。

**製程能力**：Cp、Cpk 用**組內** σ（R̄ / d2），只看同一個子組裡的差異；Pp、Ppk 用**整體** σ（所有量測值的標準差），子組之間的偏移和漂移也算進去 [5]。製程穩定時兩者接近；Ppk 明顯比 Cpk 低，常見的原因是平均值在偏移或漂移。Cp 和 Pp 只看寬度，Cpk 和 Ppk 還看有沒有置中。

## 結果

### 先檢查第一階段

用界限監控之前，要先拿建立界限的 48 個子組自己檢查一次（SQL 查詢 q9）。

| 機台 | X̄ 圖超出 | R 圖超出 | 其他規則 |
|---|---|---|---|
| M1 | **第 10 組**（30.0544 mm，管制上限 30.0490） | 無 | W4：第 12 組（連續 8 點裡包含第 10 組） |
| M2 | 無 | 無 | 無 |
| M3 | 無 | 無 | 無 |

**一般做法**：先查這一點的原因（量測、換料、調機）。找得到原因才剔除，重算界限，再檢查一次；找不到就不能只因為「超出」而刪掉。

**這裡的做法：保留。** 第一階段是程式產生的正常資料，沒有放入異常，所以知道第 10 組是誤報。這種情況不少見：模擬 20,000 次，48 個正常子組裡，X̄ 或 R 至少有一點超出自己界限的占 28%。

如果剔除，M1 的界限會這樣變：

| 使用的子組 | X̄ 管制下限 / 中心線 / 上限 | R 管制上限 | 還有誰超出 |
|---|---|---|---|
| 全部 48 組（採用） | 29.9560 / 30.0025 / 30.0490 | 0.1704 | 第 10 組（X̄） |
| 剔除第 10 組 | 29.9556 / 30.0014 / 30.0472 | 0.1678 | 第 38 組（R = 0.170） |
| 再剔除第 38 組 | 29.9570 / 30.0017 / 30.0463 | 0.1636 | 無 |

剔除一點，界限變窄，原本在界限內的第 38 組就變成超出：只看數字一直刪，會把正常的變異也刪掉。三種界限下，M1 第二階段六條規則的等待組數都一樣；六條合計的警報點數、誤報點數最多只差 1 點。

### 這一份資料

「等待」= 異常開始後第幾個子組第一次發出警報（1 = 第一個異常子組）；— = 48 組內沒有警報。

| 機台與異常 | W1 | W2 | W3 | W4 | N3 | R1 | 正常子組的誤報點數（六條合計） |
|---|---|---|---|---|---|---|---|
| M1 偏移 +0.7σ | 7 | 7 | 6 | 8 | 14 | 17 | 1 / 137 |
| M2 標準差 ×1.8 | 1 | 34 | 25 | 28 | — | 2 | 1 / 137 |
| M3 漂移到 +2.0σ | 18 | 5 | 14 | 14 | — | — | 7 / 144 |

只有一份資料，等待組數受運氣影響，要看下面的重複模擬。異常剛結束後的 7 個子組另外處理，不算誤報，因為規則會往回看前幾點。

3,600 個瓶蓋只有 1 個超出規格（M2），但三種異常都有警報：管制圖看的是「製程有沒有變」，不是「產品合不合格」。

每格依序是：第一階段 → 第二階段（4 天合計） → 只算異常的 48 組。

| | Cp | Cpk | Pp | Ppk |
|---|---|---|---|---|
| M1 | 1.44 → 1.43 → 1.38 | 1.42 → 1.37 → 1.15 | 1.34 → 1.37 → 1.40 | 1.32 → 1.32 → 1.16 |
| M2 | 1.41 → 1.21 → 0.82 | 1.34 → 1.14 → 0.77 | 1.39 → 1.16 → 0.82 | 1.32 → 1.10 → 0.77 |
| M3 | 1.46 → 1.43 → 1.50 | 1.38 → 1.38 → 1.18 | 1.46 → 1.25 → 1.30 | 1.37 → 1.21 → 1.02 |

- M2 的變異變大，四個指標一起下降。
- M3 是漂移：4 天合計，Cp 幾乎沒變，Pp 從 1.46 降到 1.25。子組裡面的差異沒變，子組之間變了。
- M3 的 Cpk 還是 1.38，有一部分是巧合：第一階段的平均值偏低（29.991），漂移反而把 4 天的平均推近中心（30.005）。只算漂移的 48 組，Cpk 是 1.18，Ppk 是 1.02。所以 Cpk 不是看不到平均值，而是合計的時間一長，問題就被平均掉。
- M1 的偏移也一樣：4 天合計幾乎看不出來，只算異常的 48 組，Cpk 是 1.15。
- M1 第一階段沒有放入異常，Pp 卻比 Cp 低 0.10。正常資料裡 Pp / Cp 低到 0.93 的只有約 0.8%（20,000 次模擬），是少見的隨機結果。在實際工作上，這和第 10 組一樣，是要回頭檢查第一階段的訊號。
- 第二階段的製程不穩定，這些指標只用來比較，不能當成「能力」的保證。

![第二階段的製程能力](ket_qua/nang_luc.png)

### 重複模擬

設計見 [`THIET_KE.md`](THIET_KE.md)。先核對程式：界限已知、製程正常時，平均幾個點誤報一次，也就是平均連串長度（ARL）（10,000 次）。

| 規則 | 模擬 10,000 次（± 標準誤） | 精確值（馬可夫鏈） | 文獻 | 補充：另一個種子 60,000 次 |
|---|---|---|---|---|
| W1 | 371.9 ± 3.7 | 370.40 | 370.40 [6] | 370.3 ± 1.5 |
| W1 + W2 | 228.6 ± 2.3 | 225.44 | 225.44 [6] | 225.2 ± 0.9 |
| W1 + W3 | 167.9 ± 1.6 | 166.05 | 166.05 [6] | 166.4 ± 0.7 |
| W1 + W4 | 156.2 ± 1.5 | 152.73 | 152.73 [6] | 151.6 ± 0.6 |
| W1–W4 | 92.7 ± 0.9 | 91.75 | 91.75 [3] | 91.6 ± 0.4 |

第一次模擬的 W1 + W4 比文獻多 2.2 個標準誤，所以補做兩個核對（`kiem_tra_bo_sung.py`）。用同樣的規則定義，不靠亂數直接算，五個值都和文獻一致；換種子再模擬，W1 + W4 這次反而偏低 1.9 個標準誤。一次偏高、一次偏低，規則定義又對得上，所以差距來自抽樣誤差：每次等待的長短差很多（標準差和平均值差不多大），平均 10,000 次仍有 ±1.5 的誤差，而且一次比較五個值，本來就比較容易有一個偏得多。

接著模擬實際做法：用 48 個子組估計界限，再監控。每種情況 5,000 次。數字是 48 個子組內發出警報的比例，括號是等待組數的中位數。

| 異常 | W1 | W2 | W3 | W4 | N3 | R1 | 六條一起用 |
|---|---|---|---|---|---|---|---|
| **沒有異常（全是誤報）** | 15% | 12% | 20% | 23% | 11% | 24% | **64%** |
| 偏移 +0.7σ | 95%（9） | 99%（6） | 100%（5） | 100%（8） | 13% | 22% | 100%（4） |
| 標準差 ×1.8 | 99%（7） | 93%（13） | 75%（25） | 20% | 12% | 100%（2） | 100%（2） |
| 漂移到 +2.0σ | 100%（20） | 100%（18） | 100%（15） | 100%（17） | 13% | 23% | 100%（12） |

![每條規則抓得到哪一種異常](ket_qua/phat_hien.png)

- **偏移**：W3 最快，中位數 5 組；W1 要 9 組。
- **變異變大**：R 管制圖最快，中位數 2 組。W4 和沒有異常時差不多，等於抓不到。
- **慢慢漂移**：W3 中位數 15 組。名字最像「抓趨勢」的 N3 反而只有 13%，和誤報的 11% 差不多，因為每一步的漂移比子組平均的雜訊小很多。
- **代價是誤報**：正常製程監控 144 個子組，只用 W1 + R1 時，65% 的模擬至少誤報一次；六條全開是 94%。規則不是越多越好。

其他異常大小（較小、較大）在 `ket_qua/mo_phong.json`。

## SQL 查詢

完整結果在 [`ket_qua/sql.md`](ket_qua/sql.md)。

| 查詢 | 回答什麼 | 用到 |
|---|---|---|
| q1 | 每個子組的 X̄ 和 R | JOIN、GROUP BY |
| q2 | 各機台、各班別的不合格率 | 條件加總 |
| q3 | 第一階段的管制界限 | CTE |
| q4 | 第二階段每天第一個警報，以及它前面 3 個子組 | 多個 CTE、自己 JOIN 自己 |
| q5 | 第二階段連續 8 點在同一側 | 視窗函數 `ROWS 7 PRECEDING` |
| q6 | 每天平均值和前一天的差 | `LAG` |
| q7 | 離規格界限最近的 5 批 | `RANK` |
| q8 | 資料檢查：不是 5 個量測值的子組 | LEFT JOIN、HAVING |
| q9 | 第一階段有沒有點超出自己的界限 | CTE、CASE |

q3、q4、q5、q9 和 Python 的計算結果由單元測試互相核對。

語法是 SQLite。換成 SQL Server 時，`SUM(比較式)` 要改成 `SUM(CASE WHEN … THEN 1 ELSE 0 END)`，`LIMIT` 改成 `TOP`，`GROUP BY` 也要列出所有沒有彙總的欄位。沒有在 SQL Server 上實際執行過。

## 限制

- 資料是常態分布、各點互相獨立，偏移和變異變大是突然開始、突然結束。真實製程常有自相關、換料、量測誤差，誤報率和等待組數都會不同。
- 第一階段保留了 M1 第 10 組，理由是「知道資料正常」。真實資料不會有這個答案，一定要查原因。
- 沒有做量測系統分析（GR&R），也沒有做 EWMA 或 CUSUM。
- 結果只適用於這裡設定的子組大小、異常大小和規則定義。

## 參考資料

1. University of York, [Factors useful in the Construction of Control Charts](https://www.york.ac.uk/depts/maths/histstat/tables/controlfactors.pdf)
2. NIST/SEMATECH e-Handbook, [X̄ and R charts](https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc321.htm)（D4 印為 2.115；單元測試用數值積分得到 2.1145）
3. NIST/SEMATECH e-Handbook, [WECO rules and ARL](https://www.itl.nist.gov/div898/handbook/pmc/section3/pmc32.htm)
4. SAS/QC, [Tests for special causes](https://support.sas.com/documentation/cdl/en/qcug/68161/HTML/default/qcug_shewhart_sect493.htm)（編號依 Nelson 1984、1985）
5. Minitab Blog, [Cpk vs. Ppk](https://blog.minitab.com/en/process-capability-statistics-cpk-vs-ppk)；Cp、Cpk 公式與測試用例題：[NIST](https://www.itl.nist.gov/div898/handbook/pmc/section1/pmc16.htm)
6. R package `spc`, [xshewhartrunsrules.arl](https://search.r-project.org/CRAN/refmans/spc/html/xshewhartrunsrules.arl.html)（轉載 Champ & Woodall 1987 的 Table 1；沒有直接查閱原論文）

## 授權與 AI 協助

MIT License。程式與文件大部分由 AI 程式助理撰寫；每個腳本都實際執行過，文中的數字來自執行結果。

---

## English

**X̄–R control charts for bottle-cap diameters, with SQLite and Python.**

> **Simulated data, not from a real factory.** This is a practice project. It does not represent shop-floor experience.

**In short** (5,000 simulated runs per case)

- Mean shift of +0.7σ: the quickest single rule is "4 of 5 beyond 1σ", with a median wait of 5 subgroups; the plain 3σ limit needs 9.
- Spread ×1.8: the R chart is quickest, with a median wait of 2 subgroups.
- More rules mean more false alarms: over 144 normal subgroups, 65% of runs had at least one with the 3σ limit and the R chart, and 94% with all six rules.
- Limit: the readings are simulated, normal and independent. Nothing here was used on a real process.

Most of the code and documentation was written by AI coding assistants.

The readings are generated with known faults inside, so the charts can be scored: which rule catches which fault, after how many subgroups, and how often do the rules raise a false alarm when nothing is wrong?

**Run it:** the commands are in [怎麼跑](#怎麼跑) above (Python 3.12, NumPy, Matplotlib). File names are Vietnamese: *sinh_du_lieu* = make data, *truy_van* = queries, *phan_tich* = analysis, *mo_phong* = simulation, *ve_bieu_do* = draw charts, *kiem_tra_bo_sung* = extra checks, *ket_qua* = results. After a rerun, git may show `nap_chai.db` and `bo_sung.json` as changed: the tables hold the same data, only the internal layout of the file and the last decimal places differ.

**Data.** 3 machines × 5 days × 2 shifts × 24 subgroups × 5 caps = 3,600 readings; specification 30.00 ± 0.15 mm; normal σ 0.035 mm (all chosen by the author). Day 1 is Phase I (48 subgroups per machine, used to set the limits). Days 2–5 are Phase II (limits fixed, monitoring only). Each machine gets one fault lasting 48 subgroups: M1 a mean shift of +0.7σ, M2 a 1.8× standard deviation, M3 a slow drift up to +2.0σ. Here σ is that of a single cap, so +0.7σ is about 1.6 standard deviations of a subgroup mean (0.7 × √5).

**Rules.** W1: one point beyond 3σ. W2: 2 of 3 beyond 2σ, same side. W3: 4 of 5 beyond 1σ, same side. W4: 8 in a row on one side. N3: 6 in a row rising or falling. R1: a range above the upper limit of the R chart. In the rules, σ is that of the subgroup mean (3σ = A2·R̄). For W2 and W3 the newest point itself must also be beyond the line.

**Capability.** Cp and Cpk use the within-subgroup σ (R̄ / d2). Pp and Ppk use the overall σ of all readings, so shifts and drifts between subgroups count too.

**Phase I check, done before the limits are used** (SQL query q9)

- M1 subgroup 10 is above the upper X̄ limit (30.0544 against 30.0490 mm), and it also makes subgroup 12 complete a run of 8 (W4). No R value is outside. M2 and M3 have no signal.
- Usual practice: look for a cause first; remove the point and recompute only when a cause is found, then check again.
- Here it was **kept**. Phase I was generated without any fault, so this is known to be a false alarm. It is not unusual: in 20,000 simulated runs, 28% of normal 48-subgroup sets had at least one X̄ or R point outside their own limits.
- If it were removed, the X̄ limits would move from 29.9560 / 30.0490 to 29.9556 / 30.0472 mm and the R limit from 0.1704 to 0.1678. Subgroup 38 (R = 0.170) would then fall outside; removing that too gives 29.9570 / 30.0463 and 0.1636. Deleting by numbers alone trims normal variation. For M1, the wait of every rule in Phase II is the same with all three sets of limits.

**Results on this dataset**

- All three faults raised alarms, although only 1 of 3,600 caps was out of specification. The first alarm from any rule came at faulty subgroup 6 (M1), 1 (M2) and 5 (M3).
- M3 (drift): over the four Phase II days Cp hardly changed (1.46 to 1.43) while Pp fell from 1.46 to 1.25: the spread inside subgroups stayed the same, the subgroups moved.
- Cpk of M3 stayed at 1.38 partly by coincidence: its Phase I mean was low (29.991) and the drift pushed the four-day mean closer to the center (30.005). Over the 48 drifting subgroups alone, Cpk was 1.18 and Ppk 1.02. Cpk does see the mean; a long pooling period hides the problem.
- M2 (more spread): all four indices fell; Cpk went from 1.34 to 1.14, and to 0.77 over the 48 faulty subgroups alone.
- M1 in Phase I has Pp 0.10 below Cp with no fault inside. Only about 0.8% of simulated normal Phase I sets reach a Pp / Cp of 0.93 or lower, so this is a rare random result; in real work it would be a reason to look at Phase I again.
- Phase II was not stable, so these indices are only for comparison, not a statement of capability.

**Results over 5,000 simulated runs per case** (plan written first in [`THIET_KE.md`](THIET_KE.md); limits estimated from 48 subgroups). Share of runs with a signal within 48 subgroups, median wait in brackets:

| Fault | W1 | W2 | W3 | W4 | N3 | R1 | All six |
|---|---|---|---|---|---|---|---|
| **None (all false alarms)** | 15% | 12% | 20% | 23% | 11% | 24% | **64%** |
| Shift +0.7σ | 95% (9) | 99% (6) | 100% (5) | 100% (8) | 13% | 22% | 100% (4) |
| Spread ×1.8 | 99% (7) | 93% (13) | 75% (25) | 20% | 12% | 100% (2) | 100% (2) |
| Drift to +2.0σ | 100% (20) | 100% (18) | 100% (15) | 100% (17) | 13% | 23% | 100% (12) |

- The R chart is the quickest for extra spread; W3 is the quickest single rule for the shift and the drift.
- The "6 in a row" trend rule hardly notices the slow drift: 13%, against 11% false alarms with no fault.
- More rules mean more false alarms. Over 144 normal subgroups, 65% of runs had at least one false alarm with W1 + R1, and 94% with all six rules.
- Code check: the simulated average run lengths are close to published values, for example 371.9 ± 3.7 against 370.40 for W1 and 92.7 ± 0.9 against 91.75 for W1–W4. The largest gap was W1 + W4, 156.2 ± 1.5 (10,000 runs) against 152.73, or 2.2 standard errors. Two checks were added afterwards in `kiem_tra_bo_sung.py`: an exact calculation with a Markov chain, using the same rule definitions, gives all five published values, and 60,000 runs with another seed gave 151.6 ± 0.6, this time 1.9 standard errors low. The gap is sampling error.

**Limits.** Readings are normal and independent, and the shift and spread faults start and stop abruptly; real processes often have autocorrelation and gauge error, so the numbers will differ. Subgroup 10 of M1 was kept only because the data are known to be normal; real data never come with that answer. No gauge study (GR&R), EWMA or CUSUM.

**SQL.** Nine queries in `truy_van.sql` (joins, CTEs, `LAG`, `RANK`, a rolling window for the run of 8, data checks); results in [`ket_qua/sql.md`](ket_qua/sql.md). The syntax is SQLite. SQL Server would need `CASE WHEN` inside `SUM`, `TOP` instead of `LIMIT`, and all non-aggregated columns in `GROUP BY`; that version has not been run.

**Tests.** 15 unit tests: chart constants recomputed by numerical integration, exact run lengths against published values, limits worked by hand, the NIST capability example, Cpk recomputed in plain Python, a second slow version of the X̄ run rules, SQL results against Python results, and a missing reading that must be detected.

**License and AI assistance.** MIT. Most of the code and documentation was written by AI coding assistants; every script was run, and the numbers above come from those runs. References are listed in [參考資料](#參考資料).
