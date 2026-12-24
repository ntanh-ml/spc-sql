"""Step 5: draw the PNG charts from the database and the JSON results.

Needs a font with Traditional Chinese (Microsoft JhengHei on Windows, Noto Sans CJK TC on Linux).
Run:  python ve_bieu_do.py        (after phan_tich.py and mo_phong.py)
"""
import json
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np

import phan_tich
import spc

HERE = Path(__file__).parent
OUT = HERE / "ket_qua"
INK, SOFT, GRID, SHADE = "#191919", "#666666", "#e7e7e7", "#f1f1f1"
BLUE, ORANGE, VIOLET, RED = "#257de0", "#f47230", "#6a4ce2", "#dc3c3d"
RULE_NAMES = {
    "W1": "W1：1 點超出 3σ", "W2": "W2：3 點中 2 點超出 2σ", "W3": "W3：5 點中 4 點超出 1σ",
    "W4": "W4：連續 8 點同一側", "N3": "N3：連續 6 點上升／下降", "R1": "R1：R 超出上限",
}
FAULTS = {"shift": "平均值偏移 +{}σ", "spread": "標準差變成 {} 倍", "drift": "平均值漂移到 +{}σ", "none": "沒有異常（誤報）"}

installed = {f.name for f in font_manager.fontManager.ttflist}
chinese = [f for f in ("Microsoft JhengHei", "Noto Sans CJK TC", "Noto Sans TC") if f in installed][:1]
plt.rcParams.update({
    "font.family": chinese + ["DejaVu Sans"],
    "font.size": 12, "text.color": INK, "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": SOFT,
    "axes.edgecolor": "#c2c2c2", "axes.spines.top": False, "axes.spines.right": False,
    "axes.unicode_minus": False, "figure.facecolor": "white",
})


def finish(fig, title, subtitle, name):
    fig.text(0.02, 0.965, title, fontsize=18, fontweight="bold", va="top")
    fig.text(0.02, 0.905, subtitle, fontsize=12, color=SOFT, va="top")
    fig.text(0.985, 0.965, "模擬資料", fontsize=13, color=SOFT, ha="right", va="top",
             bbox={"boxstyle": "round,pad=0.35", "facecolor": "white", "edgecolor": "#c2c2c2"})
    fig.savefig(OUT / name, dpi=130)
    plt.close(fig)
    print("saved", name)


def control_chart(con, machine_id, name, res):
    """X-bar chart above, R chart below. Diamonds are points where at least one rule signals (hollow: Phase I)."""
    group_no, _, data = phan_tich.load_groups(con, machine_id)
    xbar, r = spc.xbar_r(data)
    lim, fault = res["limits"], res["fault"]
    x_rules, x_phase1 = (set().union(*(res[part][k] for k in ("W1", "W2", "W3", "W4", "N3")))
                         for part in ("signal_groups", "phase1_signals"))
    r_rules, r_phase1 = (set(res[part]["R1"]) for part in ("signal_groups", "phase1_signals"))

    fig, axes = plt.subplots(2, 1, figsize=(13, 7.6), sharex=True, height_ratios=[1.5, 1])
    fig.subplots_adjust(left=0.07, right=0.88, top=0.82, bottom=0.08, hspace=0.12)
    charts = [(axes[0], xbar, x_rules, x_phase1, [(lim["x_limits"][1], "管制上限"), (lim["center"], "中心線"), (lim["x_limits"][0], "管制下限")], 4),
              (axes[1], r, r_rules, r_phase1, [(lim["r_limits"][1], "管制上限"), (lim["rbar"], "中心線")], 4)]
    for ax, y, flagged, checked, lines, digits in charts:
        ax.axvspan(fault["first_group"] - 0.5, fault["last_group"] + 0.5, color=SHADE, lw=0, zorder=0)
        ax.axvline(48.5, color=SOFT, lw=1, zorder=1)
        for value, label in lines:
            ax.axhline(value, color=SOFT, lw=1.3, ls=(0, (6, 4)), zorder=1)
            ax.text(243, value, f"{label} {value:.{digits}f}", va="center", fontsize=11, color=INK)
        ax.plot(group_no, y, color=BLUE, lw=1.3, zorder=2)
        hit = np.isin(group_no, list(flagged))
        ax.scatter(group_no[~hit], y[~hit], s=16, color=BLUE, zorder=3)
        ax.scatter(group_no[hit], y[hit], s=46, color=RED, marker="D", edgecolor="white", linewidth=0.8, zorder=4)
        old = np.isin(group_no, list(checked))
        ax.scatter(group_no[old], y[old], s=70, color="white", marker="D", edgecolor=RED, linewidth=2, zorder=4)
        ax.set_xlim(-1, 241)
    axes[0].set_ylabel("子組平均 X̄（mm）")
    axes[1].set_ylabel("子組全距 R（mm）")
    axes[1].set_ylim(0, None)
    axes[1].set_xlabel("子組編號（每 20 分鐘一組，每組 5 個）")
    low, high = axes[0].get_ylim()
    axes[0].set_ylim(low, high + 0.12 * (high - low))
    top = axes[0].get_ylim()[1]
    axes[0].text(24, top, "第一階段：建立界限", ha="center", va="top", color=SOFT)
    axes[0].text(fault["last_group"], top, FAULTS[fault["kind"]].format(fault["size"]), ha="right", va="top", color=INK)
    for g in res["phase1_signals"]["W1"]:
        axes[0].annotate(f"第 {g} 組", (g, xbar[g - 1]), xytext=(9, 0), textcoords="offset points", va="center", fontsize=11)
    phase1_note = ("空心菱形：第一階段觸發規則的點。這是正常的模擬資料，所以知道是誤報，保留。" if x_phase1 | r_phase1
                   else "第一階段（建立界限的 48 組）沒有點觸發規則。")
    finish(fig, f"{name} 的 X̄–R 管制圖",
           "紅色菱形：第二階段觸發至少一條規則的點。灰底：事先放入異常的區間；灰底以外的紅點是誤報，或異常剛結束的影響。\n" + phase1_note,
           f"bieu_do_kiem_soat_{name}.png")


def capability_chart(con, report):
    """Phase II readings of each machine, with the two normal curves behind Cpk and Ppk."""
    lsl, target, usl = con.execute("SELECT lsl, target, usl FROM spec").fetchone()
    fig, axes = plt.subplots(1, 3, figsize=(13, 5.6), sharey=True)
    fig.subplots_adjust(left=0.06, right=0.98, top=0.70, bottom=0.12, wspace=0.08)
    x = np.linspace(29.83, 30.17, 400)
    for i, (ax, (name, res)) in enumerate(zip(axes, report.items()), start=1):
        _, phase, data = phan_tich.load_groups(con, i)
        cap, fault = res["capability_phase2"], res["fault"]
        ax.hist(data[phase == 2].ravel(), bins=np.arange(29.8295, 30.1705, 0.01), density=True,
                color=BLUE, alpha=0.28, edgecolor="white", linewidth=1.2)
        for sigma, color, style, label in ((cap["sigma_within"], ORANGE, "-", "組內 σ（Cp、Cpk）"),
                                           (cap["sigma_overall"], VIOLET, (0, (5, 2)), "整體 σ（Pp、Ppk）")):
            ax.plot(x, np.exp(-((x - cap["mean"]) / sigma) ** 2 / 2) / sigma / np.sqrt(2 * np.pi),
                    color=color, lw=2.2, ls=style, label=label)
        ax.set_ylim(0, 13.5)
        for value, label in ((lsl, "規格下限"), (usl, "規格上限")):
            ax.axvline(value, color=INK, lw=1.3, ls=(0, (6, 4)))
            ax.text(value + (0.004 if value == lsl else -0.004), 13.4, f"{label}\n{value:.2f}", va="top",
                    ha="left" if value == lsl else "right", fontsize=11, color=SOFT)
        ax.set_title(f"{name}（{FAULTS[fault['kind']].format(fault['size'])}）\n"
                     f"Cp {cap['Cp']:.2f}  Cpk {cap['Cpk']:.2f}  Pp {cap['Pp']:.2f}  Ppk {cap['Ppk']:.2f}", fontsize=12.5)
        ax.set_xticks([29.85, 29.95, 30.05, 30.15])
        ax.set_xlabel("瓶蓋直徑（mm）")
        ax.set_yticks([])
        ax.spines["left"].set_visible(False)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.012, 0.875), ncols=2, frameon=False)
    finish(fig, "第二階段的製程能力：Cpk 看組內變異，Ppk 看全部變異",
           "", "nang_luc.png")


def detection_chart(sim):
    """Share of 5,000 runs in which each rule signals within 48 subgroups."""
    wanted = [("none", 0.0), ("shift", 0.7), ("spread", 1.8), ("drift", 2.0)]
    cases = {(c["kind"], c["size"]): c["rules"] for c in sim["C_detection"]}
    rules = list(RULE_NAMES)
    fig, axes = plt.subplots(1, 4, figsize=(13, 5.4), sharey=True)
    fig.subplots_adjust(left=0.19, right=0.97, top=0.74, bottom=0.12, wspace=0.12)
    for ax, key in zip(axes, wanted):
        values = [cases[key][k]["detected_pct"] for k in rules]
        ax.barh(range(len(rules)), values, height=0.5, color=SOFT if key[0] == "none" else BLUE)
        for y, k in enumerate(rules):
            ax.text(values[y] + 2, y, f"{values[y]:.0f}%", va="center", fontsize=12)
        ax.set_title(FAULTS[key[0]].format(key[1]), fontsize=13)
        ax.set_xlim(0, 125)
        ax.set_xticks([0, 50, 100])
        ax.grid(axis="x", color=GRID, lw=1)
        ax.set_axisbelow(True)
        ax.spines["left"].set_visible(False)
        ax.tick_params(length=0)
        ax.set_xlabel("發出警報的比例（%）")
    axes[0].set_yticks(range(len(rules)), [RULE_NAMES[k] for k in rules], color=INK)
    axes[0].invert_yaxis()
    finish(fig, "每條規則抓得到哪一種異常？", "48 個子組以內發出警報的比例，每種情況模擬 5,000 次。最左邊沒有異常，警報全是誤報。\n規則的 σ 是子組平均的標準差；異常的 σ 是單個瓶蓋的標準差。",
           "phat_hien.png")


if __name__ == "__main__":
    report = json.loads((OUT / "phan_tich.json").read_text(encoding="utf-8"))
    sim = json.loads((OUT / "mo_phong.json").read_text(encoding="utf-8"))
    con = sqlite3.connect(phan_tich.DB)
    for i, (name, res) in enumerate(report.items(), start=1):
        control_chart(con, i, name, res)
    capability_chart(con, report)
    detection_chart(sim)
    con.close()
