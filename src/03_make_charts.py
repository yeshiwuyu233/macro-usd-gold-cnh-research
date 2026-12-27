"""
03_make_charts.py  (v3 - 12 Wind Institutional Authority macro research charts, 300 DPI)
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager

BASE_DIR = Path(__file__).resolve().parent.parent
PROC_DIR = BASE_DIR / "data" / "processed"
OUT_DIR = BASE_DIR / "output"
FIG_DIR = OUT_DIR / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

NAVY = "#1B365D"
RED = "#B83227"
GOLD = "#C8962E"
TEAL = "#2A7B88"
SLATE = "#64748B"
LIGHT_GRAY = "#E2E8F0"
DARK = "#1E293B"
GREEN = "#2E7D57"

SOURCE_ALL = "资料来源：Wind 金融终端、FRED、Yahoo Finance、新浪财经，作者测算"


def setup_font() -> None:
    preferred = ["PingFang SC", "Hiragino Sans GB", "STHeiti", "Heiti TC", "Songti SC"]
    avail = {f.name for f in font_manager.fontManager.ttflist}
    chosen = next((n for n in preferred if n in avail), None)
    if chosen:
        plt.rcParams["font.sans-serif"] = [chosen, "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.facecolor"] = "white"
    plt.rcParams["axes.facecolor"] = "white"
    plt.rcParams["savefig.facecolor"] = "white"
    plt.rcParams["font.size"] = 9.0
    plt.rcParams["axes.edgecolor"] = "#CBD5E1"
    plt.rcParams["axes.linewidth"] = 0.8
    print(f"Using font: {chosen}")


def style_ax(ax, grid_axis: str = "y") -> None:
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis=grid_axis, color=LIGHT_GRAY, linestyle="-", linewidth=0.65, zorder=0)
    ax.tick_params(colors=DARK, labelsize=8.0, length=3)


def decorate(fig, title: str, subtitle: str, source: str = SOURCE_ALL) -> None:
    fig.text(0.055, 0.972, title, fontsize=12.6, fontweight="bold", color=NAVY, va="top")
    fig.text(0.055, 0.972 - 18 / (72 * fig.get_figheight()), subtitle, fontsize=8.2, color=SLATE, va="top")
    fig.add_artist(plt.Line2D([0.055, 0.965], [0.050, 0.050], color=LIGHT_GRAY, linewidth=0.8, transform=fig.transFigure))
    fig.text(0.055, 0.024, source, fontsize=7.2, color=SLATE, va="center")


def save_chart(fig, path: Path) -> None:
    """Check rendered text at export resolution, including titles and legends."""
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    boxes = []
    outside = set()
    for ax in fig.axes:
        for axis in (ax.xaxis, ax.yaxis):
            low, high = sorted(axis.get_view_interval())
            for tick in axis.get_major_ticks():
                if not axis.get_visible() or not low <= tick.get_loc() <= high:
                    outside.update((tick.label1, tick.label2))
    for text in fig.findobj(matplotlib.text.Text):
        if text in outside or not text.get_visible() or not text.get_text().strip():
            continue
        rect = matplotlib.text.Text.get_window_extent(text, renderer)
        if rect.width <= 0 or rect.height <= 0 or not fig.bbox.overlaps(rect):
            continue
        if not fig.bbox.contains(*rect.min) or not fig.bbox.contains(*rect.max):
            print(f"[layout] {path.name} check bounds: {text.get_text()!r}")
        for other, label in boxes:
            if rect.overlaps(other):
                print(f"[layout] {path.name} check spacing: {label!r} / {text.get_text()!r}")
        boxes.append((rect, text.get_text()))
    fig.savefig(path, dpi=300)


def make_fig01(fv: pd.DataFrame, res: dict) -> None:
    finfo = res["fair_value_gap"]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10.0, 5.7), dpi=300, sharex=True, gridspec_kw={"height_ratios": [1.26, 1.0]})

    ax1.axvspan(pd.Timestamp("2022-03-01"), pd.Timestamp("2026-12-24"), color="#FEF2F2", alpha=0.5, zorder=0)
    ax1.axvline(pd.Timestamp("2022-03-01"), color=RED, linestyle="--", linewidth=0.9, alpha=0.75)
    ax1.plot(fv.index, fv["GC_F"], color=GOLD, linewidth=1.8, label="COMEX 实际金价（美元/盎司）", zorder=3)
    ax1.plot(fv.index, fv["Gold_Fair_TIPS"], color=NAVY, linewidth=1.4, linestyle="--", label="TIPS+DXY 锚定期外推隐含公允价", zorder=2)
    ax1.fill_between(
        fv.index, fv["GC_F"], fv["Gold_Fair_TIPS"],
        where=(fv["GC_F"] >= fv["Gold_Fair_TIPS"]) & (fv.index >= pd.Timestamp("2022-01-01")),
        color=RED, alpha=0.14, label="样本外“脱锚溢价”", interpolate=True,
    )
    ax1.set_ylabel("美元/盎司", fontsize=8.5, color=DARK)
    ax1.set_title("（a）COMEX 实际金价 vs 2016–2021 传统模型外推的“TIPS+DXY 公允价”", fontsize=9.3, fontweight="bold", color=DARK, pad=6)
    style_ax(ax1, "y")
    ax1.legend(loc="upper left", frameon=True, facecolor="white", edgecolor=LIGHT_GRAY, fontsize=7.6)
    ax1.annotate(
        f"实际 {finfo['latest_actual']:,.0f}\n公允 {finfo['latest_fair']:,.0f}",
        xy=(fv.index[-1], finfo["latest_actual"]), xytext=(-8, 8), textcoords="offset points",
        fontsize=7.0, fontweight="bold", color="#926C18", ha="right",
        bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="#E2E8F0", alpha=0.92),
    )

    l1, = ax2.plot(fv.index, fv["Decouple_Gap_Pct"], color=RED, linewidth=1.5, label=f"脱锚溢价率（左轴，%｜峰值 {finfo['peak_gap_pct']:+.0f}%）")
    ax2.axhline(0, color=DARK, linewidth=0.7, linestyle=":")
    ax2.set_ylabel("脱锚溢价率（%）", fontsize=8.5, color=RED)
    ax2.set_title(f"（b）“脱锚溢价率”与美国联邦总债务（全样本 r = {finfo['corr_gap_debt_full']:+.2f}，2022后 r = {finfo['corr_gap_debt_post2022']:+.2f}）", fontsize=9.3, fontweight="bold", color=DARK, pad=6)
    style_ax(ax2, "y")
    ax2r = ax2.twinx()
    ax2r.spines["top"].set_visible(False)
    ax2r.spines["left"].set_visible(False)
    ax2r.spines["right"].set_color("#CBD5E1")
    l2, = ax2r.plot(fv.index, fv["Fed_Debt_T"], color=NAVY, linewidth=1.5, label=f"美国联邦总公共债务（右轴，万亿美元｜最新 {res['headline']['fed_debt_end_t']:.1f}T）")
    ax2r.set_ylabel("万亿美元", fontsize=8.5, color=NAVY)
    ax2r.tick_params(colors=NAVY, labelsize=8.0)
    ax2.legend([l1, l2], [l1.get_label(), l2.get_label()], loc="upper left", frameon=True, facecolor="white", edgecolor=LIGHT_GRAY, fontsize=7.4)
    ax2.xaxis.set_major_locator(mdates.YearLocator(1))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

    decorate(fig, "图1：黄金相对传统实际利率模型的“脱锚溢价”与美国联邦债务膨胀", "基于 2016–2021 年 ln(GC_F) ~ DFII10 + ln(DXY)（R²=%.2f）向样本外推算模型价格，价格差异与债务水平的相关性可能受共同趋势影响" % finfo["train_r2"])
    plt.subplots_adjust(left=0.075, right=0.915, top=0.835, bottom=0.10, hspace=0.28)
    save_chart(fig, FIG_DIR / "fig01_gold_vs_tips_fairvalue.png")
    plt.close(fig)


def make_fig02(supf: pd.DataFrame, res: dict) -> None:
    sb = res["structural_break"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 4.65), dpi=300, gridspec_kw={"width_ratios": [1.18, 1.0]})

    dts = pd.to_datetime(supf["date"])
    ax1.plot(dts, supf["f_stat"], color=NAVY, linewidth=1.6, label="逐周扫描 Chow F 统计量 (COMEX)")
    ax1.axhline(sb["supf_andrews_1pct_crit_k5"], color=RED, linestyle="--", linewidth=1.0, label=f"Andrews 1% 临界值 ({sb['supf_andrews_1pct_crit_k5']:.2f})")
    ax1.axhline(sb["supf_andrews_5pct_crit_k5"], color=GOLD, linestyle=":", linewidth=1.0, label=f"Andrews 5% 临界值 ({sb['supf_andrews_5pct_crit_k5']:.2f})")
    pk_dt = pd.Timestamp(sb["supf_peak_date"])
    pk_f = sb["supf_peak_stat"]
    ax1.scatter([pk_dt], [pk_f], color=RED, s=38, zorder=5)
    lb = sb["lbma_break_check"]
    ax1.annotate(
        f"{sb['supf_peak_date']}\nCOMEX  {pk_f:.2f}  /  现货  {lb['supf_peak_stat']:.2f}",
        xy=(pk_dt, pk_f), xytext=(12, -6), textcoords="offset points", ha="left", va="top",
        fontsize=6.9, fontweight="bold", color=RED,
        bbox=dict(boxstyle="round,pad=0.25", facecolor="#FEF2F2", edgecolor="#FCA5A5"),
    )
    ax1.set_title("（a）Quandt-Andrews 内生结构断点检验（15% 截尾）", fontsize=9.4, fontweight="bold", color=DARK, pad=9)
    ax1.set_ylabel("Chow F 统计量", fontsize=8.4, color=DARK)
    ax1.xaxis.set_major_locator(mdates.YearLocator(2))
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax1.set_ylim(0, max(pk_f * 1.18, sb["supf_andrews_1pct_crit_k5"] * 1.4))
    style_ax(ax1, "y")
    ax1.legend(loc="upper left", frameon=True, facecolor="white", edgecolor=LIGHT_GRAY, fontsize=7.1)

    reg_keys = ["r1_2016_2021", "r2_2022_2023", "r3_2024_2026"]
    reg_labels = ["2016–2021\n低利率锚定期", "2022–2023\n激进加息期", "2024–2026\n高利率新常态"]
    x = np.arange(len(reg_keys))
    w = 0.26
    for idx, (col, col_lbl, clr) in enumerate([("d_DFII10", "Δ10Y 实际利率", RED), ("d_ln_DXY", "Δln(DXY)", NAVY), ("d_T10YIE", "Δ10Y 通胀预期", GOLD)]):
        vals = [res["regime_ols_std"][k]["params"][col]["coef"] for k in reg_keys]
        stars = [res["regime_ols_std"][k]["params"][col]["stars"] for k in reg_keys]
        bars = ax2.bar(x + (idx - 1) * w, vals, width=w, color=clr, label=col_lbl, zorder=3)
        for bar, st in zip(bars, stars):
            v = bar.get_height()
            va = "top" if v < 0 else "bottom"
            dy = -0.02 if v < 0 else 0.018
            lbl = f"{v:.2f}\n{st}" if st else f"{v:.2f}"
            ax2.text(bar.get_x() + bar.get_width() / 2, v + dy, lbl, ha="center", va=va, fontsize=5.9, color=DARK, linespacing=0.9, zorder=6)
    ax2.axhline(0, color=DARK, linewidth=0.8, zorder=4)
    ax2.set_xticks(x)
    ax2.set_xticklabels(reg_labels, fontsize=7.9)
    ax2.set_ylim(-0.73, 0.27)
    ax2.set_ylabel("标准化回归系数（β）", fontsize=8.4, color=DARK)
    ax2.set_title("（b）三阶段 HAC 标准化敏感度迁移", fontsize=9.4, fontweight="bold", color=DARK, pad=9)
    style_ax(ax2, "y")
    ax2.legend(loc="lower right", frameon=True, facecolor="white", edgecolor=LIGHT_GRAY, fontsize=7.2)

    decorate(fig, "图2：黄金定价方程断点扫描与分阶段敏感度", f"期货与现货 Sup-F 峰值均在 {sb['supf_peak_date']}。以 3 月 1 日分组的 Chow F 为 {sb['chow_2022_03_f']:.2f}，作为对照。")
    plt.subplots_adjust(left=0.068, right=0.97, top=0.78, bottom=0.17, wspace=0.25)
    save_chart(fig, FIG_DIR / "fig02_structural_break_rolling.png")
    plt.close(fig)


def make_fig03_cb_etf(daily: pd.DataFrame, weekly: pd.DataFrame, q_panel: pd.DataFrame, m_panel: pd.DataFrame, res: dict) -> None:
    """Official demand and investor positioning at their original frequencies."""
    gb = res["gold_blackbox"]
    su = gb["wgc_cb_stepup"]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10.2, 6.0), dpi=300, gridspec_kw={"height_ratios": [1.08, 1.08]})

    # (a) WGC Quarterly Global CB Net Purchases (bars) + PBOC Official Gold Reserves (line, right axis)
    wgc = q_panel["WGC_CB_Net_t"].dropna()
    pboc = m_panel["PBOC_Gold_t"].dropna()
    ax1.axvspan(pd.Timestamp("2022-01-01"), pd.Timestamp("2026-12-24"), color="#FEF2F2", alpha=0.45, zorder=0)
    bar_colors = [NAVY if dt < pd.Timestamp("2022-01-01") else RED for dt in wgc.index]
    ax1.bar(wgc.index, wgc.values, width=62, color=bar_colors, alpha=0.82, edgecolor="white", linewidth=0.4, label="WGC 全球央行季度净购金（左轴，吨/季）", zorder=3)
    # Regime step mean lines
    ax1.hlines(su["pre_mean_t"], pd.Timestamp("2016-01-01"), pd.Timestamp("2021-12-31"), colors=NAVY, linestyles="--", linewidth=1.35, zorder=4)
    ax1.hlines(su["post_mean_t"], pd.Timestamp("2022-01-01"), pd.Timestamp("2026-10-31"), colors=RED, linestyles="--", linewidth=1.35, zorder=4)
    ax1.text(pd.Timestamp("2018-09-01"), su["pre_mean_t"] + 32, f"2016–21 均值 {su['pre_mean_t']:.0f} t/季", fontsize=7.2, fontweight="bold", color=NAVY, ha="center",
             bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="#CBD5E1", alpha=0.9))
    ax1.text(pd.Timestamp("2024-06-01"), su["post_mean_t"] + 240, f"2022–26Q3 均值 {su['post_mean_t']:.0f} t/季（{su['ratio']:.2f}×，p<0.001）", fontsize=7.2, fontweight="bold", color=RED, ha="center",
             bbox=dict(boxstyle="round,pad=0.18", facecolor="#FEF2F2", edgecolor="#FCA5A5", alpha=0.95))
    ax1.set_ylim(-20, 580)
    ax1.set_ylabel("季度净购金（吨）", fontsize=8.4, color=DARK)
    ax1.set_title("（a）官方部门“慢变量”：WGC 全球央行季度净购金跃升与中国央行（PBOC）官方黄金储备", fontsize=9.3, fontweight="bold", color=DARK, pad=6)
    style_ax(ax1, "y")

    ax1r = ax1.twinx()
    ax1r.spines["top"].set_visible(False)
    ax1r.spines["left"].set_visible(False)
    ax1r.spines["right"].set_color("#CBD5E1")
    lp, = ax1r.step(pboc.index, pboc.values, where="post", color=GOLD, linewidth=2.0, label=f"PBOC 官方黄金储备（右轴，吨｜最新 {pboc.iloc[-1]:,.0f}t）", zorder=5)
    ax1r.set_ylabel("PBOC 储备（吨）", fontsize=8.4, color="#926C18")
    ax1r.set_ylim(1680, 2580)
    ax1r.tick_params(colors="#926C18", labelsize=7.9)
    h1, l1_txt = ax1.get_legend_handles_labels()
    ax1.legend(h1 + [lp], l1_txt + [lp.get_label()], loc="upper left", frameon=True, facecolor="white", edgecolor=LIGHT_GRAY, fontsize=7.2)

    # (b) Western Financial Flows: SPDR Gold ETF Holdings (t) + CFTC Managed Money Net Long (10k contracts)
    spdr = daily["SPDR_Gold_t"].dropna()
    cftc = weekly["CFTC_MM_Net"].dropna() / 10000.0  # 万张
    ax2.axvspan(pd.Timestamp("2022-01-01"), pd.Timestamp("2024-12-31"), color="#EFF6FF", alpha=0.65, zorder=0)
    ls, = ax2.plot(spdr.index, spdr.values, color=NAVY, linewidth=1.75, label=f"SPDR 黄金 ETF 持仓（左轴，吨｜最新 {spdr.iloc[-1]:,.0f}t）", zorder=4)
    ax2.set_ylabel("SPDR 持仓（吨）", fontsize=8.4, color=NAVY)
    ax2.set_ylim(600, 1440)
    ax2.set_title("（b）SPDR 黄金 ETF 持仓与 COMEX 管理基金净多头", fontsize=9.3, fontweight="bold", color=DARK, pad=6)
    style_ax(ax2, "y")

    div = gb["divergence_periods"][1]
    ax2.annotate(
        f"2022–2024 年\nSPDR 持仓 {div['spdr_chg_t']:+.0f} 吨\n央行净购 {div['wgc_cb_cum_t']:,.0f} 吨",
        xy=(pd.Timestamp("2023-07-01"), 880), xytext=(pd.Timestamp("2023-07-01"), 1180),
        ha="center", va="center", fontsize=6.9, fontweight="bold", color=NAVY,
        bbox=dict(boxstyle="round,pad=0.25", facecolor="white", edgecolor="#93C5FD", alpha=0.95),
        arrowprops=dict(arrowstyle="->", color=NAVY, lw=0.9),
    )

    ax2r = ax2.twinx()
    ax2r.spines["top"].set_visible(False)
    ax2r.spines["left"].set_visible(False)
    ax2r.spines["right"].set_color("#CBD5E1")
    ax2r.axhline(0, color=SLATE, linewidth=0.6, linestyle=":")
    lc = ax2r.fill_between(cftc.index, cftc.values, 0, color=TEAL, alpha=0.26, label=f"CFTC 管理基金净多头（右轴，万张｜最新 {cftc.iloc[-1]:.1f}万）", zorder=2)
    ax2r.set_ylabel("CFTC 净多头（万张）", fontsize=8.4, color=TEAL)
    ax2r.set_ylim(-6, 31)
    ax2r.tick_params(colors=TEAL, labelsize=7.9)
    ax2.legend([ls, lc], [ls.get_label(), lc.get_label()], loc="upper left", frameon=True, facecolor="white", edgecolor=LIGHT_GRAY, fontsize=7.2)

    for ax in (ax1, ax2):
        ax.set_xlim(pd.Timestamp("2015-11-01"), pd.Timestamp("2027-02-01"))
        ax.xaxis.set_major_locator(mdates.YearLocator(1))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

    decorate(fig, "图3：黄金定价补充视角：官方央行购金跃升 vs 欧美 ETF/持仓背离（原生季/月/周互补）",
             "全球央行净购金按季，中国央行储备按月。ETF 以 SPDR 单只基金日持仓为代理，管理基金持仓按周。",
             "资料来源：Wind 金融终端（全球央行净购金、PBOC、SPDR、CFTC），作者测算")
    plt.subplots_adjust(left=0.072, right=0.915, top=0.84, bottom=0.10, hspace=0.30)
    save_chart(fig, FIG_DIR / "fig03_cb_vs_etf_blackbox.png")
    plt.close(fig)


def make_fig04_liq(weekly: pd.DataFrame, res: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10.0, 5.65), dpi=300, sharex=True, gridspec_kw={"height_ratios": [1.18, 1.0]})

    nl = weekly["Fed_Net_Liq_T"].dropna()
    ndx = weekly["NDX"].dropna()
    l1, = ax1.plot(nl.index, nl.values, color=NAVY, linewidth=1.7, label=f"美联储净流动性 (WALCL−TGA−RRP, 左轴, 万亿美元｜最新 {nl.iloc[-1]:.2f}T)")
    ax1.set_ylabel("万亿美元", fontsize=8.5, color=NAVY)
    ax1.set_title("（a）美联储净流动性周期与长久期科技资产（纳斯达克 100）共振", fontsize=9.3, fontweight="bold", color=DARK, pad=6)
    style_ax(ax1, "y")
    ax1r = ax1.twinx()
    ax1r.spines["top"].set_visible(False)
    ax1r.spines["left"].set_visible(False)
    ax1r.spines["right"].set_color("#CBD5E1")
    l2, = ax1r.plot(ndx.index, ndx.values, color=RED, linewidth=1.4, alpha=0.9, label="纳斯达克 100 指数（右轴）")
    ax1r.set_ylabel("指数点位", fontsize=8.5, color=RED)
    ax1r.tick_params(colors=RED, labelsize=8.0)
    ax1.legend([l1, l2], [l1.get_label(), l2.get_label()], loc="upper left", frameon=True, facecolor="white", edgecolor=LIGHT_GRAY, fontsize=7.5)

    nfci = weekly["NFCI"].dropna()
    baa = weekly["BAA10Y"].dropna()
    ax2.axhline(0, color=DARK, linewidth=0.7, linestyle=":")
    la, = ax2.plot(baa.index, baa.values, color=GOLD, linewidth=1.5, label=f"穆迪 Baa−10Y 信用利差（左轴, %｜最新 {baa.iloc[-1]:.2f}%）")
    ax2.set_ylabel("信用利差（%）", fontsize=8.5, color="#8F6A1B")
    ax2.set_title("（b）美国企业信用利差（BAA10Y）与芝加哥联储金融条件指数（NFCI）", fontsize=9.3, fontweight="bold", color=DARK, pad=6)
    style_ax(ax2, "y")
    ax2r = ax2.twinx()
    ax2r.spines["top"].set_visible(False)
    ax2r.spines["left"].set_visible(False)
    ax2r.spines["right"].set_color("#CBD5E1")
    ax2r.axhline(0, color=SLATE, linewidth=0.6, linestyle="--", alpha=0.5)
    lb = ax2r.fill_between(nfci.index, nfci.values, 0, color=TEAL, alpha=0.28, label=f"NFCI 金融条件指数（右轴｜>0 偏紧｜最新 {nfci.iloc[-1]:+.2f}）")
    ax2r.set_ylabel("NFCI 指数", fontsize=8.5, color=TEAL)
    ax2r.tick_params(colors=TEAL, labelsize=8.0)
    ax2.set_ylim(0.7, 5.1)
    ax2.legend([la, lb], [la.get_label(), lb.get_label()], loc="upper right", frameon=True, facecolor="white", edgecolor=LIGHT_GRAY, fontsize=7.4)
    ax2.xaxis.set_major_locator(mdates.YearLocator(1))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

    decorate(fig, "图4：全球美元流动性总阀门、金融条件与企业信用环境（2016–2026）", "Fed 净流动性 = 总资产 (WALCL) − 财政部存款 (TGA) − 隔夜逆回购 (ON RRP)，作为美元流动性的代理指标")
    plt.subplots_adjust(left=0.075, right=0.915, top=0.835, bottom=0.10, hspace=0.28)
    save_chart(fig, FIG_DIR / "fig04_fed_net_liquidity.png")
    plt.close(fig)


def make_fig05_girf(res: dict) -> None:
    vpre = res["var6_pre2022"]
    vpost = res["var6_post2022"]
    h = np.arange(13)
    impulses = [("d_ln_DXY", "美元指数 +1 SD 广义冲击", NAVY), ("d_DFII10", "10Y 实际利率 +1 SD 广义冲击", RED)]
    responses = [("d_ln_Gold", "COMEX 黄金累计 GIRF（%）"), ("d_ln_CNH", "USD/CNH 累计 GIRF（%）"), ("d_ln_NDX", "纳斯达克100 累计 GIRF（%）")]

    fig, axes = plt.subplots(2, 3, figsize=(10.5, 5.9), dpi=300, sharex=True)
    for r_i, (imp, imp_lbl, clr) in enumerate(impulses):
        for c_i, (resp, resp_lbl) in enumerate(responses):
            ax = axes[r_i, c_i]
            dp = vpre["girf_cum"][imp][resp]
            dq = vpost["girf_cum"][imp][resp]
            ax.axhline(0, color=DARK, linewidth=0.7, linestyle="--", alpha=0.6)
            ax.fill_between(h, dq["lower95"], dq["upper95"], color=clr, alpha=0.16, label="2022–26 95% Bootstrap CI")
            ax.plot(h, dq["mean"], color=clr, linewidth=1.9, marker="o", markersize=2.2, label="2022–26 累计 GIRF")
            ax.plot(h, dp["mean"], color=SLATE, linewidth=1.4, linestyle="--", marker="s", markersize=1.9, label="2016–21 累计 GIRF")
            ax.text(12.2, dq["mean"][12], f" {dq['mean'][12]:+.2f}%", fontsize=6.5, fontweight="bold", color=clr, va="center")
            if abs(dp["mean"][12] - dq["mean"][12]) > max(0.18, 0.12 * np.ptp(ax.get_ylim())):
                ax.text(12.2, dp["mean"][12], f" {dp['mean'][12]:+.2f}%", fontsize=6.0, color=SLATE, va="center")
            ax.set_xlim(0, 15.5)
            ax.set_xticks([0, 3, 6, 9, 12])
            if r_i == 0:
                ax.set_title(resp_lbl, fontsize=9.0, fontweight="bold", color=DARK, pad=7)
            if c_i == 0:
                ax.set_ylabel(imp_lbl, fontsize=8.0, color=clr, fontweight="bold")
            if r_i == 1:
                ax.set_xlabel("滞后周数（Weeks）", fontsize=8.0, color=SLATE)
            style_ax(ax, "y")

    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.52, 0.872), ncol=3, frameon=False, fontsize=8.0)
    decorate(fig, "图5：6 变量周度 VAR(1) 广义脉冲响应（GIRF）", "为观察一周动态设定 1 阶。残差存在自相关，400 次残差重抽样得到的 95% 置信带仅供参考。")
    plt.subplots_adjust(left=0.08, right=0.96, top=0.79, bottom=0.125, wspace=0.26, hspace=0.25)
    save_chart(fig, FIG_DIR / "fig05_var_girf_comparison.png")
    plt.close(fig)


def make_fig06_fevd(res: dict) -> None:
    vpre = res["var6_pre2022"]
    vpost = res["var6_post2022"]
    cols = vpre["vars_order"]
    lbls = {"d_ln_NetLiq": "净流动性", "d_DFII10": "实际利率", "d_ln_DXY": "美元指数", "d_ln_CNH": "离岸人民币", "d_ln_Gold": "黄金自身", "d_ln_NDX": "纳指100"}
    clrs = {"d_ln_NetLiq": GREEN, "d_DFII10": RED, "d_ln_DXY": NAVY, "d_ln_CNH": TEAL, "d_ln_Gold": GOLD, "d_ln_NDX": SLATE}

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.0, 4.35), dpi=300, sharey=True)
    for ax, target, t_title in [(ax1, "d_ln_Gold", "（a）COMEX 黄金第 12 周 FEVD 体制对比"), (ax2, "d_ln_CNH", "（b）USD/CNH 第 12 周 FEVD 体制对比")]:
        x = np.arange(2)
        bottom = np.zeros(2)
        for imp in cols:
            vals = np.array([vpre["fevd_pct"][target]["w12"][imp], vpost["fevd_pct"][target]["w12"][imp]])
            ax.bar(x, vals, bottom=bottom, width=0.50, color=clrs[imp], label=lbls[imp], edgecolor="white", linewidth=0.6, zorder=3)
            for i, v in enumerate(vals):
                if v >= 5.5:
                    ax.text(x[i], bottom[i] + v / 2, f"{v:.1f}%", ha="center", va="center", fontsize=8.0, color="white", fontweight="bold", zorder=6)
            bottom += vals
        ax.set_xticks(x)
        ax.set_xticklabels(["2016–2021\n低利率锚定期", "2022–2026\n高利率新常态"], fontsize=8.6)
        ax.set_ylim(0, 102)
        ax.set_title(t_title, fontsize=9.6, fontweight="bold", color=DARK, pad=9)
        style_ax(ax, "y")
    ax1.set_ylabel("方差贡献占比（%）", fontsize=8.8, color=DARK)
    handles, labels = ax1.get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.51, 0.851), ncol=6, frameon=False, fontsize=7.9)
    decorate(fig, "图6：6 变量 VAR 的 12 周预测误差方差分解（FEVD）", "按净流动性、实际利率、美元、离岸人民币、黄金、纳指顺序正交化。黄金自身创新份额不能直接归因于央行或 ETF。")
    plt.subplots_adjust(left=0.075, right=0.96, top=0.715, bottom=0.16, wspace=0.16)
    save_chart(fig, FIG_DIR / "fig06_var_fevd_regimes.png")
    plt.close(fig)


def make_fig07_cnus_fx(daily: pd.DataFrame, res: dict) -> None:
    """NEW Wind Exclusive Chart: China-US 10Y Yield Spread & True Spot FX Transmission."""
    cutoff = res["headline"]["cn_us_10y_exact_end_date"]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10.2, 5.8), dpi=300, sharex=True, gridspec_kw={"height_ratios": [1.14, 1.0]})

    sp = 100 * daily["CN_US_10Y_Spread_exact"].dropna()
    cnh = daily.loc[:cutoff, "USDCNH_FX"].dropna()
    ax1.axhline(0, color=DARK, linewidth=0.8, linestyle=":")
    ax1.fill_between(sp.index, sp.values, 0, where=(sp.values >= 0), color=TEAL, alpha=0.22, interpolate=True, label="中美利差正区间（左轴，bps）")
    ax1.fill_between(sp.index, sp.values, 0, where=(sp.values < 0), color=RED, alpha=0.20, interpolate=True, label="中美利差倒挂区间（左轴，bps）")
    l1, = ax1.plot(sp.index, sp.values, color=RED, linewidth=1.4, label=f"CN10Y − US10Y 利差（最新 {sp.iloc[-1]:+.0f} bps）")
    ax1.set_ylabel("中美 10Y 利差（bps）", fontsize=8.4, color=RED)
    ax1.set_title(f"（a）中美 10Y 国债利差由正转深幅倒挂与离岸即期 USD/CNH（水平相关 r = {sp.corr(cnh):+.2f}）", fontsize=9.3, fontweight="bold", color=DARK, pad=6)
    style_ax(ax1, "y")

    ax1r = ax1.twinx()
    ax1r.spines["top"].set_visible(False)
    ax1r.spines["left"].set_visible(False)
    ax1r.spines["right"].set_color("#CBD5E1")
    l2, = ax1r.plot(cnh.index, cnh.values, color=NAVY, linewidth=1.55, label=f"离岸即期 USD/CNH（右轴｜最新 {cnh.iloc[-1]:.4f}）")
    ax1r.set_ylabel("USD/CNH 即期汇率", fontsize=8.4, color=NAVY)
    ax1r.tick_params(colors=NAVY, labelsize=7.9)
    h1, lb1 = ax1.get_legend_handles_labels()
    ax1.set_ylim(-385, 290)
    ax1r.set_ylim(6.08, 7.52)
    ax1.legend(h1 + [l2], lb1 + [l2.get_label()], loc="lower left", frameon=True, facecolor="white", edgecolor=LIGHT_GRAY, fontsize=6.6, ncol=2)

    # (b) CN10Y & US10Y yield divergence + Spot CNH-CNY spread (right axis)
    cn10 = daily.loc[sp.index, "CN10Y"]
    us10 = daily.loc[sp.index, "DGS10"]
    fx_sp = daily.loc[:cutoff, "CNH_CNY_Spot_bps"].dropna().rolling(10, min_periods=5).mean()
    lc1, = ax2.plot(cn10.index, cn10.values, color=RED, linewidth=1.5, label=f"中国国债 10Y（左轴, %｜最新 {cn10.iloc[-1]:.2f}%）")
    lu1, = ax2.plot(us10.index, us10.values, color=NAVY, linewidth=1.5, label=f"美债 10Y（左轴, %｜最新 {us10.iloc[-1]:.2f}%）")
    ax2.set_ylabel("10Y 国债收益率（%）", fontsize=8.4, color=DARK)
    ax2.set_title("（b）中美 10Y 名义收益率“剪刀差”与真实即期 CNH − CNY 汇差（10日均线）", fontsize=9.3, fontweight="bold", color=DARK, pad=6)
    style_ax(ax2, "y")

    ax2r = ax2.twinx()
    ax2r.spines["top"].set_visible(False)
    ax2r.spines["left"].set_visible(False)
    ax2r.spines["right"].set_color("#CBD5E1")
    ax2r.axhline(0, color=SLATE, linewidth=0.6, linestyle="--", alpha=0.5)
    lf = ax2r.fill_between(fx_sp.index, fx_sp.values, 0, color=GOLD, alpha=0.30, label="即期 CNH−CNY 汇差 10日均线（右轴，点）")
    ax2r.set_ylabel("即期汇差（点）", fontsize=8.4, color="#8F6A1B")
    ax2r.tick_params(colors="#8F6A1B", labelsize=7.9)
    ax2.legend([lc1, lu1, lf], [lc1.get_label(), lu1.get_label(), lf.get_label()], loc="upper left", frameon=True, facecolor="white", edgecolor=LIGHT_GRAY, fontsize=7.1, ncol=2)
    ax2.xaxis.set_major_locator(mdates.YearLocator(1))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

    decorate(fig, "图7：中美 10Y 国债利差与在岸、离岸人民币汇率", f"中国货币网 10Y 国债收益率（M0325687）与美债 DGS10 仅取同日有效值，截至 {cutoff}，利差 {sp.iloc[-1]:+.2f} bp。汇差 1 点 = 0.0001。",
             "资料来源：Wind 金融终端（中国货币网、USDCNY.IB、USDCNH.FX）、FRED（DGS10），作者测算")
    plt.subplots_adjust(left=0.075, right=0.915, top=0.835, bottom=0.10, hspace=0.28)
    save_chart(fig, FIG_DIR / "fig07_cn_us_spread_fx.png")
    plt.close(fig)


def make_fig08_decomp(res: dict) -> None:
    """UPGRADED Wind Spot-to-Spot RMB Gold 3-Factor Identity Decomposition."""
    ann = res["rmb_gold_decomp_spot"]["annual"]
    vc = res["rmb_gold_decomp_spot"]["var_cov_periods"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.4, 4.7), dpi=300, gridspec_kw={"width_ratios": [1.45, 1.0]})

    yrs = [str(a["year"]) for a in ann]
    x = np.arange(len(yrs))
    g = np.array([a["usd_log_pct"] for a in ann])
    fx = np.array([a["fx_log_pct"] for a in ann])
    pr = np.array([a["prem_log_pct"] for a in ann])
    tot = np.array([a["dom_log_pct"] for a in ann])

    def stack_pos_neg(ax, x, arrays, colors, labels):
        pos_b = np.zeros_like(x, dtype=float)
        neg_b = np.zeros_like(x, dtype=float)
        for arr, c, l in zip(arrays, colors, labels):
            pos = np.where(arr >= 0, arr, 0.0)
            neg = np.where(arr < 0, arr, 0.0)
            ax.bar(x, pos, bottom=pos_b, width=0.62, color=c, label=l, zorder=3)
            ax.bar(x, neg, bottom=neg_b, width=0.62, color=c, zorder=3)
            pos_b += pos
            neg_b += neg

    stack_pos_neg(ax1, x, [g, fx, pr], [GOLD, NAVY, TEAL], ["伦敦金现 (LBMA)", "CFETS 即期汇率 (USDCNY.IB)", "现货溢价 (SGE−LBMA)"])
    ax1.plot(x, tot, color=RED, marker="D", markersize=4.0, linewidth=1.3, label="SGE Au99.99 总收益", zorder=5)
    ax1.axhline(0, color=DARK, linewidth=0.75, zorder=4)
    ax1.set_xticks(x)
    ax1.set_xticklabels(yrs, fontsize=7.5, rotation=30)
    ax1.set_ylim(-36, 68)
    ax1.set_ylabel("对数收益贡献（%）", fontsize=8.5, color=DARK)
    ax1.set_title("（a）分年度 SGE Au99.99 现货三因子精确恒等分解", fontsize=9.3, fontweight="bold", color=DARK, pad=9)
    style_ax(ax1, "y")
    ax1.legend(loc="upper left", frameon=True, facecolor="white", edgecolor=LIGHT_GRAY, fontsize=6.7, ncol=2)

    pl = [v["period"] for v in vc]
    xp = np.arange(len(pl))
    w = 0.24
    ax2.bar(xp - w, [v["var_usd"] for v in vc], width=w, color=GOLD, label="Var(LBMA 伦敦金)", zorder=3)
    ax2.bar(xp, [v["cov2_usd_fx"] for v in vc], width=w, color=NAVY, label="2·Cov(LBMA, 汇率)", zorder=3)
    ax2.bar(xp + w, [v["var_dom"] for v in vc], width=w, color=RED, label="Var(SGE Au99.99)", zorder=3)
    for i, v in enumerate(vc):
        ax2.text(
            xp[i], v["cov2_usd_fx"] + (-14 if v["cov2_usd_fx"] < 0 else 10),
            f"{v['cov2_usd_fx']:+.0f}", ha="center", va="top" if v["cov2_usd_fx"] < 0 else "bottom",
            fontsize=6.6, color=NAVY, fontweight="bold",
        )
    ax2.axhline(0, color=DARK, linewidth=0.75, zorder=4)
    ax2.set_xticks(xp)
    ax2.set_xticklabels(pl, fontsize=8.2)
    ax2.set_ylim(-125, max(v["var_usd"] for v in vc) * 1.08)
    ax2.set_ylabel("年化方差（%²）", fontsize=8.5, color=DARK)
    ax2.set_title("（b）现货波动率方差-协方差结构（汇率减震器）", fontsize=9.3, fontweight="bold", color=DARK, pad=9)
    style_ax(ax2, "y")
    ax2.legend(loc="upper left", frameon=True, facecolor="white", edgecolor=LIGHT_GRAY, fontsize=6.9)

    decorate(fig, "图8：人民币现货黄金年度对数收益分解与周度方差结构", f"按相邻年末最后有效周的共同报价首尾对数比计算，含春节等跨假期变动。首年从首个有效周起算，末年至 {ann[-1]['end_date']}。",
             "资料来源：Wind 金融终端（Au99.99、伦敦金现、USDCNY.IB），作者测算")
    plt.subplots_adjust(left=0.068, right=0.97, top=0.78, bottom=0.17, wspace=0.25)
    save_chart(fig, FIG_DIR / "fig08_rmb_gold_decomp.png")
    plt.close(fig)


def make_fig09_onewall(daily: pd.DataFrame, res: dict) -> None:
    """NEW Wind Exclusive Chart: SGE Mainboard vs International Board ('One-Wall' Friction)."""
    mw = res["sge_main_vs_intl"]
    sp = res["sge_spot_premium"]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10.2, 5.8), dpi=300, sharex=True, gridspec_kw={"height_ratios": [1.18, 1.0]})

    paired = daily[["SGE_LBMA_Prem_Pct", "IAU_LBMA_Prem_CNY_Pct", "IAU_LBMA_Prem_Pct"]].dropna()
    sge_ma = paired["SGE_LBMA_Prem_Pct"].rolling(20, min_periods=10).mean()
    iau_ma = paired["IAU_LBMA_Prem_CNY_Pct"].rolling(20, min_periods=10).mean()
    ax1.axhline(0, color=DARK, linewidth=0.75)
    ax1.plot(sge_ma.index, sge_ma.values, color=RED, linewidth=1.6, label=f"SGE 主板 Au99.99 对 LBMA 溢价（配额墙内｜日均 {mw['paired_sge_lbma_cny_mean']:+.2f}%, std {mw['paired_sge_lbma_cny_std']:.2f}%）")
    ax1.plot(iau_ma.index, iau_ma.values, color=TEAL, linewidth=1.4, linestyle="--", label=f"SGE 国际板 iAu99.99 对 LBMA 溢价（保税区｜日均 {mw['paired_iau_lbma_cny_mean']:+.2f}%, std {mw['paired_iau_lbma_cny_std']:.2f}%）")
    ax1.fill_between(sge_ma.index, sge_ma.values, 0, where=(sge_ma.values >= 0), color=RED, alpha=0.10, interpolate=True)
    ax1.set_ylim(-4.6, 5.2)
    ax1.set_ylabel("对 LBMA 溢价率（%）", fontsize=8.4, color=DARK)
    ax1.set_title(f"（a）“一墙之隔”：主板 Au99.99 vs 国际板 iAu99.99 对伦敦金现溢价对比（ARX 半衰期≈{sp['half_life_full_weeks']:.2f}周）", fontsize=9.3, fontweight="bold", color=DARK, pad=6)
    style_ax(ax1, "y")
    ax1.legend(loc="upper left", frameon=True, facecolor="white", edgecolor=LIGHT_GRAY, fontsize=6.9)
    # (b) AU9999 - IAU9999 CNY/g spread (20d MA) + IAU monthly volume share (%)
    wall_ma = daily["AU_vs_IAU_CNY"].dropna().rolling(20, min_periods=10).mean()
    vol_m = daily["IAU_Vol_Share_Pct"].dropna().resample("ME").mean()
    lw, = ax2.plot(wall_ma.index, wall_ma.values, color=NAVY, linewidth=1.5, label=f"主板 − 国际板价差 AU9999−iAU9999 20日均线（左轴, 元/克｜日均 {mw['au_iau_cny_mean']:+.2f}）")
    ax2.axhline(0, color=DARK, linewidth=0.7, linestyle=":")
    ax2.set_ylim(-8.5, 20.5)
    ax2.set_ylabel("主板−国际板（元/克）", fontsize=8.4, color=NAVY)
    ax2.set_title("（b）主板与国际板价差及 iAu99.99 月内平均成交占比", fontsize=9.3, fontweight="bold", color=DARK, pad=6)
    style_ax(ax2, "y")

    ax2r = ax2.twinx()
    ax2r.spines["top"].set_visible(False)
    ax2r.spines["left"].set_visible(False)
    ax2r.spines["right"].set_color("#CBD5E1")
    lv = ax2r.fill_between(vol_m.index, vol_m.values, 0, color=GOLD, alpha=0.30, label=f"国际板 iAu99.99 成交占比（右轴, %｜16–19均值 {mw['vol_share_2016_2019_avg_pct']:.1f}% → 24–26 {mw['vol_share_2024_2026_avg_pct']:.1f}%）")
    ax2r.set_ylabel("国际板成交占比（%）", fontsize=8.4, color="#8F6A1B")
    ax2r.set_ylim(0, 29)
    ax2r.tick_params(colors="#8F6A1B", labelsize=7.9)
    ax2.legend([lw, lv], [lw.get_label(), lv.get_label()], loc="upper left", frameon=True, facecolor="white", edgecolor=LIGHT_GRAY, fontsize=6.7)
    ax2.xaxis.set_major_locator(mdates.YearLocator(1))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

    decorate(fig, "图9：上金所主板与国际板相对伦敦金现的溢价", f"以 USDCNY.IB 折算，上图为 {len(paired):,} 个配对日的 20 期移动平均。下图成交占比按两只合约每日成交量计算。", "资料来源：Wind 金融终端（上金所、伦敦金现、CFETS），作者测算")
    plt.subplots_adjust(left=0.075, right=0.915, top=0.835, bottom=0.10, hspace=0.28)
    save_chart(fig, FIG_DIR / "fig09_sge_main_intl_premium.png")
    plt.close(fig)


def make_fig10_hedge(weekly: pd.DataFrame, res: dict) -> None:
    """UPGRADED Wind Spot Physical AU9999.SGE Cross-Border Hedge Backtest."""
    hs_spot = res["hedge_backtest_spot"]["multi_horizon"]
    hs_fut = res["hedge_backtest_spot_via_futures"]["multi_horizon"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 4.55), dpi=300, gridspec_kw={"width_ratios": [1.22, 1.0]})

    hs = [m["horizon_weeks"] for m in hs_spot]
    xlbls = [f"{k}周" for k in hs]
    x = np.arange(len(hs))
    s_he = [m["single_he_pct"] for m in hs_spot]
    d_he_spot = [m["dual_he_pct"] for m in hs_spot]
    d_he_fut = [m["dual_he_pct"] for m in hs_fut]

    ax1.plot(x, d_he_spot, color=NAVY, linewidth=2.0, marker="o", markersize=5.2, label="双腿现货基准（LBMA + 离岸即期 CNH）", zorder=4)
    ax1.plot(x, d_he_fut, color=TEAL, linewidth=1.6, linestyle="-.", marker="^", markersize=4.5, label="双腿期货代理（COMEX + CME CNH）", zorder=3)
    ax1.plot(x, s_he, color=GOLD, linewidth=1.8, linestyle="--", marker="s", markersize=4.4, label="单腿对冲（仅 LBMA 美元金）", zorder=3)
    ax1.fill_between(x, s_he, d_he_spot, color=NAVY, alpha=0.08, zorder=1)
    for i, (sv, dv) in enumerate(zip(s_he, d_he_spot)):
        dx = -0.04 if i == 0 else 0.0
        dy_up = 3.0 if i == 0 else 2.0
        ax1.text(x[i] + dx, dv + dy_up, f"{dv:.1f}%", ha="center", va="bottom", fontsize=6.9, fontweight="bold", color=NAVY)
        ax1.text(x[i] + dx, sv - 2.6, f"{sv:.1f}%", ha="center", va="top", fontsize=6.5, color="#8F6A1B")
    ax1.set_xticks(x)
    ax1.set_xticklabels(xlbls, fontsize=8.5)
    ax1.set_ylim(40, 106)
    ax1.set_ylabel("方差降幅 / 套保有效性 HE（%）", fontsize=8.4, color=DARK)
    ax1.set_title("（a）对冲实物 Au99.99 多期限套保效率（HE%）", fontsize=9.3, fontweight="bold", color=DARK, pad=9)
    style_ax(ax1, "y")
    ax1.legend(loc="lower right", frameon=True, facecolor="white", edgecolor=LIGHT_GRAY, fontsize=6.8)

    # Right: 4-week (monthly) dual-hedge residual basis distribution (AU9999 ← LBMA + USDCNH_FX)
    m4 = next(m for m in hs_spot if m["horizon_weeks"] == 4)
    s4 = pd.DataFrame({
        "au": np.log(weekly["AU9999_SGE"]).diff(4) * 100.0,
        "lb": np.log(weekly["LBMA_Spot"]).diff(4) * 100.0,
        "fx": np.log(weekly["USDCNH_FX"]).diff(4) * 100.0,
    }).dropna()
    resid = s4["au"] - m4["h1_dual"] * s4["lb"] - m4["h2_dual"] * s4["fx"]
    resid -= resid.mean()  # Match the OLS residual quantile, including the intercept.
    ax2.hist(resid.clip(-6, 6), bins=34, color=TEAL, alpha=0.74, edgecolor="white", linewidth=0.4, zorder=3)
    var99 = m4["dual_var99_pct"]
    ax2.axvline(var99, color=RED, linestyle="--", linewidth=1.3, zorder=5, label=f"残差 1% 分位数 = {var99:.2f}%")
    ax2.axvline(0, color=DARK, linewidth=0.7, zorder=4)
    ax2.margins(y=0.22)
    ax2.set_xlabel("4 周双腿回归残差（%，±6% 截断展示）", fontsize=7.9, color=DARK)
    ax2.set_ylabel("样本频数", fontsize=8.4, color=DARK)
    ax2.set_title(f"（b）月度（4周）残余基差分布（HE={m4['dual_he_pct']:.1f}%）", fontsize=9.3, fontweight="bold", color=DARK, pad=9)
    style_ax(ax2, "y")
    ax2.legend(loc="upper left", frameon=True, facecolor="white", edgecolor=LIGHT_GRAY, fontsize=7.2)

    decorate(fig, "图10：实物黄金跨境套保｜样本内 OLS 理论套保效率（未含交易成本）",
             f"双腿现货基准扩张窗口样本外 HE 为 4 周 {m4['oos_he_pct']:.1f}%、12 周 {hs_spot[-1]['oos_he_pct']:.1f}%。每周评估，持有期重叠，未扣融资成本。")
    plt.subplots_adjust(left=0.068, right=0.97, top=0.78, bottom=0.18, wspace=0.25)
    save_chart(fig, FIG_DIR / "fig10_cross_border_hedge.png")
    plt.close(fig)


def make_fig11_episodes(res: dict) -> None:
    eps = res["episodes"]
    asset_keys = ["DXY", "LBMA_Spot", "AU9999_SGE", "USDCNH_FX", "DEXJPUS", "NDX", "WTI"]
    asset_labels = ["美元指数\nDXY", "LBMA\n伦敦金现", "SGE\nAu99.99", "离岸即期\nUSD/CNH", "美元/日元\nUSD/JPY", "纳斯达克\n100", "WTI\n原油"]
    ep_colors = [SLATE, RED, GOLD, NAVY]

    fig, ax = plt.subplots(figsize=(10.2, 4.75), dpi=300)
    x = np.arange(len(asset_keys))
    w = 0.19
    offsets = np.linspace(-1.5 * w, 1.5 * w, 4)

    for i, ep in enumerate(eps):
        vals = [ep["metrics"][k]["chg_pct"] if ep["metrics"][k] else 0.0 for k in asset_keys]
        bars = ax.bar(x + offsets[i], vals, width=w, color=ep_colors[i], label=f"{ep['label']}（{ep['start'][:7]}~{ep['end'][:7]}）", edgecolor="white", linewidth=0.4, zorder=3)
        for bar, v in zip(bars, vals):
            if abs(v) >= 1.2:
                va = "bottom" if v >= 0 else "top"
                dy = 0.6 if v >= 0 else -0.6
                ax.text(bar.get_x() + bar.get_width() / 2, v + dy, f"{v:+.0f}%", ha="center", va=va, fontsize=5.6, color=DARK)
    ax.axhline(0, color=DARK, linewidth=0.85, zorder=4)
    ax.set_xticks(x)
    ax.set_xticklabels(asset_labels, fontsize=8.5)
    ax.set_ylim(-36, 33)
    ax.set_ylabel("区间涨跌幅（%）", fontsize=8.8, color=DARK)
    style_ax(ax, "y")
    ax.legend(loc="upper center", bbox_to_anchor=(0.50, 1.15), ncol=2, frameon=False, fontsize=7.9)
    decorate(fig, "图11：四轮典型“强美元”窗口下跨资产表现复盘对比（Wind 现货基准）", "区间首尾日收盘价涨跌幅（%）；USD/CNH 与 USD/JPY 上行代表对应货币兑美元贬值")
    plt.subplots_adjust(left=0.07, right=0.97, top=0.735, bottom=0.145)
    save_chart(fig, FIG_DIR / "fig11_strong_usd_episodes.png")
    plt.close(fig)


def make_fig12_playbook(res: dict) -> None:
    qs = res["macro_playbook"]["quadrants"]
    qkeys = ["Q1_weak_ease", "Q2_weak_tight", "Q3_strong_ease", "Q4_strong_tight"]
    qlbls = ["Q1 弱美元\n+利率下行", "Q2 弱美元\n+利率上行", "Q3 强美元\n+利率下行", "Q4 强美元\n+利率上行"]
    acols = ["d_ln_LBMA", "d_ln_AU9999", "d_ln_NDX", "d_ln_WTI", "d_ln_USDCNH_FX"]
    albls = ["伦敦金现", "Au99.99", "纳指100", "WTI 原油", "USD/CNH"]

    mat_ret = np.array([[qs[q]["assets"][a]["ann_ret_pct"] for a in acols] for q in qkeys])
    mat_sr = np.array([[qs[q]["assets"][a]["info_ratio_0rf"] for a in acols] for q in qkeys])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 4.4), dpi=300, gridspec_kw={"width_ratios": [1.35, 1.0]})

    im = ax1.imshow(mat_ret, cmap="RdYlGn", vmin=-30, vmax=35, aspect="auto")
    ax1.set_xticks(np.arange(len(albls)))
    ax1.set_xticklabels(albls, fontsize=7.9)
    ax1.set_yticks(np.arange(len(qlbls)))
    ax1.set_yticklabels([f"{qlbls[i]}\n(占比{qs[qkeys[i]]['share_pct']:.0f}%)" for i in range(4)], fontsize=7.6)
    for i in range(4):
        for j in range(len(albls)):
            v = mat_ret[i, j]
            sr = mat_sr[i, j]
            txt_c = "white" if abs(v) > 21 else DARK
            ax1.text(j, i, f"{v:+.1f}%\n(IR {sr:+.2f})", ha="center", va="center", fontsize=6.7, fontweight="bold", color=txt_c)
    ax1.set_title("（a）四象限年化收益率与信息比率（零无风险基准）", fontsize=9.2, fontweight="bold", color=DARK, pad=9)
    cbar = fig.colorbar(im, ax=ax1, fraction=0.036, pad=0.03)
    cbar.ax.tick_params(labelsize=7.2)

    fwd = res["macro_playbook"]["q4_to_q1_fwd_common"]
    hw = ["w4", "w8", "w12"]
    hw_lbl = [f"{h[1:]} 周\n(n={fwd[h]['common_n']})" for h in hw]
    xf = np.arange(3)
    wf = 0.23
    for idx, (col, lbl, clr) in enumerate([("LBMA_Spot", "LBMA伦敦金", GOLD), ("AU9999_SGE", "SGE Au99.99", RED), ("NDX", "纳指100", NAVY)]):
        vs = [fwd[k]["returns_pct"][col] for k in hw]
        bars = ax2.bar(xf + (idx - 1) * wf, vs, width=wf * 0.92, color=clr, label=lbl, zorder=3)
        for bar, v in zip(bars, vs):
            ax2.text(bar.get_x() + bar.get_width() / 2, v + (0.18 if v >= 0 else -0.18), f"{v:+.1f}%",
                     ha="center", va="bottom" if v >= 0 else "top", fontsize=5.9, color=DARK)
    ax2.set_ylim(0, max(bar.get_height() for bar in ax2.patches) * 1.35)
    ax2.axhline(0, color=DARK, linewidth=0.75, zorder=4)
    ax2.set_xticks(xf)
    ax2.set_xticklabels(hw_lbl, fontsize=8.3)
    ax2.set_ylabel("平均累计收益率（%）", fontsize=8.4, color=DARK)
    ns = "/".join(str(fwd[h]["common_n"]) for h in hw)
    ax2.set_title(f"（b）Q4→Q1 严格共同样本收益（n={ns}）", fontsize=9.2, fontweight="bold", color=DARK, pad=9)
    style_ax(ax2, "y")
    ax2.legend(loc="upper center", frameon=False, ncol=3, fontsize=6.5, handlelength=1.1, columnspacing=1.0)

    decorate(fig, "图12：美元与实际利率四象限历史表现（2016–2026）", "以上周收盘值相对 13 周均线划分象限。右图从切换周收盘起算，各期限仅保留六项资产首尾均有报价的事件。")
    plt.subplots_adjust(left=0.108, right=0.97, top=0.78, bottom=0.17, wspace=0.35)
    save_chart(fig, FIG_DIR / "fig12_macro_quadrant_playbook.png")
    plt.close(fig)


def main() -> None:
    setup_font()
    daily = pd.read_csv(PROC_DIR / "daily_panel.csv", index_col="date", parse_dates=True)
    weekly = pd.read_csv(PROC_DIR / "weekly_panel.csv", index_col="date", parse_dates=True)
    q_panel = pd.read_csv(PROC_DIR / "quarterly_gold_panel.csv", index_col="date", parse_dates=True)
    m_panel = pd.read_csv(PROC_DIR / "monthly_pboc_panel.csv", index_col="date", parse_dates=True)
    fv = pd.read_csv(PROC_DIR / "fair_value_gap.csv", index_col="date", parse_dates=True)
    supf = pd.read_csv(PROC_DIR / "supf_curve.csv")
    res = json.loads((OUT_DIR / "results_summary.json").read_text(encoding="utf-8"))

    make_fig01(fv, res)
    make_fig02(supf, res)
    make_fig03_cb_etf(daily, weekly, q_panel, m_panel, res)
    make_fig04_liq(weekly, res)
    make_fig05_girf(res)
    make_fig06_fevd(res)
    make_fig07_cnus_fx(daily, res)
    make_fig08_decomp(res)
    make_fig09_onewall(daily, res)
    make_fig10_hedge(weekly, res)
    make_fig11_episodes(res)
    make_fig12_playbook(res)
    print("All 12 v3 Wind charts generated successfully.")


if __name__ == "__main__":
    main()
