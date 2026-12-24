# 模擬實驗設計 Simulation plan

> 這份設計在執行 `mo_phong.py` **之前**寫好；看到結果後沒有改異常大小、規則或次數。
> Written **before** running `mo_phong.py`. Fault sizes, rules and run counts were not changed after seeing the results.

**問題 Questions**

1. 製程正常時，每條規則多久會誤報一次？ How often does each rule give a false alarm when nothing is wrong?
2. 發生異常後，每條規則要等幾個子組才發現？ After a fault starts, how many subgroups until each rule signals?

**共同設定 Common settings**

- 子組 n = 5，常態分布，各點互相獨立；規則定義見 `spc.py` 的 `RULES`。
  Subgroups of 5, normal and independent readings; rule definitions in `spc.RULES`.
- 亂數種子 Seed: 2026.

| 實驗 | 做法 Method | 次數 Runs |
|---|---|---|
| A. 核對程式 Check the code | 管制界限已知，製程正常，一直跑到第一次誤報，平均長度與文獻的 ARL 比較。Known limits, in control, run to the first signal; compare the average run length with published values: W1 370.40, W1+W2 225.44, W1+W3 166.05, W1+W4 152.73 (Champ & Woodall 1987, Table 1, reproduced in the R package `spc`) and W1–W4 91.75 (NIST). | 10,000 |
| B. 誤報 False alarms | 每次先用 48 個正常子組估計界限，再監控 144 個正常子組（和資料集一樣長）。Estimate limits from 48 normal subgroups, then monitor 144 normal subgroups. | 5,000 |
| C. 發現異常 Detection | 48 個子組估計界限 → 48 個正常子組 → 48 個異常子組。只看異常開始之後的第一次警報；第 1 個異常子組算「第 1 組」。48 for limits → 48 normal → 48 faulty. Only the first signal at or after the start counts; the first faulty subgroup is number 1. | 每種 5,000 each |

**異常大小 Fault sizes in C**（粗體 = 資料集裡放的大小；bold = the size in the dataset）

- 偏移 shift: 0.4σ, **0.7σ**, 1.2σ
- 變異 spread: ×1.4, **×1.8**, ×2.4
- 漂移 drift（第 48 組到達 reached at subgroup 48）: 1.0σ, **2.0σ**, 3.0σ
- 對照組 control: 沒有異常 no fault。同樣 48 組裡也會有誤報，要和這一欄比才公平。The same 48 subgroups also contain false alarms, so detection must be compared with this column.

**回報 What is reported**：48 組內發出警報的比例，以及等待組數的中位數（沒發現的算「超過 48」）。
Share of runs with a signal within 48 subgroups, and the median wait (runs without a signal count as "more than 48").

## 後來補充 Added later

> 以下是看到 `mo_phong.py` 的結果**之後**才加的，在 `kiem_tra_bo_sung.py`。上面的實驗和數字沒有改。
> Added **after** seeing the results of `mo_phong.py`; it lives in `kiem_tra_bo_sung.py`. The experiments above were not changed.

- 原因 Why：實驗 A 的 W1+W4 比文獻多 2.2 個標準誤。Experiment A gave W1+W4 2.2 standard errors above the published value.
- 用馬可夫鏈直接算出 ARL（不用亂數），再用另一個種子（2027）模擬 60,000 次。Exact ARL from a Markov chain (no random numbers), then 60,000 runs with another seed (2027).
- 48 個正常子組拿自己的界限檢查，多常有點超出（20,000 次）。How often 48 normal subgroups show a point outside their own limits (20,000 runs).
