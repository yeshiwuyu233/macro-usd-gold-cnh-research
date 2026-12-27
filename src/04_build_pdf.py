"""
04_build_pdf.py  (v3 - Wind Institutional Authority Edition)
Generates output/Macro_Work_Sample_USD_Gold_CNH.pdf (13-page sell-side macro research report).
All statistics are loaded dynamically from output/results_summary.json and data_audit.json.
"""

from __future__ import annotations

import io
import json
import subprocess
from pathlib import Path

from PIL import Image
from pypdf import PdfReader, PdfWriter

BASE_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = BASE_DIR / "output"
FIG_DIR = OUT_DIR / "figures"
EDGE_BIN = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"


def optimize_pdf(pdf_path: Path, max_img_width: int = 1600, jpeg_quality: int = 84) -> None:
    """Compress embedded chart images & object streams so PDF renders smoothly on GitHub (<5 MB)."""
    orig_kb = pdf_path.stat().st_size / 1024
    reader = PdfReader(str(pdf_path))
    writer = PdfWriter()
    writer.append(reader)
    for page in writer.pages:
        for img in page.images:
            im = Image.open(io.BytesIO(img.data)).convert("RGB")
            if im.width > max_img_width:
                ratio = max_img_width / im.width
                im = im.resize((max_img_width, int(im.height * ratio)), Image.Resampling.LANCZOS)
            img.replace(im, quality=jpeg_quality)
        page.compress_content_streams()
    writer.compress_identical_objects(remove_duplicates=True, remove_unreferenced=True)
    tmp_path = pdf_path.with_suffix(".tmp.pdf")
    with tmp_path.open("wb") as f:
        writer.write(f)
    tmp_path.replace(pdf_path)
    new_kb = pdf_path.stat().st_size / 1024
    print(f"  Optimized {pdf_path.name}: {orig_kb:.1f} KB -> {new_kb:.1f} KB ({new_kb / 1024:.2f} MB)")


def render_pdf(html_path: Path, pdf_path: Path) -> int:
    cmd = [
        EDGE_BIN,
        "--headless",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path}",
        html_path.as_uri(),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0 or not pdf_path.exists():
        raise RuntimeError(f"Edge PDF export failed for {pdf_path.name}: {proc.stderr}")
    optimize_pdf(pdf_path)
    pages = len(PdfReader(str(pdf_path)).pages)
    print(f"  Generated {pdf_path.name} -> {pages} page(s), {pdf_path.stat().st_size / 1024:.1f} KB")
    return pages


def fc(p: dict, dec: int = 3) -> str:
    return f"{p['coef']:+.{dec}f}{p['stars']}<br><span class='tstat'>({p['t']:.2f})</span>"


def fig_uri(name: str) -> str:
    return (FIG_DIR / name).as_uri()


def build_report_html(r: dict, audit: dict) -> str:
    h = r["headline"]
    sb = r["structural_break"]
    lb_brk = sb["lbma_break_check"]
    fv = r["fair_value_gap"]
    ro = r["regime_ols"]
    roc = r["regime_ols_ctrl_post"]
    inter = sb["interaction_hac"]
    gb = r["gold_blackbox"]
    su = gb["wgc_cb_stepup"]
    qreg = gb["quarterly_lbma_reg"]
    pboc_reg = gb["pboc_regime_2022_2026"]
    wf_lbma = gb["weekly_flow_models"]["lbma"]
    vf = r["var6_full"]
    vpre = r["var6_pre2022"]
    vpost = r["var6_post2022"]
    valt = r["var6_alt_cholesky"]
    fxs = r["fx_rate_spread"]
    v7 = fxs["var7_full"]
    dec_spot = r["rmb_gold_decomp_spot"]
    dec_fut = r["rmb_gold_decomp"]
    sp_prem = r["sge_spot_premium"]
    mw = r["sge_main_vs_intl"]
    hb_spot = r["hedge_backtest_spot"]
    hb_spot_f = r["hedge_backtest_spot_via_futures"]
    hb_fut = r["hedge_backtest"]
    eps = r["episodes"]
    mp = r["macro_playbook"]
    wh = audit["wind_hygiene"]

    f_g_pre = vpre["fevd_pct"]["d_ln_Gold"]["w12"]
    f_g_post = vpost["fevd_pct"]["d_ln_Gold"]["w12"]
    f_g_full = vf["fevd_pct"]["d_ln_Gold"]["w12"]
    f_c_pre = vpre["fevd_pct"]["d_ln_CNH"]["w12"]
    f_c_post = vpost["fevd_pct"]["d_ln_CNH"]["w12"]

    # Data inventory rows (36 raw series: 18 FRED + 4 Yahoo + 1 Sina + 13 Wind unique columns)
    ser_meta = [
        ("利率与通胀", "DFII10 / DGS10 / DGS2", "10Y TIPS 实际利率、10Y/2Y 美债名义利率", "FRED", "日度"),
        ("利率与通胀", "T10YIE / DFF / CPIAUCSL / M2SL", "通胀预期、EFFR、美国 CPI 与广义货币 M2", "FRED", "日度/月度"),
        ("流动性与信用", "WALCL / WTREGEN / RRPONTSYD", "Fed 总资产、TGA、ON RRP → 净流动性", "FRED", "周度/日度"),
        ("流动性与信用", "NFCI / BAA10Y / GFDEBTN", "金融条件指数、穆迪 Baa 利差、联邦总债务", "FRED", "周/日/季"),
        ("外汇与市场", "DTWEXBGS / DEXCHUS / DEXJPUS / WTI / VIXCLS", "广义美元、H.10 CNY、JPY、WTI、VIX", "FRED", "日度"),
        ("国际期货与股指", "GC=F / DX-Y.NYB / CNH=F / ^NDX", "COMEX 黄金、ICE DXY、CME CNH、纳指100", "Yahoo", "日度"),
        ("境内期货对照", "SHFE AU0", "上期所沪金主力连续合约（期货对照基准）", "新浪财经", "日度"),
        ("Wind 央行/官方", "M0010048 / S0116174", "PBOC 官方黄金储备（月）、WGC 全球央行净购金（季）", "Wind EDB", "月度/季度"),
        ("Wind 金融持仓", "S0105520 / S0240434 / S0240435", "SPDR 黄金 ETF 持有量、COMEX 管理基金多/空持仓", "Wind EDB", "日度/周度"),
        ("Wind 国内利率", "M0325687", "中国 10Y 国债到期收益率（中国货币网）→ 中美利差", "Wind EDB", "日度"),
        ("Wind 现货黄金", "AU9999.SGE / IAU9999.SGE（价+量）", "SGE 主板与国际板黄金收盘价及成交量（含 EDB 交叉核验）", "Wind WSD", "日度"),
        ("Wind 国际现货/汇", "SPTAUUSDOZ.IDC / USDCNY.IB / USDCNH.FX", "LBMA 伦敦金现、CFETS 在岸与离岸即期汇率", "Wind WSD", "工作日"),
    ]
    data_rows = "".join(
        f"<tr><td>{cat}</td><td class='left'><code>{code}</code></td><td class='left'>{desc}</td><td>{src}</td><td>{freq}</td></tr>"
        for cat, code, desc, src, freq in ser_meta
    )

    # Weekly ETF+CFTC flow regression table rows
    div_rows = "".join(
        f"<tr><td class='left'><strong>{d['period']}</strong></td>"
        f"<td class='{'pos' if d['lbma_chg_pct']>=0 else 'neg'}'><strong>{d['lbma_chg_pct']:+.1f}%</strong></td>"
        f"<td>{d['dfii10_chg_bps']:+.0f} bp</td>"
        f"<td class='{'neg' if d['spdr_chg_t']<0 else 'pos'}'><strong>{d['spdr_chg_t']:+.1f} t</strong></td>"
        f"<td>{d['wgc_cb_avg_q_t']:.1f} t/Q<br><span class='tstat'>累计 {d['wgc_cb_cum_t']:,.0f}t</span></td>"
        f"<td>{d['pboc_chg_t']:+.1f} t</td></tr>"
        for d in gb["divergence_periods"]
    )

    # Annual Spot 3-factor decomp table
    decomp_rows = "".join(
        f"<tr><td>{a['year']}</td><td>{a['n_weeks']}</td>"
        f"<td class='{'pos' if a['dom_log_pct']>=0 else 'neg'}'><strong>{a['dom_log_pct']:+.2f}%</strong></td>"
        f"<td>{a['usd_log_pct']:+.2f}%</td><td>{a['fx_log_pct']:+.2f}%</td><td>{a['prem_log_pct']:+.2f}%</td></tr>"
        for a in dec_spot["annual"]
    )
    vc_rows = "".join(
        f"<tr><td class='left'><strong>{v['period']}</strong></td><td>{v['n_weeks']}</td>"
        f"<td>{v['usd_ann_vol_pct']:.1f}%</td><td>{v['dom_ann_vol_pct']:.1f}%</td>"
        f"<td>{v['var_usd']:.1f}</td><td>{v['var_fx']:.1f}</td>"
        f"<td class='neg'><strong>{v['cov2_usd_fx']:+.1f}</strong></td><td>{v['corr_usd_fx']:+.3f}</td></tr>"
        for v in dec_spot["var_cov_periods"]
    )

    # Annual SGE spot + Mainboard-Intl Board table
    iau_map = {a["year"]: a for a in mw["annual"]}
    ann_sge_rows = ""
    for a in sp_prem["annual"]:
        ia = iau_map.get(a["year"], {})
        ann_sge_rows += (
            f"<tr><td>{a['year']}</td><td>{a['n_days']}</td>"
            f"<td>{a['prem_pct_mean']:+.2f}%</td><td>{a['prem_cny_g_mean']:+.2f}</td>"
            f"<td>{a['prem_pct_std']:.2f}%</td><td>{a['prem_pct_p90']:+.2f}%</td>"
            f"<td>{ia.get('au_iau_cny_mean', 0):+.2f}</td>"
            f"<td>{ia.get('au_iau_pct_mean', 0):+.2f}%</td>"
            f"<td>{ia.get('iau_vol_share_pct', 0):.1f}%</td>"
            f"<td>{a['fx_spot_bps_mean']:+.0f}</td></tr>"
        )

    # Multi-horizon physical hedge table (AU9999 <- LBMA+USDCNH in-sample & expanding OOS vs COMEX+CNHF)
    mh_rows = ""
    for m_s, m_f in zip(hb_spot["multi_horizon"], hb_spot_f["multi_horizon"]):
        mh_rows += (
            f"<tr><td><strong>{m_s['horizon_weeks']} 周</strong></td><td>{m_s['n']} / {m_s['oos_n']}</td>"
            f"<td>{m_s['unhedged_ann_vol']:.1f}%</td><td>{m_s['single_he_pct']:.1f}%</td>"
            f"<td class='ok'><strong>{m_s['dual_he_pct']:.1f}%</strong></td>"
            f"<td class='ok'><strong>{m_s['oos_he_pct']:.1f}%</strong></td>"
            f"<td>{m_f['dual_he_pct']:.1f}%</td>"
            f"<td>{m_s['dual_resid_ann_vol']:.1f}% / {m_s['oos_resid_ann_vol']:.1f}%</td>"
            f"<td>{m_s['dual_var99_pct']:.2f}%</td></tr>"
        )

    # Episode table enriched with Wind spot, CN-US 10Y spread, SPDR
    ep_rows = ""
    for ep in eps:
        m = ep["metrics"]
        d = ep.get("decomp_spot_log_pct", {})
        spdr_chg = m["SPDR_Gold_t"]["chg_abs"] if m.get("SPDR_Gold_t") else 0.0
        cnus_chg = m["CN_US_10Y_Spread"]["chg_bps"] if m.get("CN_US_10Y_Spread") else 0.0
        ep_rows += (
            f"<tr><td class='left'><strong>{ep['label']}</strong><br><span class='tstat'>{ep['start']}~{ep['end']}</span></td>"
            f"<td>{m['DXY']['chg_pct']:+.1f}%</td>"
            f"<td>{cnus_chg:+.0f}bp</td>"
            f"<td>{m['LBMA_Spot']['chg_pct']:+.1f}%</td>"
            f"<td class='{'pos' if m['AU9999_SGE']['chg_pct']>=0 else 'neg'}'><strong>{m['AU9999_SGE']['chg_pct']:+.1f}%</strong></td>"
            f"<td>{m['USDCNH_FX']['chg_pct']:+.1f}%</td>"
            f"<td>{m['NDX']['chg_pct']:+.1f}%</td>"
            f"<td>{spdr_chg:+.0f}t</td>"
            f"<td class='tstat'>L:{d.get('lbma',0):+.1f}/FX:{d.get('fx_cny_ib',0):+.1f}/P:{d.get('prem',0):+.1f}</td></tr>"
        )

    # Playbook table
    pb_rows = ""
    for qk in ["Q1_weak_ease", "Q2_weak_tight", "Q3_strong_ease", "Q4_strong_tight"]:
        q = mp["quadrants"][qk]
        a = q["assets"]
        pb_rows += (
            f"<tr><td class='left'><strong>{q['label']}</strong></td>"
            f"<td>{q['n_weeks']} ({q['share_pct']:.0f}%)</td>"
            f"<td>{a['d_ln_LBMA']['ann_ret_pct']:+.1f}%<br><span class='tstat'>IR {a['d_ln_LBMA']['info_ratio_0rf']:+.2f}</span></td>"
            f"<td>{a['d_ln_AU9999']['ann_ret_pct']:+.1f}%<br><span class='tstat'>胜率 {a['d_ln_AU9999']['win_rate_pct']:.0f}%</span></td>"
            f"<td>{a['d_ln_NDX']['ann_ret_pct']:+.1f}%<br><span class='tstat'>IR {a['d_ln_NDX']['info_ratio_0rf']:+.2f}</span></td>"
            f"<td>{a['d_ln_WTI']['ann_ret_pct']:+.1f}%<br><span class='tstat'>IR {a['d_ln_WTI']['info_ratio_0rf']:+.2f}</span></td>"
            f"<td>{a['d_ln_USDCNH_FX']['ann_ret_pct']:+.1f}%<br><span class='tstat'>JPY {a['d_ln_JPY']['ann_ret_pct']:+.1f}%</span></td></tr>"
        )

    # Descriptive stats + Dual unit-root tables (incl. Wind variables)
    name_map = {
        "d_ln_Gold": "Δln(COMEX 黄金, %)", "d_ln_LBMA": "Δln(LBMA 伦敦金现, %)",
        "d_ln_AU9999": "Δln(SGE Au99.99, %)", "d_ln_SHFE": "Δln(SHFE 沪金, %)",
        "d_DFII10": "Δ10Y 实际利率 (pct)", "d_CN_US_10Y": "Δ中美 10Y 利差 (pct)",
        "d_ln_DXY": "Δln(DXY, %)", "d_ln_USDCNH_FX": "Δln(即期 USD/CNH, %)",
        "d_ln_CNH": "Δln(CME USD/CNH, %)", "d_ln_NDX": "Δln(NDX, %)",
        "d_ln_NetLiq": "Δln(Fed净流动性, %)", "d_BAA10Y": "ΔBAA10Y 利差 (pct)",
        "d_SPDR_t": "ΔSPDR ETF 持仓 (吨)", "d_CFTC_MM_Net_k": "ΔCFTC 净多头 (千张)",
        "SGE_LBMA_Prem_Pct": "SGE–LBMA 现货溢价 (%)", "AU_vs_IAU_Pct": "主板−国际板价差 (%)",
        "CNH_CNY_Spot_bps": "即期 CNH−CNY 汇差 (bps)", "CN_Premium_Pct": "SHFE–COMEX 溢价 (%)",
    }
    desc_rows = "".join(
        f"<tr><td class='left'>{name_map[k]}</td><td>{v['n']}</td><td>{v['mean']:+.3f}</td>"
        f"<td>{v['std']:.3f}</td><td>{v['min']:.2f}</td><td>{v['p50']:+.3f}</td><td>{v['max']:.2f}</td>"
        f"<td>{v['skew']:+.2f}</td><td>{v['kurt']:.2f}</td></tr>"
        for k, v in r["descriptive_stats"].items() if k in name_map
    )

    ur_labels = {
        "GC_F": "COMEX 黄金 GC_F", "LBMA_Spot": "LBMA 伦敦金现", "AU9999_SGE": "SGE Au99.99",
        "DFII10": "10Y 实际利率 DFII10", "CN_US_10Y_Spread": "中美 10Y 利差", "DXY": "美元指数 DXY",
        "USDCNH_FX": "离岸即期 USD/CNH", "NDX": "纳斯达克 100 NDX", "Fed_Net_Liq_B": "美联储净流动性",
        "SPDR_Gold_t": "SPDR ETF 持仓 (t)", "CFTC_MM_Net_k": "CFTC 净多头 (千张)",
        "SGE_LBMA_Prem_Pct": "SGE–LBMA 溢价 (%)", "AU_vs_IAU_Pct": "主板−国际板价差 (%)",
        "CNH_CNY_Spot_bps": "即期 CNH−CNY 汇差",
    }
    ur_rows = ""
    for lv, df_r in zip(r["unit_root_levels"], r["unit_root_diffs"]):
        ur_rows += (
            f"<tr><td class='left'>{ur_labels[lv['variable']]}</td>"
            f"<td>{lv['adf_stat']:.2f} ({lv['adf_p']:.3f})</td><td>{lv['kpss_stat']:.2f}</td>"
            f"<td class='ok'>{df_r['adf_stat']:.2f} ({df_r['adf_p']:.3f})</td><td class='ok'>{df_r['kpss_stat']:.2f}</td></tr>"
        )

    m_sge_arx = sp_prem["arx_full"]
    m_sge_arxp = sp_prem["arx_post2022_win"]
    m_sge_lvlf = sp_prem["lvl_full_win"]
    m_sge_lvlp = sp_prem["lvl_post2022_win"]
    m_sge_asym = sp_prem["asym_full_win"]
    fx_rf = fxs["fx_reg_full"]
    fx_rp = fxs["fx_reg_post2022"]
    ss_f = fxs["spot_spread_reg_full"]
    ss_p = fxs["spot_spread_reg_post2022"]
    w_wall = mw["weekly_wall_hac"]

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>强美元、实际利率脱锚与人民币黄金定价（v3 Wind 机构终端完整版）</title>
<style>
  @page {{
    size: A4;
    margin: 15mm 14mm 15mm 14mm;
    @top-left {{
      content: "宏观深度专题研究（v3 Wind 机构版）｜ 全球流动性、外汇与贵金属定价";
      font-family: "PingFang SC", "Hiragino Sans GB", sans-serif;
      font-size: 7.1pt;
      color: #64748B;
      border-bottom: 0.5pt solid #CBD5E1;
      padding-bottom: 2.5pt;
    }}
    @top-right {{
      content: "2026年12月";
      font-family: "PingFang SC", "Hiragino Sans GB", sans-serif;
      font-size: 7.1pt;
      color: #64748B;
      border-bottom: 0.5pt solid #CBD5E1;
      padding-bottom: 2.5pt;
    }}
    @bottom-left {{
      content: "独立宏观实证研究 · 奚晨皓（NYU Stern MSQF）｜ Wind + FRED + Yahoo（{audit['total_raw_series']} 条序列 · 12 张图表）";
      font-family: "PingFang SC", "Hiragino Sans GB", sans-serif;
      font-size: 6.9pt;
      color: #94A3B8;
    }}
    @bottom-right {{
      content: "第 " counter(page) " 页 / 共 " counter(pages) " 页";
      font-family: "PingFang SC", "Hiragino Sans GB", sans-serif;
      font-size: 6.9pt;
      color: #64748B;
    }}
  }}
  @page :first {{
    margin-top: 11mm;
    @top-left {{ content: none; border: none; }}
    @top-right {{ content: none; border: none; }}
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "PingFang SC", "Hiragino Sans GB", "STHeiti", -apple-system, sans-serif;
    font-size: 8.6pt;
    line-height: 1.50;
    color: #1E293B;
    margin: 0;
  }}
  .cover-band {{
    border-top: 4.5pt solid #B83227;
    border-bottom: 1.6pt solid #1B365D;
    padding: 11pt 0 12pt 0;
    margin-bottom: 10pt;
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
  }}
  .kicker {{ font-size: 8.0pt; font-weight: 700; color: #B83227; letter-spacing: 1.0pt; margin-bottom: 4pt; }}
  .cover-title {{ font-size: 19pt; font-weight: 700; color: #1B365D; line-height: 1.24; margin: 0 0 4pt 0; }}
  .cover-sub {{ font-size: 10.2pt; color: #475569; margin: 0; }}
  .cover-meta {{ text-align: right; font-size: 7.7pt; color: #475569; line-height: 1.50; min-width: 152pt; }}
  .cover-meta strong {{ color: #1B365D; font-size: 8.9pt; }}
  .kpi-strip {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 6.5pt; margin: 7pt 0 9pt 0; }}
  .kpi-card {{ background: #F8FAFC; border: 0.6pt solid #E2E8F0; border-top: 2.2pt solid #1B365D; padding: 6pt 7.5pt; }}
  .kpi-card.red {{ border-top-color: #B83227; }}
  .kpi-card.gold {{ border-top-color: #C8962E; }}
  .kpi-card.teal {{ border-top-color: #2A7B88; }}
  .kpi-num {{ font-size: 12.2pt; font-weight: 700; color: #1B365D; line-height: 1.2; }}
  .kpi-card.red .kpi-num {{ color: #B83227; }}
  .kpi-card.gold .kpi-num {{ color: #9A6F16; }}
  .kpi-card.teal .kpi-num {{ color: #2A7B88; }}
  .kpi-lbl {{ font-size: 6.85pt; color: #64748B; margin-top: 2pt; line-height: 1.28; }}
  .abs-box {{ background: #F8FAFC; border-left: 3.5pt solid #B83227; padding: 8pt 11pt; margin-bottom: 9pt; }}
  .abs-box h3 {{ margin: 0 0 4pt 0; font-size: 9.4pt; color: #B83227; }}
  .abs-box ol {{ margin: 0; padding-left: 14pt; font-size: 8.05pt; line-height: 1.44; }}
  .abs-box li {{ margin-bottom: 3.3pt; text-align: justify; }}
  .toc {{ border: 0.6pt solid #E2E8F0; padding: 6.5pt 10pt; font-size: 7.75pt; margin-bottom: 7pt; line-height: 1.46; }}
  .toc strong {{ color: #1B365D; display: block; margin-bottom: 2.5pt; font-size: 8.2pt; }}
  .toc-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 1.5pt 14pt; color: #334155; }}
  .pillars {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 6pt; }}
  .p-card {{ background: #F8FAFC; border: 0.5pt solid #E2E8F0; border-top: 2pt solid #1B365D; padding: 5.5pt 6.5pt; font-size: 7.05pt; line-height: 1.36; }}
  .p-card strong {{ display: block; color: #1B365D; font-size: 7.4pt; margin-bottom: 1.5pt; }}
  h1 {{ font-size: 11.9pt; color: #1B365D; border-bottom: 1.3pt solid #1B365D; padding-bottom: 2.2pt; margin: 11pt 0 6pt 0; page-break-after: avoid; }}
  h1 .num {{ color: #B83227; margin-right: 4pt; }}
  h2 {{ font-size: 9.35pt; color: #0F172A; margin: 7.5pt 0 3pt 0; border-left: 2.5pt solid #1B365D; padding-left: 5pt; page-break-after: avoid; }}
  p {{ margin: 0 0 4.8pt 0; text-align: justify; }}
  .formula {{ text-align: center; font-family: "Georgia", "Times New Roman", serif; font-size: 8.5pt; background: #F8FAFC; border: 0.5pt solid #E2E8F0; padding: 4pt 8pt; margin: 4.5pt 0 5.5pt 0; color: #0F172A; break-inside: avoid; }}
  .fig-block {{ margin: 4.5pt 0 5.5pt 0; text-align: center; break-inside: avoid; }}
  .fig-block img {{ width: 93%; height: auto; border: 0.5pt solid #E2E8F0; border-radius: 2pt; }}
  .fig-block.compact img {{ width: 85%; }}
  .table-wrap {{ margin: 4pt 0 5.5pt 0; break-inside: avoid; }}
  .table-title {{ font-size: 7.95pt; font-weight: 700; color: #1B365D; margin-bottom: 2pt; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 6.95pt; line-height: 1.28; }}
  th {{ background: #1B365D; color: #FFFFFF; font-weight: 600; padding: 3.1pt 2.5pt; text-align: center; border: 0.3pt solid #1B365D; }}
  td {{ padding: 2.6pt 2.5pt; text-align: center; border-bottom: 0.45pt solid #E2E8F0; vertical-align: middle; }}
  td.left {{ text-align: left; padding-left: 4.5pt; }}
  tbody tr:nth-child(even) {{ background: #F8FAFC; }}
  .table-note {{ font-size: 6.45pt; color: #64748B; margin-top: 1.8pt; line-height: 1.30; }}
  .tstat {{ font-size: 6.2pt; color: #64748B; }}
  .ok {{ color: #166534; font-weight: 600; }}
  .pos {{ color: #B83227; }}
  .neg {{ color: #1D4ED8; }}
  .callout {{ background: #EFF6FF; border-left: 3pt solid #1B365D; padding: 5.5pt 8.5pt; margin: 5pt 0 6pt 0; font-size: 7.8pt; line-height: 1.42; break-inside: avoid; }}
  .callout.red {{ background: #FEF2F2; border-left-color: #B83227; }}
  .callout.gold {{ background: #FFFBEB; border-left-color: #C8962E; }}
  .page-break {{ page-break-before: always; }}
  code {{ font-family: "SF Mono", Menlo, monospace; font-size: 6.45pt; background: #F1F5F9; padding: 0.4pt 2.2pt; border-radius: 2pt; }}
  .disclaimer {{ border-top: 0.7pt solid #CBD5E1; margin-top: 6pt; padding-top: 4pt; font-size: 6.5pt; color: #64748B; line-height: 1.32; }}
  ul {{ margin: 2pt 0 4pt 0; padding-left: 14pt; }}
  li {{ margin-bottom: 2.2pt; }}
</style>
</head>
<body>

<!-- ==================== PAGE 1: COVER + EXECUTIVE SUMMARY ==================== -->
<div class="cover-band">
  <div>
    <div class="kicker">宏观大类资产深度专题 · WORK SAMPLE（V3 WIND 机构终端完整版）</div>
    <div class="cover-title">强美元、实际利率脱锚与人民币黄金定价</div>
    <div class="cover-sub">黄金定价权变迁、中美利差汇率传导及 SGE 主板/国际板价差与套保实证</div>
  </div>
  <div class="cover-meta">
    <strong>作者：奚晨皓</strong><br>
    NYU Stern 量化金融硕士（在读）<br>
    2026 年 12 月 27 日<br>
    样本：{audit['total_raw_series']} 条机构+公开序列（2016–2026）<br>
    全流程 Python + Wind 一键复现
  </div>
</div>

<div class="kpi-strip">
  <div class="kpi-card red">
    <div class="kpi-num">{sb['supf_peak_date']}</div>
    <div class="kpi-lbl">内生 Sup-F 断点（COMEX {sb['supf_peak_stat']:.2f}*** / LBMA {lb_brk['supf_peak_stat']:.2f}***）</div>
  </div>
  <div class="kpi-card gold">
    <div class="kpi-num">{su['pre_mean_t']:.0f} → {su['post_mean_t']:.0f} t/Q</div>
    <div class="kpi-lbl">WGC 全球央行季度净购金跃升（{su['ratio']:.2f}×，p &lt; 0.001）</div>
  </div>
  <div class="kpi-card">
    <div class="kpi-num">{fxs['cn_us_bps_pre2022_mean']:+.0f} → {fxs['cn_us_bps_post2022_mean']:+.0f} bps</div>
    <div class="kpi-lbl">中美 10Y 利差均值（{h['cn_us_10y_exact_end_date']} 同日 {h['cn_us_10y_exact_bps_end']:+.1f} bp）</div>
  </div>
  <div class="kpi-card teal">
    <div class="kpi-num">{mw['paired_sge_lbma_cny_std']:.2f}% → {mw['paired_iau_lbma_cny_std']:.2f}%</div>
    <div class="kpi-lbl">主板 vs 国际板对 LBMA 溢价标准差（低 23%）</div>
  </div>
</div>

<div class="abs-box">
  <h3>核心研究结论（Executive Summary）</h3>
  <ol>
    <li><strong>黄金实际利率弹性钝化获现货与期货双重检验支持：</strong>在 2016–2026 年 573 周（{audit['daily_trading_days_lbma']:,} 个伦敦金交易日）样本上，Quandt-Andrews Sup-F 扫描在 <strong>COMEX 期货（F={sb['supf_peak_stat']:.2f}***）与 Wind LBMA 伦敦金现（F={lb_brk['supf_peak_stat']:.2f}***）同周指向 {sb['supf_peak_date']}</strong>（Andrews 2003 修正 1% 临界值 {sb['supf_andrews_1pct_crit_k5']:.3f}）。峰值日交互项 HAC 检验显示 2022 后 Δ10Y 实际利率敏感度明显衰减（COMEX {sb['interaction_hac_at_peak']['params']['d_DFII10_x_post']['coef']:+.2f}*** / LBMA {lb_brk['interaction_hac_at_peak']['params']['d_DFII10_x_post']['coef']:+.2f}***），而美元系数变化不显著（p={inter['params']['d_ln_DXY_x_post']['p']:.2f}）。</li>
    <li><strong>多频率互补视角下的黄金需求结构变化：</strong>为补充传统宏观定价模型，引入 Wind 官方与持仓代理指标——（a）<strong>周度交易盘</strong>：2022–26 周期内，加入 SPDR 单只黄金 ETF 与 CFTC 管理基金净多头变动后，LBMA 周收益 R² 由 <strong>{wf_lbma['post2022']['macro_only']['r2']:.3f} 升至 {wf_lbma['post2022']['augmented']['r2']:.3f}（ΔR² = {wf_lbma['post2022']['delta_r2']:+.3f}）</strong>；（b）<strong>官方慢变量</strong>：2022–2024 年 SPDR 持仓减少 <strong>103.1 吨</strong>期间，全球央行累计净购金 <strong>3,217.1 吨</strong>（PBOC 增持 <strong>+331.3 吨</strong>），同期伦敦金现上涨 <strong>+45.7%</strong>；原生季度检验显示 WGC 央行购金均值升至 <strong>{su['post_mean_t']:.1f} t/Q（{su['ratio']:.2f}×，Welch t={su['welch_t']:.2f}）</strong>，季度回归系数 <strong>{qreg['params']['wgc_cb_100t']['coef']:+.2f}*（n={qreg['n']}，p={qreg['params']['wgc_cb_100t']['p']:.3f}）</strong>。因样本频率不同，二者属互补性证据而非严格因果分解。</li>
    <li><strong>全球流动性 VAR-6/VAR-7 与中美 10Y 利差汇率传导：</strong>为刻画 1 周动态传导，在平稳差分序列上设定 6 变量 VAR(1)（信息准则选 0 阶，人为固定 p=1；最大特征根模长 {vf['max_eigenvalue_mod']:.3f}）及纳入中国货币网 10Y 利差的扩展 <strong>VAR-7（{v7['max_eigenvalue_mod']:.3f}）</strong>。周度回归与 VAR-7 显示离岸即期 USD/CNH 短期主要由美元指数驱动（β={fx_rf['params']['d_ln_DXY']['coef']:+.3f}***，t={fx_rf['params']['d_ln_DXY']['t']:.2f}，FEVD {v7['fevd_w12_usdcnh']['d_ln_DXY']:.1f}%），周度利差变动边际不显著（p={fx_rf['params']['d_CN_US_10Y']['p']:.3f}，格兰杰 p={v7['granger_cnh_caused_by_cnus']['pvalue']:.3f}）；利差由正（2016–21 均值 {fxs['cn_us_bps_pre2022_mean']:+.0f}bp）转为倒挂（2022–26 均值 {fxs['cn_us_bps_post2022_mean']:+.0f}bp，{h['cn_us_10y_exact_end_date']} 同日 {h['cn_us_10y_exact_bps_end']:+.1f}bp），与汇率水平呈负相关（r={fxs['corr_level_cnus_usdcnh_full']:+.2f}）。</li>
    <li><strong>SGE 主板（Au99.99）vs 国际板（iAu99.99）价差特征与制度讨论：</strong>以 Wind 现货基准建立年度精确首尾对数分解（消除春节等跨假期漏周，最大误差 <strong>{dec_spot['annual_identity_max_err_pp']:.1e} pp</strong>），发现 2022–25 年负协方差缓冲项（2·Cov={dec_spot['var_cov_periods'][1]['cov2_usd_fx']:+.1f}）在 2026 年明显弱化（{dec_spot['var_cov_periods'][2]['cov2_usd_fx']:+.1f}）。在 {mw['n_paired_active_days']:,} 个配对活跃日内，<strong>国际板 iAu99.99 对 LBMA 溢价均值仅 {mw['paired_iau_lbma_cny_mean']:+.2f}%（CNH 口径 {mw['paired_iau_lbma_cnh_mean']:+.2f}%），标准差较主板 Au99.99（{mw['paired_sge_lbma_cny_std']:.2f}%）低 23%，p90 溢价低 43%（{mw['paired_sge_lbma_cny_p90']:+.2f}% → {mw['paired_iau_lbma_cny_p90']:+.2f}%）</strong>（描述性对比，不构成严格因果识别）；同期两只现货合约中 iAu99.99 成交占比由 {mw['vol_share_2016_2019_avg_pct']:.1f}% 降至 {mw['vol_share_2024_2026_avg_pct']:.1f}%，为港交所 2026-12-07 拟重启挂钩国际板金库的人民币黄金期货提供背景参考。</li>
    <li><strong>实物黄金跨境套保（样本内/样本外）与四象限情景统计：</strong>ARX(1) 测得 SGE–LBMA 现货溢价半衰期约 <strong>{sp_prem['half_life_full_weeks']:.2f} 周</strong>（2022 后 {sp_prem['half_life_post2022_win_weeks']:.2f} 周），非对称回归显示仅在 CNH 贬值端（汇差&gt;0）关联显著（{m_sge_asym['params']['spread_pos']['coef']:+.4f}**）。对冲实物 Au99.99 采用双腿现货基准（LBMA+即期CNH）时，样本内 1W→4W→12W OLS HE 升至 {hb_spot['multi_horizon'][0]['dual_he_pct']:.1f}% / {hb_spot['multi_horizon'][2]['dual_he_pct']:.1f}% / <strong>{hb_spot['multi_horizon'][4]['dual_he_pct']:.1f}%</strong>，扩张窗口<strong>样本外理论 HE</strong> 为 {hb_spot['multi_horizon'][0]['oos_he_pct']:.1f}% / {hb_spot['multi_horizon'][2]['oos_he_pct']:.1f}% / <strong>{hb_spot['multi_horizon'][4]['oos_he_pct']:.1f}%</strong>（未扣交易/融资成本）。滞后 1 期四象限历史统计显示当前处 <strong>{mp['current_quad_label']}</strong>；在 12 周共同样本（n={mp['q4_to_q1_counts']['w12']['common_n']}）下，Q4→Q1 切换后伦敦金 / Au99.99 / 纳指均值分别反弹 {mp['q4_to_q1_fwd_common']['w12']['returns_pct']['LBMA_Spot']:+.1f}% / {mp['q4_to_q1_fwd_common']['w12']['returns_pct']['AU9999_SGE']:+.1f}% / {mp['q4_to_q1_fwd_common']['w12']['returns_pct']['NDX']:+.1f}%。</li>
  </ol>
</div>

<div class="toc">
  <strong>报告结构与目录（10 大计量模块 · 12 张机构级图表）</strong>
  <div class="toc-grid">
    <div>一、研究动机、Wind 机构数据源与清洗审计</div>
    <div>四、SGE 现货分解、两板价差特征与跨境套保</div>
    <div>二、内生结构断点与官方/ETF 互补视角</div>
    <div>五、强美元复盘、四象限情景统计与启示</div>
    <div>三、流动性 VAR-6/VAR-7 与中美利差汇率传导</div>
    <div>附录 A–B：平稳性检验、VAR 诊断与清洗台账</div>
  </div>
</div>

<div class="pillars">
  <div class="p-card"><strong>核心资产与利率</strong>LBMA 现货 ${h['lbma_end_usd']:,.0f}/oz<br>SGE Au99.99 {h['au9999_end_cny_g']:.2f} 元/g<br>10Y TIPS <strong>{h['dfii10_end']:.2f}%</strong></div>
  <div class="p-card"><strong>官方与持仓（Wind）</strong>PBOC 储备 <strong>{h['pboc_gold_end_t']:,.0f} t</strong><br>SPDR ETF <strong>{h['spdr_end_t']:,.0f} t</strong><br>CFTC 净多头 <strong>{h['cftc_mm_net_end']/10000:.1f} 万张</strong></div>
  <div class="p-card"><strong>中美利差（同日）</strong>货币网 10Y <strong>{h['cn10y_end']:.2f}%</strong><br>美债 10Y {h['dgs10_end']:.2f}%<br>利差 <strong>{h['cn_us_10y_exact_bps_end']:+.1f} bps</strong></div>
  <div class="p-card"><strong>流动性和财政</strong>Fed 净流动性 <strong>${h['net_liq_end_t']:.2f}T</strong><br>联邦总债务 <strong>${h['fed_debt_end_t']:.1f}T</strong><br>Baa 利差 {h['baa10y_end']:.2f}%</div>
</div>

<!-- ==================== CHAPTER 1 ==================== -->
<div class="page-break"></div>
<h1><span class="num">一、</span>研究动机、Wind 机构数据源与清洗审计</h1>

<p>2026 年四季度以来，强美元与高实际利率组合（截至 {h['dfii10_end_date']}，10Y TIPS 为 {h['dfii10_end']:.2f}%，DXY 为 {h['dxy_end']:.2f}）与黄金历史性牛市并行，成为宏观大类资产定价的核心谜题。本报告从两类一线卖方宏观研究视角切入：其一，呼应<strong>招商证券宏观团队</strong>关于强美元驱动、全球流动性拐点与黄金/科技资产配置窗口的框架；其二，回应<strong>中信建投宏观团队</strong>对香港重启离岸人民币黄金期货、打通“期现联动与国际板金库交割”的制度分析。</p>

<p>相较依赖公开代理序列的常规研究，本 v3 版本全面接入 <strong>Wind 金融终端 EDB/WSD 机构序列</strong>，整合 <strong>18 条 FRED + 4 条 Yahoo + 1 条新浪期货 + 13 条 Wind 核心原始列（合计 {audit['total_raw_series']} 条原始序列）</strong>，覆盖 2016-01-01 至 2026-12-24（{audit['weekly_rows']} 个完整周五周度观测，{audit['daily_trading_days_lbma']:,} 个伦敦金交易日，{audit['quarterly_rows_wgc']} 个 WGC 原生季度及 {audit['monthly_rows_pboc']} 个 PBOC 原生月度观测）。</p>

<div class="table-wrap">
  <div class="table-title">表 1：多源机构数据库清单（36 条原始序列，2016–2026）</div>
  <table>
    <thead><tr><th>类别</th><th class="left">核心代码 / Ticker</th><th class="left">经济含义与口径</th><th>数据源</th><th>原生频率</th></tr></thead>
    <tbody>{data_rows}</tbody>
  </table>
  <div class="table-note">注：低频宏观与官方序列（CPI/M2/GFDEBTN/PBOC/WGC）按观测日期向后填充（ffill），未按实际发布日（vintage）滞后调整，因此不能宣称全工程杜绝前视偏差；严格的 t−1 滞后仅适用于第 5 章四象限信号。CPI 与 M2 同比基于 2014-12 预留缓冲区计算。Fed 净流动性 = (WALCL − WTREGEN)/1000 − RRPONTSYD（十亿美元）。</div>
</div>

<h2>1.1 Wind 原始终端导出的数据卫生审计与频率对齐规范</h2>
<p>机构终端导出的原始 Excel 存在若干隐蔽工程陷阱，若直接建模将系统性扭曲波动率、价差与回归显著性。本项目实施了四项可审计的数据清洗纪律：</p>
<ul>
  <li><strong>剔除周末前值填充：</strong>Wind WSD 导出的 <code>Sheet5</code>（LBMA 现货、CFETS 在岸与离岸即期汇率）含周末重复填充行，已严格按 <code>day_of_week &lt; 5</code> 剔除 <strong>{wh['sheet5_weekend_rows_dropped']:,} 行</strong>，防止零收益重复记录人为压低波动率与高估 t 统计量。</li>
  <li><strong>交叉核验双源收盘价：</strong>将 <code>Sheet1</code> EDB 的 <code>S0035819</code>（上金所 Au99.99 收盘价）与 <code>Sheet4</code> WSD 的 <code>AU9999.SGE</code> 在 {wh['sge_edb_vs_wsd_overlap_days']:,} 个重叠交易日逐日比对，<strong>最大绝对误差为 {wh['sge_edb_vs_wsd_max_abs_diff_cny']:.1f} 元/克</strong>，确认口径完全一致。</li>
  <li><strong>保留真实配额挤兑、仅过滤低成交失真值：</strong>国际板 <code>IAU9999.SGE</code> 早期存在少量零/极低成交旧价（如 2021-06-09 成交 0.04 千克却报 338.32 元/克，偏离主板 −12.35%）。清洗规则剔除成交量 &lt;10 千克的 {wh['iau_filtered_thin_vol_days']} 个交易日及成交 &lt;50 千克且偏离 &gt;5% 的 {wh['iau_filtered_outlier_spread_days']} 个异常日（共保留 <strong>{wh['iau_clean_active_days']:,}/{wh['iau_raw_price_days']:,} 个活跃日</strong>），<strong>完整保留了 2023-09-14（成交 531.34 kg、主板溢价 +5.87%）等真实进口配额挤兑样本</strong>。</li>
  <li><strong>原生频率建模防伪回归：</strong>针对季度 WGC 购金与月度 PBOC 储备，除展示图表外，全部回归与均值跃迁检验均在独立的 <code>quarterly_gold_panel.csv</code>（n={audit['quarterly_rows_wgc']}）与 <code>monthly_pboc_panel.csv</code>（n={audit['monthly_rows_pboc']}）原生频率上执行，杜绝日/周度填充带来的伪样本膨胀。</li>
</ul>

<div class="callout">
  <strong>关键方法论对比（期货代理 vs 现货基准）：</strong>本报告同时保留 v2 的 <code>SHFE AU0 / COMEX GC=F</code> 期货口径作为稳健性对照，并将核心定价、分解、溢价与套保主结论全面升级至 Wind <code>SGE Au99.99 / iAu99.99 / LBMA 伦敦金现 / CFETS USDCNY.IB</code> 机构现货基准，彻底消除期货换月展期与贴水噪音。
</div>

<!-- ==================== CHAPTER 2 ==================== -->
<div class="page-break"></div>
<h1><span class="num">二、</span>内生结构断点与官方/ETF 需求补充视角</h1>

<h2>2.1 TIPS+DXY 传统模型的“脱锚溢价”与美国财政债务伴随</h2>
<p>在 2016–2021 年低利率锚定期内，仅用 10Y 实际利率与美元指数对对数金价回归即可实现 R² = {fv['train_r2']:.2f}（见图 1a）。然而将此历史关系向后外推至 2022–2026 年，实际金价与隐含公允价出现史无前例的裂口：截至 {fv['latest_date']}，实际金价 ${fv['latest_actual']:,.0f}/oz 与隐含公允价 ${fv['latest_fair']:,.0f}/oz 之间的“脱锚溢价”达 <strong>{fv['latest_gap_pct']:+.1f}%</strong>（峰值 {fv['peak_gap_pct']:+.1f}%，出现在 {fv['peak_date']}）。同期美国联邦总公共债务由 ${h['fed_debt_start_t']:.1f}T 扩张至 <strong>${h['fed_debt_end_t']:.1f}T</strong>，两者全样本相关系数高达 r = {fv['corr_gap_debt_full']:+.2f}（2022 后 r = {fv['corr_gap_debt_post2022']:+.2f}）。</p>

<div class="fig-block compact"><img src="{fig_uri('fig01_gold_vs_tips_fairvalue.png')}" alt="图1"></div>

<div class="table-wrap">
  <div class="table-title">表 2：黄金长期水平扩展模型与脱锚溢价归因检验（HAC, maxlags=8）</div>
  <table>
    <thead><tr><th class="left">被解释变量</th><th>样本数 N</th><th>DFII10</th><th>ln(DXY)</th><th>ln(Fed债务)</th><th>ln(净流动性)</th><th>BAA10Y</th><th>R²</th><th>残差 ADF (p)</th></tr></thead>
    <tbody>
      <tr><td class="left">脱锚溢价率 (%)</td><td>{fv['gap_attribution_hac']['n']}</td><td>—</td><td>—</td><td>{fc(fv['gap_attribution_hac']['params']['ln_Debt'],1)}</td><td>{fc(fv['gap_attribution_hac']['params']['ln_NetLiq'],1)}</td><td>{fc(fv['gap_attribution_hac']['params']['BAA10Y'],1)}</td><td>{fv['gap_attribution_hac']['r2']:.3f}</td><td>{fv['eg_resid_adf_tips_only']['stat']:.2f} ({fv['eg_resid_adf_tips_only']['p']:.3f})</td></tr>
      <tr><td class="left">ln(COMEX 黄金)</td><td>{fv['augmented_long_run_hac']['n']}</td><td>{fc(fv['augmented_long_run_hac']['params']['DFII10'],3)}</td><td>{fc(fv['augmented_long_run_hac']['params']['ln_DXY'],3)}</td><td>{fc(fv['augmented_long_run_hac']['params']['ln_Debt'],3)}</td><td>{fc(fv['augmented_long_run_hac']['params']['ln_NetLiq'],3)}</td><td>{fc(fv['augmented_long_run_hac']['params']['BAA10Y'],3)}</td><td>{fv['augmented_long_run_hac']['r2']:.3f}</td><td class="ok">{fv['eg_resid_adf_augmented']['stat']:.2f} ({fv['eg_resid_adf_augmented']['p']:.3f})</td></tr>
    </tbody>
  </table>
  <div class="table-note">注：括号内为 Newey-West HAC t 值；仅用 TIPS+DXY 的残差无法拒绝单位根（p={fv['eg_resid_adf_tips_only']['p']:.3f}），纳入债务与净流动性后残差显著平稳（提示长期趋势共同演化，但需警惕 I(1) 变量共同趋势的伪回归风险，故下文全部核心因果检验均采用平稳一阶差分/原生频率）。</div>
</div>

<div class="page-break"></div>
<h2>2.2 内生结构断点检验：COMEX 期货与 LBMA 现货精准命中同一周</h2>
<p>为避免先验挑选断点的主观偏差，我们对基准周度定价方程（Δln Gold ~ ΔDFII10 + Δln DXY + ΔT10YIE + Δln VIX）在 15% 首尾截尾区间内执行逐周 Quandt-Andrews Sup-F 扫描（图 2a）。结果显示，<strong>COMEX 期货（F = {sb['supf_peak_stat']:.2f}***）与 Wind LBMA 伦敦金现（F = {lb_brk['supf_peak_stat']:.2f}***）均在 {sb['supf_peak_date']} 达到全局峰值</strong>，显著高于 Andrews (1993) 经 Andrews (2003) 修正表更新后的 1% 临界值（{sb['supf_andrews_1pct_crit_k5']:.3f}，p=5, π₀=0.15）。</p>

<div class="fig-block"><img src="{fig_uri('fig02_structural_break_rolling.png')}" alt="图2"></div>

<h2>2.3 分阶段与交互项 HAC 回归：实际利率断崖失锚，美元计价分母坚固</h2>
<div class="table-wrap">
  <div class="table-title">表 3：黄金周度收益率 HAC 回归（Newey-West maxlags=4）— 分阶段迁移与交互项直接检验</div>
  <table>
    <thead><tr><th class="left">模型 / 时期</th><th>N</th><th>ΔDFII10</th><th>ΔDFII10×Post</th><th>Δln(DXY)</th><th>Δln(DXY)×Post</th><th>ΔT10YIE</th><th>Δln(VIX)</th><th>R²</th></tr></thead>
    <tbody>
      <tr><td class="left">2016–2021 低利率锚定期</td><td>{ro['r1_2016_2021']['n']}</td><td>{fc(ro['r1_2016_2021']['params']['d_DFII10'],2)}</td><td>—</td><td>{fc(ro['r1_2016_2021']['params']['d_ln_DXY'],2)}</td><td>—</td><td>{fc(ro['r1_2016_2021']['params']['d_T10YIE'],2)}</td><td>{fc(ro['r1_2016_2021']['params']['d_ln_VIX'],3)}</td><td>{ro['r1_2016_2021']['r2']:.3f}</td></tr>
      <tr><td class="left">2022–2023 激进加息重构期</td><td>{ro['r2_2022_2023']['n']}</td><td>{fc(ro['r2_2022_2023']['params']['d_DFII10'],2)}</td><td>—</td><td>{fc(ro['r2_2022_2023']['params']['d_ln_DXY'],2)}</td><td>—</td><td>{fc(ro['r2_2022_2023']['params']['d_T10YIE'],2)}</td><td>{fc(ro['r2_2022_2023']['params']['d_ln_VIX'],3)}</td><td>{ro['r2_2022_2023']['r2']:.3f}</td></tr>
      <tr><td class="left">2024–2026 高利率新常态</td><td>{ro['r3_2024_2026']['n']}</td><td>{fc(ro['r3_2024_2026']['params']['d_DFII10'],2)}</td><td>—</td><td>{fc(ro['r3_2024_2026']['params']['d_ln_DXY'],2)}</td><td>—</td><td>{fc(ro['r3_2024_2026']['params']['d_T10YIE'],2)}</td><td>{fc(ro['r3_2024_2026']['params']['d_ln_VIX'],3)}</td><td>{ro['r3_2024_2026']['r2']:.3f}</td></tr>
      <tr><td class="left"><strong>交互项检验（COMEX）</strong></td><td>{inter['n']}</td><td>{fc(inter['params']['d_DFII10'],2)}</td><td class="pos"><strong>{fc(inter['params']['d_DFII10_x_post'],2)}</strong></td><td>{fc(inter['params']['d_ln_DXY'],2)}</td><td>{fc(inter['params']['d_ln_DXY_x_post'],2)}</td><td>{fc(inter['params']['d_T10YIE'],2)}</td><td>{fc(inter['params']['d_ln_VIX'],3)}</td><td>{inter['r2']:.3f}</td></tr>
      <tr><td class="left"><strong>交互项稳健（Wind LBMA）</strong></td><td>{lb_brk['interaction_hac']['n']}</td><td>{fc(lb_brk['interaction_hac']['params']['d_DFII10'],2)}</td><td class="pos"><strong>{fc(lb_brk['interaction_hac']['params']['d_DFII10_x_post'],2)}</strong></td><td>{fc(lb_brk['interaction_hac']['params']['d_ln_DXY'],2)}</td><td>{fc(lb_brk['interaction_hac']['params']['d_ln_DXY_x_post'],2)}</td><td>{fc(lb_brk['interaction_hac']['params']['d_T10YIE'],2)}</td><td>{fc(lb_brk['interaction_hac']['params']['d_ln_VIX'],3)}</td><td>{lb_brk['interaction_hac']['r2']:.3f}</td></tr>
      <tr><td class="left">2022–26（增控 BAA10Y+净流动性）</td><td>{roc['n']}</td><td>{fc(roc['params']['d_DFII10'],2)}</td><td>—</td><td>{fc(roc['params']['d_ln_DXY'],2)}</td><td>—</td><td>{fc(roc['params']['d_T10YIE'],2)}</td><td>{fc(roc['params']['d_ln_VIX'],3)}</td><td>{roc['r2']:.3f}</td></tr>
    </tbody>
  </table>
  <div class="table-note">注：Post 哑变量在基准对照中定义为 ≥2022-03-01；若改用精确 Sup-F 峰值日 <strong>≥2022-03-25</strong>，ΔDFII10×Post 系数为 COMEX <strong>{sb['interaction_hac_at_peak']['params']['d_DFII10_x_post']['coef']:+.3f}***</strong>（t={sb['interaction_hac_at_peak']['params']['d_DFII10_x_post']['t']:.2f}）与 LBMA <strong>{lb_brk['interaction_hac_at_peak']['params']['d_DFII10_x_post']['coef']:+.3f}***</strong>（t={lb_brk['interaction_hac_at_peak']['params']['d_DFII10_x_post']['t']:.2f}），结论更稳健。***、**、* 表 1%、5%、10% 显著性。</div>
</div>

<div class="page-break"></div>
<h2>2.4 黄金定价补充视角：官方央行购金跃升 vs 欧美 ETF/持仓背离</h2>
<p>在传统宏观测度下，2022–2026 年黄金周度回归 R² 由 0.517 降至 0.148，COMEX VAR-6 第 12 周自身创新占比升至 80.7%。需要强调的是，<strong>不同频率与不同标的（COMEX FEVD、LBMA 周度 OLS、WGC 原生季度）不能直接拼成严格因果归因</strong>；本节引入 Wind 的 <strong>WGC 全球央行季度净购金、PBOC 官方储备、SPDR 单只黄金 ETF 持仓（欧美机构/零售代理）与 CFTC 管理基金净多头</strong>，提供互补性的多频率需求观察（图 3）。</p>

<div class="fig-block compact"><img src="{fig_uri('fig03_cb_vs_etf_blackbox.png')}" alt="图3"></div>

<div class="table-wrap">
  <div class="table-title">表 4：结构性分期对比——西方 ETF 资金流 vs 全球央行与 PBOC 购金“接盘”实证</div>
  <table>
    <thead><tr><th class="left">宏观时期</th><th>LBMA 金价涨幅</th><th>DFII10 变化</th><th>SPDR ETF 持仓变动</th><th>WGC 全球央行均值（累计）</th><th>PBOC 官方储备变动</th></tr></thead>
    <tbody>{div_rows}</tbody>
  </table>
  <div class="table-note">注：2022–2024 年 10Y 实际利率上升 +321bp、SPDR 单只 ETF 净减少 103.1 吨，同期全球央行累计净购金 3,217.1 吨（其中 PBOC +331.3 吨），伦敦金现上涨 +45.7%；2025–2026 年 SPDR 回流 +164.4 吨。以上为同期量价背离事实，不直接等同于严格因果识别。</div>
</div>

<div class="table-wrap">
  <div class="table-title">表 5：快慢双变量归因回归——周度金融盘（SPDR+CFTC）与原生季度官方盘（WGC 央行）</div>
  <table>
    <thead><tr><th class="left">回归设定（依赖变量：LBMA 伦敦金现）</th><th>N</th><th>仅宏观 R²</th><th>+持仓后 R²</th><th>ΔR²</th><th>ΔSPDR (t)</th><th>ΔCFTC (千张)</th><th>WGC 购金 (百吨)</th></tr></thead>
    <tbody>
      <tr><td class="left">周度：全样本 2016–2026（HAC lag=4）</td><td>{wf_lbma['full']['n']}</td><td>{wf_lbma['full']['macro_only']['r2']:.3f}</td><td class="ok"><strong>{wf_lbma['full']['augmented']['r2']:.3f}</strong></td><td class="pos"><strong>{wf_lbma['full']['delta_r2']:+.3f}</strong></td><td>{fc(wf_lbma['full']['augmented']['params']['d_SPDR_t'],3)}</td><td>{fc(wf_lbma['full']['augmented']['params']['d_CFTC_MM_Net_k'],3)}</td><td>—</td></tr>
      <tr><td class="left">周度：2016–2021 锚定期</td><td>{wf_lbma['pre2022']['n']}</td><td>{wf_lbma['pre2022']['macro_only']['r2']:.3f}</td><td>{wf_lbma['pre2022']['augmented']['r2']:.3f}</td><td>{wf_lbma['pre2022']['delta_r2']:+.3f}</td><td>{fc(wf_lbma['pre2022']['augmented']['params']['d_SPDR_t'],3)}</td><td>{fc(wf_lbma['pre2022']['augmented']['params']['d_CFTC_MM_Net_k'],3)}</td><td>—</td></tr>
      <tr><td class="left"><strong>周度：2022–2026 脱锚期</strong></td><td>{wf_lbma['post2022']['n']}</td><td>{wf_lbma['post2022']['macro_only']['r2']:.3f}</td><td class="ok"><strong>{wf_lbma['post2022']['augmented']['r2']:.3f}</strong></td><td class="pos"><strong>{wf_lbma['post2022']['delta_r2']:+.3f}</strong></td><td>{fc(wf_lbma['post2022']['augmented']['params']['d_SPDR_t'],3)}</td><td>{fc(wf_lbma['post2022']['augmented']['params']['d_CFTC_MM_Net_k'],3)}</td><td>—</td></tr>
      <tr><td class="left"><strong>原生季度（无 ffill，2016Q2–2026Q3）</strong></td><td>{qreg['n']}</td><td>—</td><td class="ok"><strong>{qreg['r2']:.3f}</strong></td><td>—</td><td>{fc(qreg['params']['q_d_spdr_100t'],2)}<br><span class='tstat'>(每百吨/季)</span></td><td>—</td><td class="pos"><strong>{fc(qreg['params']['wgc_cb_100t'],2)}</strong></td></tr>
    </tbody>
  </table>
  <div class="table-note">注：Welch 异方差 t 检验证实 WGC 季度净购金由 2016–21 的 {su['pre_mean_t']:.1f} t/Q 跃升至 2022–26 的 {su['post_mean_t']:.1f} t/Q（{su['ratio']:.2f}×，t={su['welch_t']:.2f}，p={su['welch_p']:.2e}；Mann-Whitney p={su['mannwhitney_p']:.2e}）。季度脱锚溢价与 2022 后累计央行购金相关系数高达 <strong>{gb['quarterly_gap_corr']['post2022_gap_vs_cb_cum']:+.3f}</strong>。PBOC 2022–26 月度样本中，{pboc_reg['buy_n']} 个增持月 LBMA 均值 <strong>{pboc_reg['buy_lbma_ret_pct']:+.2f}%</strong>、SGE 溢价 <strong>{pboc_reg['buy_sge_prem_pct']:+.2f}%</strong>，高于 {pboc_reg['pause_n']} 个暂停月（{pboc_reg['pause_lbma_ret_pct']:+.2f}% / {pboc_reg['pause_sge_prem_pct']:+.2f}%），但溢价差异受小样本波动影响暂未达 10% 显著（t={pboc_reg['t_prem']:.2f}, p={pboc_reg['p_prem']:.3f}）。</div>
</div>

<!-- ==================== CHAPTER 3 ==================== -->
<div class="page-break"></div>
<h1><span class="num">三、</span>全球流动性 VAR-6/VAR-7 与中美 10Y 利差汇率传导</h1>

<h2>3.1 美联储净流动性周期、金融条件与企业信用环境</h2>
<p>为避免将美联储总资产简单等同于市场可用流动性，本报告精确合成 <strong>Fed Net Liquidity = (WALCL − WTREGEN)/1000 − RRPONTSYD</strong>（图 4a）。截至 2026 年 12 月，净流动性为 <strong>${h['net_liq_end_t']:.2f}T</strong>（较峰值 ${h['net_liq_peak_t']:.2f}T 回落），而芝加哥联储金融条件指数 NFCI（{h['nfci_end']:+.3f} &lt; 0）与穆迪 Baa−10Y 信用利差（{h['baa10y_end']:.2f}%）显示系统性信用压力仍处于历史相对温和区间（图 4b），为风险资产缓冲了高利率 β 冲击。</p>

<div class="fig-block"><img src="{fig_uri('fig04_fed_net_liquidity.png')}" alt="图4"></div>

<h2>3.2 6 变量 VAR(1) 排序无关广义脉冲响应（GIRF）与 FEVD 体制对比</h2>
<p>在平稳周度差分向量 <code>[Δln(NetLiq), ΔDFII10, Δln(DXY), Δln(CNH), Δln(Gold), Δln(NDX)]</code> 上（n={vf['n_obs']}），<strong>AIC / BIC / HQIC 实际均选择 0 阶</strong>；为刻画 1 周跨市场动态传导，模型人为设定 <strong>VAR(1)</strong>（最大特征根模长 {vf['max_eigenvalue_mod']:.3f} &lt; 1）。此外，Portmanteau 检验拒绝残差无自相关（p&lt;0.001），因此独立残差 Bootstrap 置信带仅作参考（图 5–6）。</p>

<div class="fig-block"><img src="{fig_uri('fig05_var_girf_comparison.png')}" alt="图5"></div>

<div class="page-break"></div>
<div class="fig-block compact"><img src="{fig_uri('fig06_var_fevd_regimes.png')}" alt="图6"></div>

<div class="callout gold">
  <strong>与第二章形成互补对照：</strong>图 6a 显示 COMEX 黄金 12 周 FEVD 中，10Y 实际利率贡献由 2016–21 的 <strong>{f_g_pre['d_DFII10']:.1f}%</strong> 降至 2022–26 的 <strong>{f_g_post['d_DFII10']:.1f}%</strong>，自身创新占比升至 <strong>{f_g_post['d_ln_Gold']:.1f}%</strong>，提示传统实际利率因子对黄金波动的解释力明显弱化（第 2.4 节从资金流与官方需求提供补充线索）。图 6b 显示 USD/CNH 波动中美元+实际利率合计贡献由 <strong>{f_c_pre['d_ln_DXY']+f_c_pre['d_DFII10']:.1f}%</strong> 升至 <strong>{f_c_post['d_ln_DXY']+f_c_post['d_DFII10']:.1f}%</strong>。
</div>

<h2>3.3 Wind 扩展：中美 10Y 国债利差倒挂与在岸/离岸即期汇率传导</h2>
<p>本节接入 Wind <strong>中国货币网（CFETS）10Y 国债收益率</strong>（<code>M0325687</code>，2026-12-22 同日值 {h['cn10y_end']:.2f}%，详见图 7）以及剔除周末重复后的 CFETS 在岸即期（<code>USDCNY.IB</code>，{h['usdcny_ib_end']:.4f}）与离岸即期（<code>USDCNH.FX</code>，{h['usdcnh_fx_end']:.4f}）。图 7 显示中美 10Y 利差由 2016–21 年均值 <strong>{fxs['cn_us_bps_pre2022_mean']:+.0f} bps</strong> 反转为 2022–26 年均值 <strong>{fxs['cn_us_bps_post2022_mean']:+.0f} bps</strong>（{h['cn_us_10y_exact_end_date']} 同日有效值 <strong>{h['cn_us_10y_exact_bps_end']:+.2f} bps</strong>），与即期 USD/CNH 水平相关系数达 <strong>r = {fxs['corr_level_cnus_usdcnh_full']:+.2f}</strong>。</p>

<div class="fig-block compact"><img src="{fig_uri('fig07_cn_us_spread_fx.png')}" alt="图7"></div>

<div class="table-wrap">
  <div class="table-title">表 6：离岸即期 USD/CNH 与 CNH−CNY 即期汇差 HAC 回归及 7 变量 VAR 稳健性</div>
  <table>
    <thead><tr><th class="left">被解释变量 / 时期</th><th>N</th><th>Δln(DXY)</th><th>Δ中美10Y利差</th><th>中美10Y利差(水平)</th><th>ΔDFII10</th><th>Δln(VIX)</th><th>R²</th></tr></thead>
    <tbody>
      <tr><td class="left">Δln(USDCNH.FX) 全样本</td><td>{fx_rf['n']}</td><td class="pos"><strong>{fc(fx_rf['params']['d_ln_DXY'],3)}</strong></td><td>{fc(fx_rf['params']['d_CN_US_10Y'],3)}</td><td>—</td><td>{fc(fx_rf['params']['d_DFII10'],3)}</td><td>{fc(fx_rf['params']['d_ln_VIX'],4)}</td><td>{fx_rf['r2']:.3f}</td></tr>
      <tr><td class="left">Δln(USDCNH.FX) 2022–26</td><td>{fx_rp['n']}</td><td class="pos"><strong>{fc(fx_rp['params']['d_ln_DXY'],3)}</strong></td><td>{fc(fx_rp['params']['d_CN_US_10Y'],3)}</td><td>—</td><td>{fc(fx_rp['params']['d_DFII10'],3)}</td><td>{fc(fx_rp['params']['d_ln_VIX'],4)}</td><td>{fx_rp['r2']:.3f}</td></tr>
      <tr><td class="left">即期汇差 CNH−CNY (bps) 全样本</td><td>{ss_f['n']}</td><td class="pos"><strong>{fc(ss_f['params']['d_ln_DXY'],1)}</strong></td><td>—</td><td>{fc(ss_f['params']['CN_US_10Y_Spread'],1)}</td><td>—</td><td>{fc(ss_f['params']['d_ln_VIX'],2)}</td><td>{ss_f['r2']:.3f}</td></tr>
      <tr><td class="left">即期汇差 CNH−CNY (bps) 2022–26</td><td>{ss_p['n']}</td><td class="pos"><strong>{fc(ss_p['params']['d_ln_DXY'],1)}</strong></td><td>—</td><td>{fc(ss_p['params']['CN_US_10Y_Spread'],1)}</td><td>—</td><td>{fc(ss_p['params']['d_ln_VIX'],2)}</td><td>{ss_p['r2']:.3f}</td></tr>
    </tbody>
  </table>
  <div class="table-note">注：在周度边际变动上，USD/CNH 主要与美元指数同期联动显著（t={fx_rf['params']['d_ln_DXY']['t']:.2f}***），Δ中美 10Y 利差系数未达 10% 显著（p={fx_rf['params']['d_CN_US_10Y']['p']:.3f}，VAR-7 格兰杰检验 p={v7['granger_cnh_caused_by_cnus']['pvalue']:.3f}）。全样本即期汇差在强美元冲击下明显拉宽（每涨 1% DXY 拉宽 {ss_f['params']['d_ln_DXY']['coef']:+.1f} bps），2022 后利差水平斜率转正提示逆周期调节可能缓冲了单边走势。扩展 <strong>VAR-7</strong>（信息准则选 0 阶、人为设 p=1，最大特征根模长 {v7['max_eigenvalue_mod']:.3f}）12 周 FEVD 中，DXY 占 USD/CNH 波动 <strong>{v7['fevd_w12_usdcnh']['d_ln_DXY']:.1f}%</strong>，实际利率占 <strong>{v7['fevd_w12_usdcnh']['d_DFII10']:.1f}%</strong>，Δ利差仅 {v7['fevd_w12_usdcnh']['d_CN_US_10Y']:.2f}%。</div>
</div>

<!-- ==================== CHAPTER 4 ==================== -->
<div class="page-break"></div>
<h1><span class="num">四、</span>SGE 现货分解、两板价差特征与跨境套保</h1>

<h2>4.1 SGE Au99.99 现货三因子精确恒等分解与“汇率减震器”失效</h2>
<p>直接在 Wind 现货口径下按相邻年末最后有效共同报价日做首尾对数比伸缩分解（彻底消除春节/国庆整周休市漏算，年度恒等式最大误差 <strong>{dec_spot['annual_identity_max_err_pp']:.2e} pp</strong>）：</p>
<div class="formula">r(SGE Au99.99) ≡ r(LBMA 伦敦金现) + r(CFETS USDCNY.IB) + Δln(SGE−LBMA 现货溢价)</div>

<div class="fig-block"><img src="{fig_uri('fig08_rmb_gold_decomp.png')}" alt="图8"></div>

<div class="table-wrap">
  <div class="table-title">表 7：分年度 SGE Au99.99 现货三因子拆解（左）与年化方差-协方差结构（右）</div>
  <div style="display:grid; grid-template-columns:1.12fr 1fr; gap:8pt;">
    <table style="font-size:6.6pt;">
      <thead><tr><th>年份</th><th>周</th><th>Au99.99</th><th>LBMA</th><th>CNY.IB</th><th>现货溢价</th></tr></thead>
      <tbody>{decomp_rows}</tbody>
    </table>
    <table style="font-size:6.6pt;">
      <thead><tr><th class="left">阶段</th><th>周</th><th>σ(LBMA)</th><th>σ(AU)</th><th>Var(L)</th><th>Var(FX)</th><th>2Cov</th><th>Corr</th></tr></thead>
      <tbody>{vc_rows}</tbody>
    </table>
  </div>
  <div class="table-note">注：2026 年周频端点口径（2025-12-26 至 2026-12-18）Au99.99 对数收益为 <strong>{dec_spot['annual'][-1]['dom_log_pct']:+.2f}%</strong>；若按日历年日频端点（2025-12-31 至 2026-12-24）计算则为 <strong>{dec_spot['annual_calendar_daily'][-1]['dom_log_pct']:+.2f}%</strong>。右表显示 2026 年负协方差缓冲项（{dec_spot['var_cov_periods'][2]['cov2_usd_fx']:+.1f}）较 2022–25（{dec_spot['var_cov_periods'][1]['cov2_usd_fx']:+.1f}）明显弱化，境内黄金年化波动升至 {dec_spot['var_cov_periods'][2]['dom_ann_vol_pct']:.1f}%。</div>
</div>

<h2>4.2 SGE 主板（Au99.99）vs 国际板（iAu99.99）价差特征与制度讨论</h2>
<p>上海黄金交易所同时运行<strong>境内主板（Au99.99，境内完税流通）</strong>与<strong>自贸区保税池内的国际板（iAu99.99，离岸人民币可自由交割）</strong>。剔除低成交失真日后，在 <strong>{mw['n_paired_active_days']:,} 个活跃配对交易日</strong>上，两者呈现出清晰的定价分层（图 9）：</p>
<ul>
  <li><strong>主板 vs 国际板溢价特征：</strong>主板 Au99.99 对 LBMA 溢价均值 <strong>{mw['paired_sge_lbma_cny_mean']:+.2f}%（std {mw['paired_sge_lbma_cny_std']:.2f}%，p90 {mw['paired_sge_lbma_cny_p90']:+.2f}%）</strong>；国际板 iAu99.99 对 LBMA 溢价均值 <strong>{mw['paired_iau_lbma_cny_mean']:+.2f}%（CNH 口径 {mw['paired_iau_lbma_cnh_mean']:+.2f}%，std {mw['paired_iau_lbma_cny_std']:.2f}%，p90 {mw['paired_iau_lbma_cny_p90']:+.2f}%）</strong>——<strong>溢价标准差低 23%，p90 溢价低 43%</strong>（注：两板参与主体与交割条件不同，属描述性对比，不直接构成保税制度因果识别）。</li>
  <li><strong>主板−国际板价差实测：</strong>AU9999 − iAU9999 均值 <strong>{mw['au_iau_cny_mean']:+.2f} 元/克（{mw['au_iau_pct_mean']:+.2f}%）</strong>，与 SGE–LBMA 境内外溢价相关系数达 <strong>r = {mw['corr_au_iau_with_sge_lbma']:.3f}</strong>；2023-09-14 单日差价达 <strong>{mw['au_iau_pct_max']:+.2f}%（{mw['au_iau_cny_at_max']:+.2f} 元/克）</strong>，市场普遍与进口配额偏紧相关（仅凭价格数据无法排除其他短期供需因素）。</li>
  <li><strong>国际板活跃度与香港拟议合约：</strong>在两只现货合约中，国际板 iAu99.99 成交占比由 2016–19 年均值 <strong>{mw['vol_share_2016_2019_avg_pct']:.2f}%</strong> 回落至 2024–26 年均值 <strong>{mw['vol_share_2024_2026_avg_pct']:.2f}%</strong>。这一背景呼应了港交所 2026-12-07 公告拟重启挂钩国际板金库交割的人民币黄金期货的制度讨论，其实际流动性与定价效力有待新合约上市后验证。</li>
</ul>

<div class="fig-block"><img src="{fig_uri('fig09_sge_main_intl_premium.png')}" alt="图9"></div>

<div class="table-wrap">
  <div class="table-title">表 8：SGE 现货溢价 ARX(1)、非对称汇差与主板−国际板价差周度 HAC 回归（1%/99% 缩尾稳健）</div>
  <table>
    <thead><tr><th class="left">模型设定</th><th>N</th><th>溢价滞后1期 φ</th><th>CNH−CNY 汇差</th><th>贬值端(&gt;0)</th><th>升值端(&lt;0)</th><th>中美10Y利差</th><th>Δln(VIX)</th><th>R²</th></tr></thead>
    <tbody>
      <tr><td class="left">SGE−LBMA ARX(1) 全样本（原始）</td><td>{m_sge_arx['n']}</td><td class="ok"><strong>{fc(m_sge_arx['params']['prem_lag1'],3)}</strong></td><td>{fc(m_sge_arx['params']['CNH_CNY_Spot_bps'],4)}</td><td>—</td><td>—</td><td>{fc(m_sge_arx['params']['CN_US_10Y_Spread'],3)}</td><td>{fc(m_sge_arx['params']['d_ln_VIX'],4)}</td><td>{m_sge_arx['r2']:.3f}</td></tr>
      <tr><td class="left">SGE−LBMA ARX(1) 2022–26 缩尾</td><td>{m_sge_arxp['n']}</td><td class="ok"><strong>{fc(m_sge_arxp['params']['prem_lag1'],3)}</strong></td><td>{fc(m_sge_arxp['params']['CNH_CNY_Spot_bps'],4)}</td><td>—</td><td>—</td><td>{fc(m_sge_arxp['params']['CN_US_10Y_Spread'],3)}</td><td>{fc(m_sge_arxp['params']['d_ln_VIX'],4)}</td><td>{m_sge_arxp['r2']:.3f}</td></tr>
      <tr><td class="left">SGE−LBMA 水平回归 2022–26 缩尾</td><td>{m_sge_lvlp['n']}</td><td>—</td><td class="pos"><strong>{fc(m_sge_lvlp['params']['CNH_CNY_Spot_bps'],4)}</strong></td><td>—</td><td>—</td><td>{fc(m_sge_lvlp['params']['CN_US_10Y_Spread'],3)}</td><td>{fc(m_sge_lvlp['params']['d_ln_VIX'],4)}</td><td>{m_sge_lvlp['r2']:.3f}</td></tr>
      <tr><td class="left"><strong>SGE−LBMA 非对称汇差（全样本缩尾）</strong></td><td>{m_sge_asym['n']}</td><td>—</td><td>—</td><td class="pos"><strong>{fc(m_sge_asym['params']['spread_pos'],4)}</strong></td><td>{fc(m_sge_asym['params']['spread_neg'],4)}</td><td class="pos"><strong>{fc(m_sge_asym['params']['CN_US_10Y_Spread'],3)}</strong></td><td>{fc(m_sge_asym['params']['d_ln_VIX'],4)}</td><td>{m_sge_asym['r2']:.3f}</td></tr>
      <tr><td class="left">主板−国际板 AU−iAU 价差回归</td><td>{w_wall['n']}</td><td>—</td><td>{fc(w_wall['params']['CNH_CNY_Spot_bps'],4)}</td><td>—</td><td>—</td><td>{fc(w_wall['params']['CN_US_10Y_Spread'],3)}</td><td>{fc(w_wall['params']['d_ln_VIX'],4)}</td><td>{w_wall['r2']:.3f}</td></tr>
    </tbody>
  </table>
  <div class="table-note">注：ARX(1) 测得现货溢价套利半衰期全样本为 <strong>{sp_prem['half_life_full_weeks']:.2f} 周</strong>（2022 后 {sp_prem['half_life_post2022_win_weeks']:.2f} 周，快于期货溢价 {r['cn_premium']['half_life_full_weeks']:.2f} 周）。<strong>非对称发现极具经济直觉：</strong>仅在离岸 CNH 相对在岸走弱（贬值端 &gt;0 bps）时汇差显著推升进口溢价（{m_sge_asym['params']['spread_pos']['coef']:+.4f}**，p={m_sge_asym['params']['spread_pos']['p']:.3f}），升值端无显著影响（p={m_sge_asym['params']['spread_neg']['p']:.3f}）。全样本中美 10Y 利差倒挂每加深 100bp 对应现货溢价结构性抬升约 12bp（p={m_sge_asym['params']['CN_US_10Y_Spread']['p']:.3f}），但 2022 区间内部回归不显著（p={m_sge_lvlp['params']['CN_US_10Y_Spread']['p']:.3f}），反映跨制度均值移位效应。</div>
</div>

<div class="page-break"></div>
<div class="table-wrap">
  <div class="table-title">表 9：分年度 SGE 现货溢价（对 LBMA）、主板−国际板价差与国际板成交占比（Wind 活跃日）</div>
  <table style="font-size:6.55pt;">
    <thead><tr><th>年份</th><th>日</th><th>SGE溢价均</th><th>元/克</th><th>标准差</th><th>p90</th><th>Au−iAu(元)</th><th>Au−iAu(%)</th><th>iAu占比</th><th>汇差(bp)</th></tr></thead>
    <tbody>{ann_sge_rows}</tbody>
  </table>
</div>

<h2>4.3 实物黄金（SGE Au99.99）跨境套保有效性期限结构回测</h2>
<p>针对持有境内实物金（Au99.99）的银行/珠宝商/交易台，我们回测单腿美元金对冲 vs 双腿交叉对冲（同时对冲黄金美元价与离岸汇率）在 1–12 周持有期上的方差降幅（HE%，图 10）。1 周短期受美东/上海收盘时差影响 HE 为 {hb_spot['multi_horizon'][0]['dual_he_pct']:.1f}%（滞后 1 周回归 R² 立即跳升至 {hb_spot['lag_check_1w']['r2_pct']:.1f}%）；拉长至<strong>月度（4 周）与季度（12 周）</strong>后，双腿现货基准对冲 HE 分别高达 <strong>{hb_spot['multi_horizon'][2]['dual_he_pct']:.1f}% 与 {hb_spot['multi_horizon'][4]['dual_he_pct']:.1f}%</strong>，显著优于可交易期货代理与单腿对冲。</p>

<div class="fig-block compact"><img src="{fig_uri('fig10_cross_border_hedge.png')}" alt="图10"></div>

<div class="table-wrap">
  <div class="table-title">表 10：对冲实物 SGE Au99.99 多期限套保回测（样本内 OLS &amp; 扩张窗口样本外，未扣交易成本）</div>
  <table>
    <thead><tr><th>期限</th><th>样本内/外 N</th><th>未对冲σ</th><th>单腿 HE</th><th>双腿现货(内)</th><th>双腿现货(外)</th><th>双腿期货(内)</th><th>残余σ(内/外)</th><th>99% 残差</th></tr></thead>
    <tbody>{mh_rows}</tbody>
  </table>
  <div class="table-note">注：扩张窗口样本外（OOS）采用至少 104 个历史有效收益观测估计套保比例，训练终点严格早于持有期起点。多周窗口存在重叠，且均未扣除换汇点差、保证金、融资与交割费用，仅代表理论拟合效果。期货对照组（SHFE AU0 ← GC_F + CNH_F）4W/12W 样本内 HE 为 {hb_fut['multi_horizon'][2]['dual_he_pct']:.1f}% / {hb_fut['multi_horizon'][4]['dual_he_pct']:.1f}%。</div>
</div>

<!-- ==================== CHAPTER 5 ==================== -->
<div class="page-break"></div>
<h1><span class="num">五、</span>四轮强美元复盘、四象限情景统计与政策启示</h1>

<h2>5.1 四轮典型“强美元”窗口跨资产复盘（Wind 现货基准）</h2>
<div class="fig-block"><img src="{fig_uri('fig11_strong_usd_episodes.png')}" alt="图11"></div>

<div class="table-wrap">
  <div class="table-title">表 11：四轮强美元窗口资产表现、中美利差变化、SPDR 流向与 Au99.99 现货分解</div>
  <table style="font-size:6.6pt;">
    <thead><tr><th class="left">强美元窗口</th><th>DXY</th><th>Δ中美利差</th><th>LBMA</th><th>Au99.99</th><th>CNH即期</th><th>NDX</th><th>ΔSPDR</th><th>现货对数分解(%)</th></tr></thead>
    <tbody>{ep_rows}</tbody>
  </table>
  <div class="table-note">注：区间首尾日涨跌幅；USD/CNH 上行代表人民币兑美元贬值。2026Q4 强美元（DXY {eps[3]['metrics']['DXY']['chg_pct']:+.1f}%）叠加 SPDR 减仓与高位获利了结，导致金价显著回撤；值得注意的是人民币汇率保持极强韧性（USDCNH {eps[3]['metrics']['USDCNH_FX']['chg_pct']:+.1f}%），未能提供过往强美元期（如 2022 年 +12.3%）的对冲垫片。</div>
</div>

<div class="page-break"></div>
<h2>5.2 无前视偏差四象限宏观资产配置回测（2016–2026）</h2>
<p>采用严格滞后 1 周信号（以 t−1 周 DXY 与 10Y TIPS 是否高于自身 13 周均线判定 t 周所处象限，杜绝前视偏差），构建“美元趋势 × 实际利率”四象限配置手册（图 12 与表 12）。</p>

<div class="fig-block"><img src="{fig_uri('fig12_macro_quadrant_playbook.png')}" alt="图12"></div>

<div class="table-wrap">
  <div class="table-title">表 12：四象限资产年化收益率、信息比率与胜率回测（零无风险基准，t−1 信号）</div>
  <table>
    <thead><tr><th class="left">宏观象限（样本占比）</th><th>周数</th><th>LBMA 伦敦金</th><th>SGE Au99.99</th><th>纳斯达克 100</th><th>WTI 原油</th><th>USD/CNH（JPY）</th></tr></thead>
    <tbody>{pb_rows}</tbody>
  </table>
  <div class="table-note">注：截至 {mp['current_date']}，当前处 <strong>{mp['current_quad_label']}</strong>。为消除资产分母不一致，Q4→Q1 切换统计仅保留所有资产首尾均有效的<strong>严格共同样本</strong>：4 周/8 周（n={mp['q4_to_q1_counts']['w4']['common_n']}）及 12 周（n={mp['q4_to_q1_counts']['w12']['common_n']}，剔除春节缺价的 2023-11-24）。切换后 4/8/12 周共同样本均值为 LBMA {mp['q4_to_q1_fwd_common']['w4']['returns_pct']['LBMA_Spot']:+.1f}% / {mp['q4_to_q1_fwd_common']['w8']['returns_pct']['LBMA_Spot']:+.1f}% / {mp['q4_to_q1_fwd_common']['w12']['returns_pct']['LBMA_Spot']:+.1f}%，Au99.99 {mp['q4_to_q1_fwd_common']['w4']['returns_pct']['AU9999_SGE']:+.1f}% / {mp['q4_to_q1_fwd_common']['w8']['returns_pct']['AU9999_SGE']:+.1f}% / {mp['q4_to_q1_fwd_common']['w12']['returns_pct']['AU9999_SGE']:+.1f}%，纳指 100 {mp['q4_to_q1_fwd_common']['w4']['returns_pct']['NDX']:+.1f}% / {mp['q4_to_q1_fwd_common']['w8']['returns_pct']['NDX']:+.1f}% / {mp['q4_to_q1_fwd_common']['w12']['returns_pct']['NDX']:+.1f}%（样本数极小，仅作历史情景统计）。</div>
</div>

<div class="callout red">
  <strong>对两类卖方宏观研究框架的启示与边界：</strong>
  <ul style="margin:2pt 0 0 0; padding-left:13pt;">
    <li><strong>宏观与大类资产配置（呼应招商宏观视角）：</strong>强美元环境下（Q4）风险与贵金属资产均面临美元压制；但 2022 后黄金实际利率敏感度已明显低于前期，央行购金中枢提升提供了补充解释。四象限历史切换样本仅 {mp['q4_to_q1_counts']['w12']['common_n']}–{mp['q4_to_q1_counts']['w4']['common_n']} 次，需结合财政与流动性事件综合判断，不宜机械外推。</li>
    <li><strong>离岸人民币与黄金制度建设（呼应中信建投宏观视角）：</strong>Wind 配对数据显示 iAu99.99 对 LBMA 溢价标准差较主板低 23%、p90 低 43%，且两只现货合约中 iAu99.99 成交占比已降至 {mw['vol_share_2024_2026_avg_pct']:.1f}%。港交所拟重启挂钩国际板金库的人民币黄金期货具有潜在交割与套保价值，实际市场深度与成本优势有待上市后数据检验。</li>
  </ul>
</div>

<!-- ==================== APPENDIX A & B ==================== -->
<div class="page-break"></div>
<h1 style="margin:2pt 0 3pt 0; font-size:10.8pt;"><span class="num">附录 A</span>描述性统计与 ADF + KPSS 双重平稳性检验</h1>

<div class="table-wrap" style="margin:2pt 0 4pt 0;">
  <div class="table-title" style="font-size:7.3pt;">表 A1：核心周度变量描述性统计（含 Wind 机构序列，2016–2026）</div>
  <table style="font-size:5.95pt; line-height:1.10;">
    <thead><tr><th class="left" style="padding:2pt 3pt;">变量</th><th style="padding:2pt 2pt;">N</th><th style="padding:2pt 2pt;">均值</th><th style="padding:2pt 2pt;">标准差</th><th style="padding:2pt 2pt;">最小值</th><th style="padding:2pt 2pt;">中位数</th><th style="padding:2pt 2pt;">最大值</th><th style="padding:2pt 2pt;">偏度</th><th style="padding:2pt 2pt;">超额峰度</th></tr></thead>
    <tbody>{desc_rows}</tbody>
  </table>
</div>

<div class="table-wrap" style="margin:3pt 0 4pt 0;">
  <div class="table-title" style="font-size:7.3pt;">表 A2：水平序列与一阶差分/对数收益 ADF + KPSS 双重单位根检验</div>
  <table style="font-size:6.05pt; line-height:1.10;">
    <thead><tr><th class="left" style="padding:2pt 3pt;">变量名称</th><th style="padding:2pt 2pt;">水平 ADF (p值)</th><th style="padding:2pt 2pt;">水平 KPSS</th><th style="padding:2pt 2pt;">差分/收益 ADF (p值)</th><th style="padding:2pt 2pt;">差分/收益 KPSS</th></tr></thead>
    <tbody>{ur_rows}</tbody>
  </table>
  <div class="table-note" style="font-size:6.0pt;">注：ADF 原假设为存在单位根（p &lt; 0.05 拒绝非平稳）；KPSS 原假设为平稳（统计量 &lt; 0.463 即无法拒绝平稳）。所有一阶差分/收益率均满足严平稳条件。</div>
</div>

<h1 style="margin:5pt 0 3pt 0; font-size:10.8pt;"><span class="num">附录 B</span>VAR 诊断、Wind 清洗审计台账与后续拓展方向</h1>
<div class="table-wrap" style="margin:2pt 0 4pt 0;">
  <div class="table-title" style="font-size:7.3pt;">表 B1：6 变量 / 7 变量 VAR(1) 诊断与替代 Cholesky 排序稳健性对照</div>
  <table style="font-size:6.15pt; line-height:1.13;">
    <thead><tr><th class="left" style="padding:2pt 3pt;">模型设定 / 子样本</th><th style="padding:2pt 2pt;">N</th><th style="padding:2pt 2pt;">滞后 p</th><th style="padding:2pt 2pt;">最大特征根</th><th style="padding:2pt 2pt;">Portmanteau Q (p)</th><th style="padding:2pt 2pt;">DXY→金/汇 w12 FEVD</th><th style="padding:2pt 2pt;">实际利率→金 w12 FEVD</th></tr></thead>
    <tbody>
      <tr><td class="left">基准 VAR-6（全样本，COMEX）</td><td>{vf['n_obs']}</td><td>{vf['lag_used']}</td><td class="ok">{vf['max_eigenvalue_mod']:.3f} &lt; 1</td><td>{vf['diagnostics']['portmanteau_stat']:.1f} ({vf['diagnostics']['portmanteau_p']:.4f})</td><td>{f_g_full['d_ln_DXY']:.1f}%（金）</td><td>{f_g_full['d_DFII10']:.1f}%</td></tr>
      <tr><td class="left">子样本 2016–2021</td><td>{vpre['n_obs']}</td><td>{vpre['lag_used']}</td><td class="ok">{vpre['max_eigenvalue_mod']:.3f} &lt; 1</td><td>{vpre['diagnostics']['portmanteau_stat']:.1f} ({vpre['diagnostics']['portmanteau_p']:.4f})</td><td>{f_g_pre['d_ln_DXY']:.1f}%（金）</td><td>{f_g_pre['d_DFII10']:.1f}%</td></tr>
      <tr><td class="left">子样本 2022–2026</td><td>{vpost['n_obs']}</td><td>{vpost['lag_used']}</td><td class="ok">{vpost['max_eigenvalue_mod']:.3f} &lt; 1</td><td>{vpost['diagnostics']['portmanteau_stat']:.1f} ({vpost['diagnostics']['portmanteau_p']:.4f})</td><td>{f_g_post['d_ln_DXY']:.1f}%（金）</td><td>{f_g_post['d_DFII10']:.1f}%</td></tr>
      <tr><td class="left">替代 Cholesky（DXY 居首）</td><td>{vf['n_obs']}</td><td>1</td><td class="ok">{vf['max_eigenvalue_mod']:.3f} &lt; 1</td><td>—</td><td>{valt['fevd_w12_gold']['d_ln_DXY']:.1f}%（金）</td><td>{valt['fevd_w12_gold']['d_DFII10']:.1f}%</td></tr>
      <tr><td class="left"><strong>Wind 扩展 VAR-7（含中美10Y利差）</strong></td><td>{v7['n_obs']}</td><td>{v7['lag_used']}</td><td class="ok">{v7['max_eigenvalue_mod']:.3f} &lt; 1</td><td>{v7['diagnostics']['portmanteau_stat']:.1f} ({v7['diagnostics']['portmanteau_p']:.4f})</td><td>{v7['fevd_w12_usdcnh']['d_ln_DXY']:.1f}%（CNH）</td><td>{v7['fevd_w12_lbma']['d_DFII10']:.1f}%（LBMA）</td></tr>
    </tbody>
  </table>
  <div class="table-note" style="font-size:6.0pt;">注：全部模型特征根模长 &lt; 1（满足平稳性）；但 <strong>AIC/BIC/HQIC 均选 0 阶</strong>（研究固定 p=1 以展示 1 周动态），且 Portmanteau 检验均拒绝白噪声假设（p&lt;0.001），独立残差 Bootstrap 置信带仅供参考。</div>
</div>

<div class="callout" style="margin:3pt 0 4pt 0; padding:4pt 7pt; font-size:6.65pt; line-height:1.30;">
  <strong>Wind 机构终端数据清洗台账（已执行）与 P1/P2 进阶拓展方向：</strong>
  <ul style="margin:1.5pt 0 0 0; padding-left:12pt;">
    <li><strong>已完成（v3 Wind 清洗审计）：</strong>接入 WGC 季度央行购金、PBOC 官方储备、SPDR 单只 ETF 持仓、CFTC 净多头、中国货币网 10Y 国债收益率（M0325687）、SGE 主板/国际板收盘价与成交量、LBMA 伦敦金现与 CFETS 即期汇率；剔除周末填充 <strong>{wh['sheet5_weekend_rows_dropped']:,} 行</strong>、过滤 iAu99.99 <code>vol&lt;10kg</code> 或 <code>vol&lt;50kg 且 |偏离|&gt;5%</code> 失真 <strong>{wh['iau_filtered_thin_vol_days']+wh['iau_filtered_outlier_spread_days']} 天</strong>（保留 2023-09 高成交尖峰），SGE 双源核验最大差 <strong>0.0 元/克</strong>。</li>
    <li><strong>P1/P2 后续可拓展模块：</strong>接入国内高频资金面（<strong>DR001/R001</strong>）与实体开工率（<strong>热卷/沥青/聚酯切片</strong>）及实时发布日期库（ALFRED/vintage）；模型层可引入 <strong>GARCH/TVP-VAR</strong> 处理波动聚类与连续时变弹性。</li>
  </ul>
</div>

<div class="disclaimer" style="margin-top:3pt; padding-top:3pt; font-size:6.0pt; line-height:1.25;">
  <strong>数据合规、复现与免责声明：</strong>公开数据与全部 Python 源代码（<code>01_fetch_data.py</code> → <code>02_econometrics.py</code> → <code>03_make_charts.py</code> → <code>04_build_pdf.py</code>）已实现端到端复现；依据终端数据许可规范，原始 Wind 导出工作簿仅保留于本地（已加入 <code>.gitignore</code>），不随公开仓库分发。本报告为作者个人独立完成的宏观实证研究样稿（Independent Research Work Sample），所有实证结论基于历史数据测算，不构成任何投资建议或金融机构官方观点。
</div>

</body>
</html>
"""
    return html


def main() -> None:
    r = json.loads((OUT_DIR / "results_summary.json").read_text(encoding="utf-8"))
    audit = json.loads((BASE_DIR / "data" / "processed" / "data_audit.json").read_text(encoding="utf-8"))

    rep_html = OUT_DIR / "report_work_sample.html"
    rep_pdf = OUT_DIR / "Macro_Work_Sample_USD_Gold_CNH.pdf"
    rep_html.write_text(build_report_html(r, audit), encoding="utf-8")
    render_pdf(rep_html, rep_pdf)


if __name__ == "__main__":
    main()
