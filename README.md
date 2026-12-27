<div align="center">

# Strong USD, Real-Yield Decoupling & RMB Gold Pricing

**Cross-Market Empirical Research on Gold Pricing Regimes, China–US Rate Spreads, SGE Market Segmentation, and Cross-Border Hedging (2016–2026)**

**English** · [简体中文](README.zh-CN.md)

[![Sample](https://img.shields.io/badge/Sample-2016--2026-1B365D?style=flat-square)](data/processed/data_audit.json)
[![Series](https://img.shields.io/badge/Data_Series-36_Multi--Source-2A7B88?style=flat-square)](data/processed/data_audit.json)
[![Figures](https://img.shields.io/badge/Figures-12_×_300_DPI-C8962E?style=flat-square)](output/figures)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square)](requirements.txt)
[![License: MIT](https://img.shields.io/badge/License-MIT-64748B?style=flat-square)](LICENSE)

[Executive Summary](#executive-summary--headline-findings) · [Visual Highlights](#visual-highlights) · [10-Module Architecture](#research-architecture--10-module-results) · [Quick Reproduction](#quick-reproduction)

[Research Report (ZH PDF, 13 pp.)](output/Macro_Work_Sample_USD_Gold_CNH.pdf) · [Direct Download (Raw PDF)](https://raw.githubusercontent.com/yeshiwuyu233/macro-usd-gold-cnh-research/main/output/Macro_Work_Sample_USD_Gold_CNH.pdf)

</div>

---

**Author:** Chenhao Xi (NYU Stern MS in Quantitative Finance)  
**Sample Window:** `2016-01-01` to `2026-12-24` (`2,865` LBMA trading days · `2,668` SGE `Au99.99` days · `573` weekly observations · `43` quarterly WGC observations · `131` monthly PBOC observations)

## Executive Summary & Headline Findings

This repository implements an end-to-end, reproducible Python empirical pipeline examining two linked questions in global macro and precious-metals markets: **(1)** why gold broke from US real yields after early 2022 while remaining sensitive to USD cycles, and **(2)** how China–US rate spreads, onshore–offshore FX friction, and Shanghai Gold Exchange (SGE) market segmentation shape RMB-denominated gold returns and cross-border hedging.

| Dimension | Key Empirical Finding (2016–2026) | Method & Caveat |
| :--- | :--- | :--- |
| **Endogenous Structural Break** | **`2022-03-25`** identified simultaneously in both **COMEX (`F = 6.32***`)** and **LBMA Spot (`F = 6.32***`)** | Sup-F scan (Andrews 2003 corrigendum crit: `1% = 4.532`, `5% = 3.664`). Peak-cutoff interaction `ΔDFII10 × Post` = **`+8.88***`** (COMEX) / **`+8.44***`** (LBMA); p-values unadjusted for break-date search. |
| **Official vs. ETF Demand Shift** | WGC global central bank net purchases rose **`2.19×`** (`114.2 → 249.6 t/Q`, `p < 0.001`; `4,742.2 t` cumulative `2022–2026Q3`) | During `2022–2024`, `SPDR GLD` fell `-103.1 t` while central banks bought `+3,217.1 t` and LBMA Spot rose `+45.7%`. Adding weekly `SPDR + CFTC` lifts post-2022 LBMA `R²` from `0.149 → 0.265` (`ΔR² = +0.116`). Multi-frequency complementary evidence, not causal decomposition. |
| **China–US 10Y Spread & FX** | CFETS 10Y (`M0325687`) minus US 10Y (`DGS10`) inverted from **`+129.8 bp`** (`2016–2021`) to **`-176.2 bp`** (`2022–2026`); exact same-day **`-350.69 bp`** (`2026-12-22`) | Weekly `Δln(USD/CNH)` remains driven by `Δln(DXY)` (`β = +0.335`, `t = 13.09***`), while weekly `ΔSpread` is insignificant (`p = 0.106`). Level correlation `r = -0.553` (full sample). |
| **3-Factor RMB Gold Decomposition** | `2026` weekly-endpoint `Au99.99` = **`-23.91%`** (`LBMA -21.45%`, `FX -4.46%`, `Prem +2.00%`); calendar-year `2025-12-31 → 2026-12-24` = **`-21.59%`** | Exact telescoping log-ratio identity (max annual error **`2.84e-14 pp`**). Currency hedge buffer `2·Cov(LBMA, FX)` weakened from **`-54.8`** (`2022–2025`, `r = -0.422`) to **`-13.9`** (`2026 YTD`, `r = -0.144`). |
| **SGE Mainboard vs. Intl. Board** | Across **`2,085`** paired active days, `iAu99.99` LBMA-premium volatility is **`23%` lower** (`0.92%` vs. `1.19%`) and `p90` tail premium is **`43%` lower** (`1.15%` vs. `2.02%`) | Descriptive comparison post volume-cleaning. `iAu99.99` share of combined Mainboard + Intl. volume fell from **`7.3%`** (`2016–2019`) to **`4.7%`** (`2024–2026`). Mainboard ARX(1) half-life `0.81` weeks; asymmetric sensitivity on CNH depreciation (`t = 2.03**`). |
| **Cross-Border Spot Hedge & Playbook** | Dual-leg (`LBMA + USD/CNH`) expanding-window OOS hedge effectiveness rises from **`60.0%`** (`1W`) to **`95.1%`** (`12W`, resid. vol `3.40%`, `n = 421`) | Pre-cost theoretical HE (in-sample 12W: `95.3%`, vs. single-leg `83.5%`). Lookahead-free `t-1` macro quadrant places `2026-12-18` in **Q4**; strict common-sample `Q4 → Q1` 12W means (`n = 5`): `NDX +4.67%`, `Au99.99 +2.86%`, `LBMA +1.17%`. |

---

## Visual Highlights

### 1. Structural Break in Real-Yield Elasticity (`2022-03-25`)
![Structural break and rolling elasticities](./output/figures/fig02_structural_break_rolling.png)

### 2. Central Bank Accumulation vs. Western ETF Proxy (`SPDR GLD`)
![Central bank purchases vs SPDR ETF](./output/figures/fig03_cb_vs_etf_blackbox.png)

### 3. China–US 10Y Rate Spread & Offshore USD/CNH Transmission
![China-US 10Y spread and USD/CNH](./output/figures/fig07_cn_us_spread_fx.png)

### 4. Exact 3-Factor RMB Gold Spot Decomposition & Variance Buffer
![RMB gold three-factor decomposition](./output/figures/fig08_rmb_gold_decomp.png)

### 5. SGE Mainboard (`Au99.99`) vs. International Board (`iAu99.99`) Premiums
![SGE mainboard vs international board premium](./output/figures/fig09_sge_main_intl_premium.png)

### 6. Cross-Border Dual-Leg Hedge Effectiveness (In-Sample & Out-of-Sample)
![Cross-border dual-leg hedge backtest](./output/figures/fig10_cross_border_hedge.png)

<details>
<summary><b>Browse all 12 generated figures (<code>output/figures/</code>)</b></summary>

- `fig01` — [Gold Price vs. 10Y TIPS Fair-Value Extrapolation](./output/figures/fig01_gold_vs_tips_fairvalue.png)
- `fig02` — [Sup-F Structural Break & Rolling Macro Elasticities](./output/figures/fig02_structural_break_rolling.png)
- `fig03` — [Central Bank Net Purchases vs. SPDR GLD Flows](./output/figures/fig03_cb_vs_etf_blackbox.png)
- `fig04` — [Fed Net Liquidity (`WALCL − TGA − ON RRP`) & Asset Regimes](./output/figures/fig04_fed_net_liquidity.png)
- `fig05` — [VAR-6 Generalized Impulse Responses (GIRF, 400 Bootstrap Draws)](./output/figures/fig05_var_girf_comparison.png)
- `fig06` — [VAR-6 Forecast Error Variance Decomposition (Pre- vs. Post-2022)](./output/figures/fig06_var_fevd_regimes.png)
- `fig07` — [China–US 10Y Spread & USD/CNH Transmission](./output/figures/fig07_cn_us_spread_fx.png)
- `fig08` — [SGE `Au99.99` / LBMA Spot 3-Factor Decomposition](./output/figures/fig08_rmb_gold_decomp.png)
- `fig09` — [SGE Mainboard vs. International Board Premium & Volume Share](./output/figures/fig09_sge_main_intl_premium.png)
- `fig10` — [Multi-Horizon Cross-Border Dual-Leg Hedging (1W–12W)](./output/figures/fig10_cross_border_hedge.png)
- `fig11` — [Four Strong-USD Historical Episodes Comparison](./output/figures/fig11_strong_usd_episodes.png)
- `fig12` — [Lookahead-Free Macro 4-Quadrant Playbook (`USD × Real Yield`)](./output/figures/fig12_macro_quadrant_playbook.png)

</details>

---

## Research Architecture & 10-Module Results

| Module | Topic | Key Econometric Design | Headline Result / Honest Caveat |
| :---: | :--- | :--- | :--- |
| **1** | **Data Hygiene & Panel Audit** | Weekend deduplication, dual-source reconciliation, volume-threshold filtering | `1,146` Wind Sheet5 weekend rows dropped; SGE EDB vs. WSD max abs diff = `0.0 CNY/g` (`2,668` overlap days); `iAu99.99` filter (`vol < 10 kg`, or `vol < 50 kg` & `\|diff\| > 5%`) removes `583` illiquid days while preserving the `2023-09-14` (`531.34 kg`, `+6.23%`) quota-squeeze spike. |
| **2** | **Endogenous Structural Break** | Sup-F scan (`15%` trimming) + HAC interaction regression | COMEX and LBMA Spot both peak at **`2022-03-25`** (`F = 6.324***` / `6.315***`; Andrews 2003 1% crit `4.532`). Pre-2022 `ΔDFII10` elasticity `-10.66***` (`R² = 0.501`) weakened to `-0.72` (`2024–2026`, `R² = 0.111`), while `Δln(DXY)` remained significant (`-1.02***`). |
| **3** | **Fair-Value Extrapolation Gap** | `2016–2021` `DFII10 + ln(DXY)` log-linear baseline extrapolated out-of-sample | As of `2026-12-18`, actual COMEX `$3,677.9` vs. extrapolated `$725.9` (`+406.7%`). Level debt correlations suffer from common trends (`EG ADF p = 1.0`); core inferences rely on stationary differences or native frequencies. |
| **3B** | **Demand Structure (Native Freq.)** | Weekly `SPDR + CFTC`, quarterly WGC (`n = 43`), monthly PBOC (`n = 131`) | Native WGC removes forward-fill pseudo-replication (`114.2 → 249.6 t/Q`, `2.19×`). Monthly PBOC buying vs. pause LBMA return gap (`+1.43%` vs. `+0.43%`) is insignificant (`p = 0.410`). `SPDR` is a single-ETF proxy, not total global ETF holdings. |
| **4** | **Global Liquidity VAR-6** | `NetLiq, DFII10, DXY, CNH, Gold, NDX`; GIRF (`400` bootstrap) | Stable (`max eigenvalue mod = 0.185`). `ΔDFII10` 12W FEVD share in gold fell **`35.9% → 3.7%`**. *Caveat:* `AIC/BIC/HQIC` all select lag `0`; fixed `p = 1` is imposed for 1W dynamics. Portmanteau rejects white noise (`p < 0.001`), so bands are indicative only. |
| **4B** | **China–US 10Y Spread & VAR-7** | CFETS `M0325687` − `DGS10` (exact same-day & weekly panel) | Spread inverted `+129.8 → -176.2 bp` (latest exact same-day `-350.69 bp`, `2026-12-22`). Weekly `Δln(USD/CNH)` is anchored to `Δln(DXY)` (`t = 13.09***`), not weekly `ΔSpread` (`p = 0.106`). Same fixed `p = 1` / Portmanteau caveat applies to VAR-7 (`max eigenvalue mod = 0.153`). |
| **5** | **3-Factor Spot Decomposition** | Exact telescoping year-end log-ratio identity (`Au99.99 / LBMA / USDCNY.IB`) | Zero holiday-week leakage (`max annual err 2.84e-14 pp`). Reports both weekly-endpoint (`2026: -23.91%`) and calendar-daily (`2026: -21.59%`). Variance-covariance currency buffer `2·Cov(LBMA, FX)` weakened `-54.8 → -13.9`. |
| **6** | **SGE Mainboard vs. Intl. Board** | `2,085` paired active days + ARX(1) & asymmetric spread model | `iAu99.99` premium std is `23%` lower (`0.92%` vs. `1.19%`), `p90` `43%` lower (`1.15%` vs. `2.02%`), while volume share fell `7.3% → 4.7%`. Mainboard ARX(1) half-life `0.81` weeks; asymmetric CNH depreciation effect (`+0.0014`, `t = 2.03**`). Weekly Mainboard−Intl. HAC model is insignificant overall (`p = 0.328`). |
| **7** | **Cross-Border Spot Hedging** | `1W–12W` in-sample OLS & expanding-window OOS (`min 104 obs`) | Pre-cost dual-leg (`LBMA + USD/CNH`) OOS HE: `1W 60.0%` (`9.45%` vol), `4W 87.3%` (`5.17%`), `8W 92.9%` (`4.01%`), **`12W 95.1%`** (`3.40%`, `n = 421`; in-sample `95.3%`, single-leg `83.5%`). For `k > 1`, weekly rolling windows overlap (`oos_n` ≠ independent count); transaction/financing costs excluded. |
| **8** | **4-Quadrant Macro Playbook** | Lagged `t-1` 13W moving averages (`DXY × DFII10`) | Current regime (`2026-12-18`): **Q4 (Strong USD + Rising Real Yields)**. Strict common-sample `Q4 → Q1` 12W exits (`n = 5`, excluding `2023-11-24` missing Spring Festival endpoint): `NDX +4.67%`, `Au99.99 +2.86%`, `LBMA +1.17%`. Small transition sample — avoid mechanical extrapolation. |

---

## Data Architecture & Ticker Dictionary

Total raw series integrated: **`36`** (`18` FRED + `4` Yahoo Finance + `1` Sina SHFE + `13` Wind EDB/WSD). Per Wind licensing rules, raw Excel workbooks and merged CSV panels containing Wind series are excluded from this repository via `.gitignore`. Aggregate audit metadata is preserved in [`data/processed/data_audit.json`](./data/processed/data_audit.json) and computed results in [`output/results_summary.json`](./output/results_summary.json).

| Source | Count | Tickers / Identifiers |
| :--- | :---: | :--- |
| **Wind EDB** | 6 (+2 X-check) | `M0010048` (PBOC gold reserves), `S0105520` (SPDR GLD oz), `S0116174` (WGC global CB net purchases t), `S0240434` / `S0240435` (CFTC Managed Money Long/Short), `M0325687` (CFETS / ChinaMoney 10Y CGB yield); cross-check `S0035819` / `S0035825` |
| **Wind WSD** | 7 (5 price/FX + 2 vol) | `AU9999.SGE` (Mainboard close & vol), `IAU9999.SGE` (Intl. Board close & vol), `SPTAUUSDOZ.IDC` (LBMA Spot Gold), `USDCNY.IB` (CFETS onshore spot), `USDCNH.FX` (offshore spot) |
| **FRED** | 18 | `DFII10`, `DGS10`, `DGS2`, `T10YIE`, `DFF`, `DTWEXBGS`, `DEXCHUS`, `DEXJPUS`, `DCOILWTICO`, `VIXCLS`, `WALCL`, `WTREGEN`, `RRPONTSYD`, `NFCI`, `BAA10Y`, `GFDEBTN`, `M2SL`, `CPIAUCSL` |
| **Yahoo Finance** | 4 | `GC=F` (COMEX Gold), `DX-Y.NYB` (DXY), `CNH=F` (CME USD/CNH futures), `^NDX` (Nasdaq 100) |
| **Sina / SHFE** | 1 | `SHFE AU0` (Shanghai Gold Futures continuous active contract, robustness benchmark) |

---

## Repository Structure

```text
macro-usd-gold-cnh-research/
├── README.md                            # English project documentation
├── README.zh-CN.md                      # Simplified Chinese documentation
├── LICENSE                              # MIT License
├── requirements.txt                     # Pinned Python 3.12 dependencies
├── src/
│   ├── 01_fetch_data.py                 # Multi-source ingestion, Wind hygiene & native-freq panels
│   ├── 02_econometrics.py               # Sup-F, HAC OLS, VAR-6/7, GIRF/FEVD, hedging & playbook
│   ├── 03_make_charts.py                # 12 publication-grade 300-DPI Matplotlib figures
│   └── 04_build_pdf.py                  # Automated HTML-to-PDF 13-page research report builder
├── data/
│   └── processed/
│       └── data_audit.json              # Data hygiene, coverage & ticker audit metadata
└── output/
    ├── Macro_Work_Sample_USD_Gold_CNH.pdf  # 13-page research report (Chinese)
    ├── results_summary.json             # Complete JSON output of all tests & tables
    └── figures/
        ├── fig01_gold_vs_tips_fairvalue.png
        ├── ...
        └── fig12_macro_quadrant_playbook.png
```

---

## Quick Reproduction

```bash
git clone https://github.com/yeshiwuyu233/macro-usd-gold-cnh-research.git
cd macro-usd-gold-cnh-research

python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Place your licensed Wind workbook export at:
#   data/wind/wind_macro_gold_fx_2016_2026.xlsx  (gitignored)
python src/01_fetch_data.py
python src/02_econometrics.py
python src/03_make_charts.py
python src/04_build_pdf.py
```

*Note:* `src/04_build_pdf.py` invokes Microsoft Edge in headless mode (`/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge`) to render `output/Macro_Work_Sample_USD_Gold_CNH.pdf`. Adjust `EDGE_BIN` if running on Linux/Windows or with Chrome/Chromium.

---

## Compliance, Limitations & License

- **Data Licensing:** No raw Wind Excel workbooks or redistributed Wind time-series CSVs are committed to this repository. Only aggregate empirical statistics, charts, audit metadata, and reproducible code are published.
- **Vintage Alignment:** Low-frequency macroeconomic series (`CPI`, `M2`, `GFDEBTN`, `WGC`, `PBOC`) are aligned forward by observation period without real-time release-lag vintage adjustment. Only the Module 8 four-quadrant signal enforces strict `t-1` lag discipline.
- **Disclaimer:** This project is an independent empirical research showcase for academic and analytical exchange only. Nothing herein constitutes investment advice or an official view of any financial institution.
- **License:** Source code is released under the [MIT License](LICENSE).
