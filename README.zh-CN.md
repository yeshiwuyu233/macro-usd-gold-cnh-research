<div align="center">

# 强美元、实际利率脱锚与人民币黄金定价

**黄金定价权变迁、中美利差汇率传导及 SGE 主板/国际板价差与跨市场套保实证（2016–2026）**

[English](README.md) · **简体中文**

[![Sample](https://img.shields.io/badge/样本区间-2016--2026-1B365D?style=flat-square)](data/processed/data_audit.json)
[![Series](https://img.shields.io/badge/数据序列-36条多源序列-2A7B88?style=flat-square)](data/processed/data_audit.json)
[![Figures](https://img.shields.io/badge/图表输出-12张_300_DPI-C8962E?style=flat-square)](output/figures)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square)](requirements.txt)
[![License: MIT](https://img.shields.io/badge/License-MIT-64748B?style=flat-square)](LICENSE)

[核心摘要](#核心摘要与关键结果) · [图表预览](#核心图表预览) · [十大模块](#研究架构与十大模块结果总览) · [一键复现](#一键复现)

[在线预览 PDF（13 页）](output/Macro_Work_Sample_USD_Gold_CNH.pdf) · [直接下载（Raw PDF）](https://raw.githubusercontent.com/yeshiwuyu233/macro-usd-gold-cnh-research/main/output/Macro_Work_Sample_USD_Gold_CNH.pdf)

</div>

---

**作者：** 奚晨皓（NYU Stern 量化金融理学硕士在读）  
**样本区间：** `2016-01-01` 至 `2026-12-24`（`2,865` 伦敦金交易日 · `2,668` 上金所 `Au99.99` 交易日 · `573` 周 · `43` 季度 WGC · `131` 月度 PBOC）

## 核心摘要与关键结果

本仓库提供一套端到端可复现的 Python 宏观跨市场实证框架，聚焦两个相互关联的定价问题：**（1）** 2022 年初以来黄金为何与美债实际利率显著脱锚，却仍受强美元周期约束；**（2）** 中美利差倒挂、在岸/离岸汇差摩擦与上金所两板分层如何共同塑造人民币金价收益与跨境套保效率。

| 维度 | 核心实证结果（2016–2026） | 方法与严谨性说明 |
| :--- | :--- | :--- |
| **内生结构断点** | **COMEX（`F = 6.32***`）与 LBMA 现货（`F = 6.32***`）同周锁定 `2022-03-25`** | Sup-F 盲扫（Andrews 2003 修正临界值：`1% = 4.532`、`5% = 3.664`）。峰值日交互项 `ΔDFII10 × Post` 分别为 **`+8.88***`**（COMEX）/ **`+8.44***`**（LBMA）；显著性未校正断点搜索偏差。 |
| **需求结构与定价权切换** | WGC 全球央行季度净购金跃升 **`2.19×`**（`114.2 → 249.6 t/Q`，`p < 0.001`；`2022–2026Q3` 累计 `4,742.2 t`） | `2022–2024` 期间，`SPDR GLD` 减少 `103.1 t`、全球央行净购 `3,217.1 t`、伦敦金现上涨 `45.7%`；周度加入 `SPDR + CFTC` 后 2022–26 LBMA 解释力 `R²` 由 `0.149 → 0.265`（`ΔR² = +0.116`）。属多频率互补证据，非严格因果分解。 |
| **中美 10Y 利差与汇率** | 中国货币网 10Y（`M0325687`）减美债 10Y（`DGS10`）均值由 **`+129.8 bp`** 转为 **`-176.2 bp`**；`2026-12-22` 同日 **`-350.69 bp`** | 周度 `Δln(USD/CNH)` 仍主要由 `Δln(DXY)` 驱动（`β = +0.335`，`t = 13.09***`），周度 `ΔSpread` 不显著（`p = 0.106`）；全样本水平相关 `r = -0.553`。 |
| **人民币金价三因子分解** | `2026` 周频端点 `Au99.99` 为 **`-23.91%`**（`LBMA -21.45%`、`FX -4.46%`、`Prem +2.00%`）；日历年 `2025-12-31 → 2026-12-24` 为 **`-21.59%`** | 相邻年末最后共同有效报价首尾对数比，最大年度恒等误差 **`2.84e-14 pp`**。汇率减震项 `2·Cov(LBMA, FX)` 由 **`-54.8`**（`2022–2025`，`r = -0.422`）收敛至 **`-13.9`**（`2026 YTD`，`r = -0.144`）。 |
| **SGE 主板 vs. 国际板价差** | **`2,085`** 个配对活跃日中，国际板 `iAu99.99` 对 LBMA 溢价标准差较主板低 **`23%`**（`0.92%` vs. `1.19%`），`p90` 低 **`43%`**（`1.15%` vs. `2.02%`） | 成交量过滤后的描述性对比。两板合计现货中 `iAu99.99` 成交占比由 **`7.3%`**（`2016–2019`）降至 **`4.7%`**（`2024–2026`）。主板 ARX(1) 半衰期 `0.81` 周；汇差仅在 CNH 贬值端显著推升溢价（`t = 2.03**`）。 |
| **跨境套保与四象限情景** | 双腿现货（`LBMA + USD/CNH`）扩张窗口样本外理论套保效率由 **`60.0%`**（1W）升至 **`95.1%`**（12W，残余年化波动 `3.40%`，`n = 421`） | 未扣交易/融资成本（12W 样本内 `95.3%`，单腿 `83.5%`）。滞后 1 期无前视偏差信号显示 `2026-12-18` 处于 **Q4 逆风**；严格共同样本 `Q4 → Q1` 12W 均值（`n = 5`）：`NDX +4.67%`、`Au99.99 +2.86%`、`LBMA +1.17%`。 |

---

## 核心图表预览

### 1. 内生结构断点与滚动宏观弹性（`2022-03-25`）
![结构断点与滚动弹性](./output/figures/fig02_structural_break_rolling.png)

### 2. 全球央行购金与欧美 ETF 持仓代理（`SPDR GLD`）背离
![央行购金与SPDR持仓对比](./output/figures/fig03_cb_vs_etf_blackbox.png)

### 3. 中美 10Y 利差倒挂与离岸人民币汇率传导
![中美10Y利差与离岸汇率](./output/figures/fig07_cn_us_spread_fx.png)

### 4. SGE `Au99.99` 现货三因子精确分解与汇率减震项
![人民币黄金三因子分解](./output/figures/fig08_rmb_gold_decomp.png)

### 5. SGE 主板与自贸区国际板溢价特征及成交占比
![上金所主板与国际板价差](./output/figures/fig09_sge_main_intl_premium.png)

### 6. 多期限跨境双腿套保回测（样本内与扩张窗口样本外）
![跨境双腿套保回测](./output/figures/fig10_cross_border_hedge.png)

<details>
<summary><b>展开查看全部 12 张高清图表索引（<code>output/figures/</code>）</b></summary>

- `fig01` — [实际金价与 10Y TIPS 传统公允价值外推对比](./output/figures/fig01_gold_vs_tips_fairvalue.png)
- `fig02` — [Sup-F 内生断点曲线与滚动宏观弹性](./output/figures/fig02_structural_break_rolling.png)
- `fig03` — [WGC 全球央行净购金与 SPDR GLD 资金流背离](./output/figures/fig03_cb_vs_etf_blackbox.png)
- `fig04` — [美联储净流动性（`WALCL − TGA − ON RRP`）与资产表现](./output/figures/fig04_fed_net_liquidity.png)
- `fig05` — [VAR-6 广义脉冲响应（GIRF，400 次 Bootstrap）](./output/figures/fig05_var_girf_comparison.png)
- `fig06` — [VAR-6 预测误差方差分解（2022 前后体制对比）](./output/figures/fig06_var_fevd_regimes.png)
- `fig07` — [中美 10Y 利差倒挂与 USD/CNH 传导机制](./output/figures/fig07_cn_us_spread_fx.png)
- `fig08` — [SGE `Au99.99` / LBMA 现货三因子精确分解](./output/figures/fig08_rmb_gold_decomp.png)
- `fig09` — [SGE 主板 vs. 国际板溢价与成交占比变化](./output/figures/fig09_sge_main_intl_premium.png)
- `fig10` — [多期限双腿跨境套保效率与残余风险（1W–12W）](./output/figures/fig10_cross_border_hedge.png)
- `fig11` — [四轮典型强美元历史阶段横向对比](./output/figures/fig11_strong_usd_episodes.png)
- `fig12` — [无前视偏差“美元 × 实际利率”四象限配置手册](./output/figures/fig12_macro_quadrant_playbook.png)

</details>

---

## 研究架构与十大模块结果总览

| 模块 | 主题 | 计量设计 | 核心结论与局限性说明 |
| :---: | :--- | :--- | :--- |
| **1** | **数据卫生与审计** | 周末去重、双源核验、成交量阈值过滤 | 剔除 Wind Sheet5 周末填充 **`1,146` 行**；SGE EDB vs. WSD 最大绝对差 **`0.0 元/克`**（`2,668` 重叠日）；过滤 `iAu99.99` `vol < 10 kg` 或 `vol < 50 kg 且 \|偏离\| > 5%` 共 `583` 天，保留 `2023-09-14`（`531.34 kg`，`+6.23%`）真实高成交异常样本。 |
| **2** | **内生结构断点检验** | Sup-F 盲扫（`15%` 截断）+ HAC 交互项 | COMEX 与 LBMA 现货均在 **`2022-03-25`** 达到峰值（`F = 6.324***` / `6.315***`；Andrews 2003 1% 临界值 `4.532`）。2016–21 `ΔDFII10` 弹性 `-10.66***`（`R² = 0.501`）在 2024–26 弱化至 `-0.72`（`R² = 0.111`），而 `Δln(DXY)` 仍显著（`-1.02***`）。 |
| **3** | **公允价值外推偏离** | `2016–2021` `DFII10 + ln(DXY)` 对数线性基准外推 | 截至 `2026-12-18`，实际 COMEX `$3,677.9` vs. 外推值 `$725.9`（`+406.7%`）。水平债务相关性受共同上升趋势影响（`EG ADF p = 1.0`），核心检验均基于平稳差分或原生频率。 |
| **3B** | **原生频率需求结构** | 周度 `SPDR+CFTC`、原生季度 WGC（`n = 43`）、月度 PBOC（`n = 131`） | 原生季度面板避免前值填充伪重复（`114.2 → 249.6 t/Q`，`2.19×`）。月度 PBOC 购金与暂停期金价收益差（`+1.43%` vs. `+0.43%`）不显著（`p = 0.410`）。`SPDR` 为单一 ETF 代理，不等同于全球 ETF 总持仓。 |
| **4** | **全球流动性 VAR-6** | `NetLiq, DFII10, DXY, CNH, Gold, NDX`；GIRF（400 次 Bootstrap） | 系统平稳（最大特征根模长 `0.185`）。`ΔDFII10` 对黄金 12W 方差分解贡献由 **`35.9% → 3.7%`**。*局限：*`AIC/BIC/HQIC` 均选 0 阶，研究固定 `p = 1` 刻画 1 周动态；Portmanteau 拒绝白噪声（`p < 0.001`），置信带仅供参考。 |
| **4B** | **中美利差与 VAR-7** | 中国货币网 `M0325687` − `DGS10`（同日与周度面板） | 利差均值由 `+129.8 → -176.2 bp`（同日最新 `-350.69 bp`，`2026-12-22`）。周度 `Δln(USD/CNH)` 仍由 `Δln(DXY)` 主导（`t = 13.09***`），周度 `ΔSpread` 不显著（`p = 0.106`）。VAR-7 同样采用固定 `p = 1`（最大特征根模长 `0.153`）。 |
| **5** | **现货三因子精确分解** | 相邻年末最后共同有效报价首尾对数比 | 彻底消除春节/国庆整周休市漏周（最大年度误差 **`2.84e-14 pp`**）。同时汇报周频端点（`2026: -23.91%`）与日历年（`2026: -21.59%`）；汇率减震项 `2·Cov(LBMA, FX)` 由 `-54.8 → -13.9`。 |
| **6** | **两板价差特征对比** | `2,085` 配对活跃日 + ARX(1) 与非对称汇差模型 | `iAu99.99` 对 LBMA 溢价标准差较主板低 `23%`（`0.92%` vs. `1.19%`），`p90` 低 `43%`（`1.15%` vs. `2.02%`），成交占比由 `7.3%` 降至 `4.7%`。主板 ARX(1) 半衰期 `0.81` 周，汇差仅在贬值端显著（`+0.0014`，`t = 2.03**`）；周度主板−国际板差值 HAC 模型整体不显著（`p = 0.328`）。 |
| **7** | **实物跨境套保回测** | `1W–12W` 样本内 OLS & 扩张窗口样本外（至少 104 样本） | 未扣成本双腿现货（`LBMA + USD/CNH`）样本外理论 HE：`1W 60.0%`（残余波动 `9.45%`）、`4W 87.3%`（`5.17%`）、`8W 92.9%`（`4.01%`）、**`12W 95.1%`**（`3.40%`，`n = 421`；样本内 `95.3%`，单腿 `83.5%`）。`k > 1` 时评价窗口重叠，未计入交易与融资成本。 |
| **8** | **宏观四象限配置手册** | 滞后 1 期 13 周均线（`DXY × DFII10`） | 当前（`2026-12-18`）处 **Q4 逆风（强美元 + 利率上行）**。严格共同样本 `Q4 → Q1` 12W 切换（`n = 5`，剔除 `2023-11-24` 春节缺价）：`NDX +4.67%`、`Au99.99 +2.86%`、`LBMA +1.17%`。切换次数较少，不宜机械外推。 |

---

## 数据体系与代码索引

共整合 **`36` 条** 原始时间序列（`18` 条 FRED + `4` 条 Yahoo Finance + `1` 条上期所 SHFE + `13` 条 Wind EDB/WSD）。依据 Wind 终端数据许可规范，原始 Excel 工作簿与包含 Wind 序列的 CSV 面板已通过 `.gitignore` 排除，不随公开仓库分发；汇总审计信息保留于 [`data/processed/data_audit.json`](./data/processed/data_audit.json)，全部计算输出保留于 [`output/results_summary.json`](./output/results_summary.json)。

| 数据源 | 序列数 | 指标代码 |
| :--- | :---: | :--- |
| **Wind EDB** | 6（+2 核验） | `M0010048`（央行黄金储备）、`S0105520`（SPDR GLD 持仓盎司）、`S0116174`（WGC 全球央行净购金吨）、`S0240434` / `S0240435`（CFTC 管理基金多/空）、`M0325687`（中国货币网 10Y 国债收益率）；交叉核验：`S0035819` / `S0035825` |
| **Wind WSD** | 7（5 价格/汇率 + 2 成交量） | `AU9999.SGE`（主板收盘与成交量）、`IAU9999.SGE`（国际板收盘与成交量）、`SPTAUUSDOZ.IDC`（LBMA 伦敦金现）、`USDCNY.IB`（CFETS 在岸即期）、`USDCNH.FX`（离岸即期） |
| **FRED** | 18 | `DFII10`, `DGS10`, `DGS2`, `T10YIE`, `DFF`, `DTWEXBGS`, `DEXCHUS`, `DEXJPUS`, `DCOILWTICO`, `VIXCLS`, `WALCL`, `WTREGEN`, `RRPONTSYD`, `NFCI`, `BAA10Y`, `GFDEBTN`, `M2SL`, `CPIAUCSL` |
| **Yahoo Finance** | 4 | `GC=F`（COMEX 黄金）、`DX-Y.NYB`（DXY 美元指数）、`CNH=F`（CME USD/CNH 期货）、`^NDX`（纳斯达克 100） |
| **新浪 / 上期所** | 1 | `SHFE AU0`（沪金主力连续合约，作期货稳健性对照） |

---

## 仓库结构

```text
macro-usd-gold-cnh-research/
├── README.md                            # 英文版说明文档
├── README.zh-CN.md                      # 简体中文版说明文档
├── LICENSE                              # MIT 开源协议
├── requirements.txt                     # Python 3.12 依赖清单
├── src/
│   ├── 01_fetch_data.py                 # 多源数据读取、Wind 清洗审计与原生频率面板生成
│   ├── 02_econometrics.py               # Sup-F、HAC OLS、VAR-6/7、GIRF/FEVD、套保与四象限
│   ├── 03_make_charts.py                # 生成 12 张 300 DPI 出版级图表
│   └── 04_build_pdf.py                  # 自动渲染 13 页专题研报 PDF
├── data/
│   └── processed/
│       └── data_audit.json              # 数据覆盖、清洗规则与核验元数据
└── output/
    ├── Macro_Work_Sample_USD_Gold_CNH.pdf  # 13 页完整专题研报 PDF
    ├── results_summary.json             # 全部计量检验与汇总表 JSON 输出
    └── figures/
        ├── fig01_gold_vs_tips_fairvalue.png
        ├── ...
        └── fig12_macro_quadrant_playbook.png
```

---

## 一键复现

```bash
git clone https://github.com/yeshiwuyu233/macro-usd-gold-cnh-research.git
cd macro-usd-gold-cnh-research

python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 将您本地合法导出的 Wind 工作簿放置于：
#   data/wind/wind_macro_gold_fx_2016_2026.xlsx（已加入 .gitignore）
python src/01_fetch_data.py
python src/02_econometrics.py
python src/03_make_charts.py
python src/04_build_pdf.py
```

*注：* `src/04_build_pdf.py` 默认调用 macOS 上的无头 Microsoft Edge（`/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge`）将 HTML 渲染为 PDF；如在 Linux/Windows 或使用 Chrome/Chromium，请修改脚本中的 `EDGE_BIN` 路径。

---

## 合规、局限性与许可说明

- **数据合规：** 本公开仓库不包含任何 Wind 原始 Excel 工作簿或含 Wind 时序的导出 CSV 文件，仅保留聚合统计结果、图表、数据审计元数据与复现源代码。
- **低频对齐说明：** 低频宏观序列（`CPI`、`M2`、`GFDEBTN`、`WGC`、`PBOC`）按观测期向后对齐，未按实时发布日 vintage 滞后调整；仅模块 8 的四象限交易信号严格采用 `t-1` 期滞后信息。
- **免责声明：** 本项目为个人独立完成的学术与研究展示样稿，所有结论均基于历史数据测算，不构成任何投资建议或任何金融机构官方观点。
- **开源协议：** 源代码遵循 [MIT License](LICENSE)。
