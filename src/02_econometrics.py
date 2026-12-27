"""
02_econometrics.py  (v3 - Wind Institutional Authority Edition, 10 econometric modules)
Runs full empirical suite on the 2016-2026 weekly, daily, native quarterly & monthly panels:
  1. Descriptive statistics & ADF + KPSS dual stationarity tests (incl. Wind series)
  2. Endogenous structural break test (Quandt-Andrews Sup-F & Chow test), HAC interaction,
     3-regime HAC regressions, + Wind LBMA Spot robustness check
  3. TIPS-implied fair value decoupling gap & fiscal debt / net liquidity attribution
  3B. Complementary evidence on official purchases and investor positioning:
     - Weekly Western financial flows (SPDR ETF + CFTC Managed Money Net Long) ΔR² attribution
     - 2016–21 / 2022–24 / 2025–26 ETF vs Central Bank structural divergence breakdown
     - Native quarterly WGC Global CB Net Purchases step-up test & quarterly regression (NO ffill!)
     - Native monthly PBOC buying vs pause regime test on LBMA returns & SGE premium
  4. 6-variable global liquidity VAR + Pesaran-Shin (1998) GIRF (400-draw bootstrap) + Alt Cholesky
  4B. China-US 10Y yield spread & FX transmission (Wind CN10Y - DGS10):
     - Weekly HAC regression of USDCNH.FX & CNH-CNY spot spread
     - 7-variable VAR robustness check incorporating d_CN_US_10Y
  5. Exact RMB gold 3-factor log-return & var-cov decomposition (Spot AU9999/LBMA + Futures SHFE/COMEX)
  6. SGE Spot-LBMA premium deep model + "One-Wall" Mainboard vs International Board (AU9999 - iAU9999):
     - ARX(1) arbitrage half-life, asymmetric CNH-CNY spot spread, CN-US 10Y spread, winsorized HAC
     - Bonded-zone quota-wall spread (AU9999 vs iAU9999) & iAU9999 volume share
  7. Cross-border RMB gold hedge effectiveness backtest (Spot AU9999 w/ LBMA+USDCNH & GC_F+CNH_F + Futures SHFE)
  8. Strong-USD episodes (enriched w/ Wind spot, CN-US 10Y, SPDR) & t-1 Four-Quadrant Macro Playbook

Outputs:
  - data/processed/supf_curve.csv
  - data/processed/fair_value_gap.csv
  - data/processed/rolling_metrics.csv
  - output/results_summary.json
"""

from __future__ import annotations

import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.stattools import jarque_bera
from statsmodels.tsa.api import VAR
from statsmodels.tsa.stattools import adfuller, kpss

warnings.filterwarnings("ignore")

BASE_DIR = Path(__file__).resolve().parent.parent
PROC_DIR = BASE_DIR / "data" / "processed"
OUT_DIR = BASE_DIR / "output"
OUT_DIR.mkdir(parents=True, exist_ok=True)

RNG = np.random.default_rng(20261226)


def dual_unit_root(series: pd.Series, name: str) -> dict:
    s = series.dropna()
    adf_res = adfuller(s, autolag="AIC")
    try:
        kpss_res = kpss(s, regression="c", nlags="auto")
        k_stat, k_p = float(kpss_res[0]), float(kpss_res[1])
    except Exception:
        k_stat, k_p = np.nan, np.nan
    return {
        "variable": name,
        "n": int(len(s)),
        "adf_stat": round(float(adf_res[0]), 3),
        "adf_p": round(float(adf_res[1]), 4),
        "adf_lags": int(adf_res[2]),
        "adf_stationary_5pct": bool(adf_res[1] < 0.05),
        "kpss_stat": round(k_stat, 3) if np.isfinite(k_stat) else None,
        "kpss_p": round(k_p, 4) if np.isfinite(k_p) else None,
        "kpss_stationary_5pct": bool(k_p > 0.05) if np.isfinite(k_p) else None,
    }


def extract_ols_hac(y: pd.Series, X: pd.DataFrame, maxlags: int = 4, label: str = "") -> dict:
    df = pd.concat([y, X], axis=1).dropna()
    yv = df.iloc[:, 0]
    Xv = sm.add_constant(df.iloc[:, 1:])
    model = sm.OLS(yv, Xv).fit(cov_type="HAC", cov_kwds={"maxlags": maxlags})
    params = {}
    for col in Xv.columns:
        p = float(model.pvalues[col])
        params[col] = {
            "coef": round(float(model.params[col]), 4),
            "se": round(float(model.bse[col]), 4),
            "t": round(float(model.tvalues[col]), 3),
            "p": round(p, 6),
            "stars": "***" if p < 0.01 else "**" if p < 0.05 else "*" if p < 0.10 else "",
        }
    return {
        "label": label,
        "n": int(model.nobs),
        "start": str(df.index.min().date()),
        "end": str(df.index.max().date()),
        "r2": round(float(model.rsquared), 4),
        "adj_r2": round(float(model.rsquared_adj), 4),
        "f_stat": round(float(model.fvalue), 3) if model.fvalue is not None else None,
        "f_pvalue": round(float(model.f_pvalue), 6) if model.f_pvalue is not None else None,
        "params": params,
    }


def compute_girf_from_res(res, horizon: int = 12) -> np.ndarray:
    ma = res.ma_rep(horizon)
    sigma = np.asarray(res.sigma_u, dtype=float)
    sd = np.sqrt(np.maximum(np.diag(sigma), 1e-16))
    girf = np.zeros_like(ma)
    for h in range(horizon + 1):
        girf[h] = (ma[h] @ sigma) / sd[None, :]
    return girf


def bootstrap_cum_girf(sub: pd.DataFrame, p: int, horizon: int = 12, n_boot: int = 400) -> dict:
    cols = list(sub.columns)
    k = len(cols)
    base_res = VAR(sub).fit(p)
    point_g = compute_girf_from_res(base_res, horizon)
    point_cum = np.cumsum(point_g, axis=0)

    arr = sub.to_numpy(dtype=float)
    resid = base_res.resid.to_numpy(dtype=float)
    T_eff = resid.shape[0]
    intercept = base_res.intercept if base_res.intercept is not None else np.zeros(k)
    coefs = base_res.coefs

    boots = np.empty((n_boot, horizon + 1, k, k), dtype=float)
    valid = 0
    attempts = 0
    while valid < n_boot and attempts < n_boot * 2:
        attempts += 1
        idx = RNG.integers(0, T_eff, size=T_eff)
        sim = np.zeros_like(arr)
        sim[:p] = arr[:p]
        for t in range(p, len(arr)):
            y_hat = intercept.copy()
            for lag in range(1, p + 1):
                y_hat += coefs[lag - 1] @ sim[t - lag]
            sim[t] = y_hat + resid[idx[t - p]]
        try:
            b_res = VAR(sim).fit(p)
            if np.max(np.abs(1.0 / b_res.roots)) >= 0.995:
                continue
            bg = compute_girf_from_res(b_res, horizon)
            boots[valid] = np.cumsum(bg, axis=0)
            valid += 1
        except Exception:
            continue

    boots = boots[:valid]
    lo = np.quantile(boots, 0.025, axis=0)
    hi = np.quantile(boots, 0.975, axis=0)

    out = {}
    for j, imp in enumerate(cols):
        out[imp] = {}
        for i, resp in enumerate(cols):
            out[imp][resp] = {
                "mean": [round(float(x), 5) for x in point_cum[:, i, j]],
                "lower95": [round(float(x), 5) for x in lo[:, i, j]],
                "upper95": [round(float(x), 5) for x in hi[:, i, j]],
                "w0": round(float(point_cum[0, i, j]), 4),
                "w4": round(float(point_cum[4, i, j]), 4),
                "w12": round(float(point_cum[12, i, j]), 4),
            }
    return {
        "n_boot_valid": int(valid),
        "cum_girf": out,
        "shock_1sd": {cols[j]: round(float(np.sqrt(base_res.sigma_u.iloc[j, j])), 5) for j in range(k)},
    }


def run_var_suite(
    df: pd.DataFrame,
    cols: list[str],
    label: str,
    maxlags_sel: int = 8,
    fixed_p: int | None = None,
    horizon: int = 12,
    n_boot: int = 400,
) -> dict:
    sub = df[cols].dropna().copy()
    model = VAR(sub)
    sel = model.select_order(maxlags=maxlags_sel)
    aic_p = int(sel.aic) if sel.aic is not None else 1
    bic_p = int(sel.bic) if sel.bic is not None else 1
    hqic_p = int(sel.hqic) if sel.hqic is not None else 1
    p = fixed_p if fixed_p is not None else max(1, min(aic_p, 4))
    res = model.fit(p)

    inv_roots_mod = np.abs(1.0 / res.roots) if len(res.roots) > 0 else np.array([0.0])
    max_eig = float(inv_roots_mod.max())

    girf_pack = bootstrap_cum_girf(sub, p=p, horizon=horizon, n_boot=n_boot)

    fevd = res.fevd(horizon)
    fevd_dict = {}
    for resp_i, resp_name in enumerate(cols):
        fevd_dict[resp_name] = {}
        for h_idx in [0, 3, 7, horizon - 1]:
            if h_idx < horizon:
                fevd_dict[resp_name][f"w{h_idx + 1}"] = {
                    imp_name: round(float(fevd.decomp[resp_i, h_idx, imp_i]) * 100.0, 2)
                    for imp_i, imp_name in enumerate(cols)
                }

    irf = res.irf(horizon)
    cum_chol = irf.orth_cum_effects
    chol_dict = {}
    for j, imp in enumerate(cols):
        chol_dict[imp] = {}
        for i, resp in enumerate(cols):
            chol_dict[imp][resp] = {
                "w0": round(float(cum_chol[0, i, j]), 4),
                "w4": round(float(cum_chol[4, i, j]), 4),
                "w12": round(float(cum_chol[12, i, j]), 4),
            }

    granger = {}
    for caused in cols:
        granger[caused] = {}
        for causing in cols:
            if caused == causing:
                continue
            gt = res.test_causality(caused, [causing], kind="f")
            granger[caused][causing] = {
                "f_stat": round(float(gt.test_statistic), 3),
                "pvalue": round(float(gt.pvalue), 6),
                "sig_5pct": bool(gt.pvalue < 0.05),
                "sig_10pct": bool(gt.pvalue < 0.10),
            }

    white = res.test_whiteness(nlags=min(12, max(4, p + 6)))
    norm = res.test_normality()
    lag_note = f"AIC/BIC/HQIC 分别选择 {aic_p}/{bic_p}/{hqic_p} 阶。"
    if p == 1:
        lag_note += "为刻画 1 周动态传导，研究设定 p=1（固定或最低阶数）。"
    else:
        lag_note += f"实际使用 p={p}。"
    white_p = float(white.pvalue)
    lag_note += "Portmanteau " + ("p<0.001" if white_p < .001 else f"p={white_p:.4g}") + "。"
    if white_p < .05:
        lag_note += ("拒绝残差无自相关假设。波动聚类可能影响检验，需另检验平方残差，"
                     "不能仅据此确认波动聚类。独立残差重抽样置信带仅供参考。")
    return {
        "label": label,
        "vars_order": cols,
        "n_obs": int(res.nobs),
        "start": str(sub.index.min().date()),
        "end": str(sub.index.max().date()),
        "lag_selection": {"AIC": aic_p, "BIC": bic_p, "HQIC": hqic_p},
        "lag_used": int(p),
        "lag_selection_note": lag_note,
        "is_stable": bool(max_eig < 1.0),
        "max_eigenvalue_mod": round(max_eig, 4),
        "diagnostics": {
            "portmanteau_lags": int(getattr(white, "lags", getattr(white, "nlags", 12))),
            "portmanteau_stat": round(float(white.test_statistic), 2),
            "portmanteau_p": white_p,
            "normality_jb_stat": round(float(norm.test_statistic), 2),
            "normality_jb_p": round(float(norm.pvalue), 6),
        },
        "shock_1sd": girf_pack["shock_1sd"],
        "n_boot_valid": girf_pack["n_boot_valid"],
        "girf_cum": girf_pack["cum_girf"],
        "cholesky_cum_key": chol_dict,
        "fevd_pct": fevd_dict,
        "granger": granger,
    }


def chow_test_at(df: pd.DataFrame, y_col: str, x_cols: list[str], split_idx: int) -> tuple[float, float]:
    y = df[y_col].to_numpy(dtype=float)
    X = np.column_stack([np.ones(len(df)), df[x_cols].to_numpy(dtype=float)])
    n, k = X.shape
    b_full, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    rss_full = float(np.sum((y - X @ b_full) ** 2))
    X1, y1 = X[:split_idx], y[:split_idx]
    X2, y2 = X[split_idx:], y[split_idx:]
    b1, _, _, _ = np.linalg.lstsq(X1, y1, rcond=None)
    b2, _, _, _ = np.linalg.lstsq(X2, y2, rcond=None)
    rss1 = float(np.sum((y1 - X1 @ b1) ** 2))
    rss2 = float(np.sum((y2 - X2 @ b2) ** 2))
    denom = rss1 + rss2
    if denom <= 0:
        return 0.0, 1.0
    f_stat = ((rss_full - denom) / k) / (denom / (n - 2 * k))
    p_val = float(1.0 - stats.f.cdf(f_stat, k, n - 2 * k))
    return float(f_stat), p_val


def annual_log_decomp(prices: pd.DataFrame, *, weekly_endpoints: bool = False) -> list[dict]:
    # Preserve unrounded contributions so consumers can check the identity.
    annual = []
    base = prices.iloc[0]
    # A Dec 31 quote can belong to the first W-FRI bin of the following year.
    # Assign the bin's year while recording the actual paired quotation date.
    years = prices.index.to_period("W-FRI").end_time.year if weekly_endpoints else prices.index.year
    for year, group in prices.groupby(years):
        end = group.iloc[-1]
        if annual and annual[-1]["year"] != year - 1:
            raise ValueError(f"Missing previous year-end for {year}")
        dom, usd, fx = (100.0 * np.log(end / base)).tolist()
        premium = 100.0 * np.log((end.dom / (end.usd * end.fx)) /
                                  (base.dom / (base.usd * base.fx)))
        error = abs(dom - (usd + fx + premium))
        if not error < 1e-12:
            raise ArithmeticError(f"Annual identity failed for {year}: {error} pp")
        annual.append({
            "year": int(year), "start_date": str(base.name.date()), "end_date": str(end.name.date()),
            "dom_start": float(base.dom), "dom_end": float(end.dom),
            "dom_log_pct": dom, "usd_log_pct": usd, "fx_log_pct": fx,
            "prem_log_pct": float(premium), "identity_error_pp": float(error),
            "shfe_log_pct": dom, "comex_log_pct": usd, "fx_cny_log_pct": fx,
        })
        base = end
    return annual


def run_three_factor_decomp(weekly: pd.DataFrame, r_dom: str, r_usd: str, r_fx: str,
                            r_prem: str, label: str, *, daily: pd.DataFrame,
                            price_cols: list[str]) -> dict:
    dec = weekly[[r_dom, r_usd, r_fx, r_prem]].dropna().copy()
    prices = daily[price_cols].dropna()
    prices.columns = ["dom", "usd", "fx"]
    prices = prices.loc[(prices > 0).all(axis=1)]
    # Pair first, then select each completed week's last common date. Retain
    # the actual observation date rather than assigning a synthetic Friday.
    eligible = prices.loc[:weekly.index[-1]]
    week_ends = eligible.groupby(pd.Grouper(freq="W-FRI")).tail(1)
    annual_decomp = annual_log_decomp(week_ends, weekly_endpoints=True)
    for row in annual_decomp:
        row["n_weeks"] = int((dec.index.year == row["year"]).sum())
    var_cov_periods = []
    for lbl, s_dt, e_dt in [
        ("2016–2021", "2016-01-01", "2021-12-31"),
        ("2022–2025", "2022-01-01", "2025-12-31"),
        ("2026 YTD", "2026-01-01", "2026-12-24"),
    ]:
        grp = dec.loc[s_dt:e_dt]
        cmat = grp[[r_usd, r_fx, r_prem]].cov() * 52.0
        v_d = float(grp[r_dom].var() * 52.0)
        v_u = float(cmat.loc[r_usd, r_usd])
        v_f = float(cmat.loc[r_fx, r_fx])
        v_p = float(cmat.loc[r_prem, r_prem])
        cov_uf = float(2.0 * cmat.loc[r_usd, r_fx])
        cov_other = float(2.0 * (cmat.loc[r_usd, r_prem] + cmat.loc[r_fx, r_prem]))
        corr_uf = float(grp[[r_usd, r_fx]].corr().iloc[0, 1])
        var_cov_periods.append({
            "period": lbl,
            "n_weeks": int(len(grp)),
            "dom_ann_vol_pct": round(np.sqrt(v_d), 2),
            "usd_ann_vol_pct": round(np.sqrt(v_u), 2),
            "shfe_ann_vol_pct": round(np.sqrt(v_d), 2),
            "comex_ann_vol_pct": round(np.sqrt(v_u), 2),
            "var_dom": round(v_d, 2),
            "var_shfe": round(v_d, 2),
            "var_usd": round(v_u, 2),
            "var_comex": round(v_u, 2),
            "var_fx": round(v_f, 2),
            "var_prem": round(v_p, 2),
            "cov2_usd_fx": round(cov_uf, 2),
            "cov2_comex_fx": round(cov_uf, 2),
            "cov2_other": round(cov_other, 2),
            "corr_usd_fx": round(corr_uf, 3),
            "corr_comex_fx": round(corr_uf, 3),
        })
    max_err = float((dec[r_dom] - (dec[r_usd] + dec[r_fx] + dec[r_prem])).abs().max())
    return {
        "label": label,
        "identity_max_err_pp": max_err,
        "annual": annual_decomp,
        "annual_identity_max_err_pp": max(row["identity_error_pp"] for row in annual_decomp),
        "annual_calendar_daily": annual_log_decomp(prices),
        "annual_note": ("annual 取已完成周内最后同日有效价格，首年从首个有效周末起算，"
                        "其后以前一年最后有效周末为基期。annual_calendar_daily 按真实日历年共同有效日另计。"
                        "两者均用首尾对数比，含跨假期变动。"),
        "var_cov_note": ("n_weeks 与 var_cov_periods 沿用各序列周内最后报价的一周差分，"
                         "整周休市及缺前周价格的收益剔除，不将多周变动当单周收益。"),
        "var_cov_periods": var_cov_periods,
    }


def expanding_hedge_oos(sk: pd.DataFrame, k: int, min_train: int = 104) -> dict:
    # sk is indexed by return END. Use calendar offsets before dropping any
    # missing weeks from the training window. No intercept is tradable.
    values = sk[["dom", "usd", "fx"]].to_numpy()
    X = np.column_stack([np.ones(len(sk)), values[:, 1:]])
    starts = sk.index - pd.Timedelta(weeks=k)
    stops = sk.index.searchsorted(starts, side="left")
    valid = np.flatnonzero(stops >= min_train)
    hedged = []
    for i in valid:
        stop = stops[i]
        _, h1, h2 = np.linalg.lstsq(X[:stop], values[:stop, 0], rcond=None)[0]
        dom, usd, fx = values[i]
        hedged.append(dom - h1 * usd - h2 * fx)
    result = {"oos_n": len(hedged), "oos_he_pct": None, "oos_resid_ann_vol": None}
    if len(hedged) >= 2:
        v = np.var(hedged, ddof=1)
        ref = np.var(values[valid, 0], ddof=1)
        result.update({
            "oos_he_pct": round(float(100 * (1 - v / ref)), 2) if ref > 0 else None,
            "oos_resid_ann_vol": round(float(np.sqrt(v * 52 / k)), 2),
            "oos_first_start": str(starts[valid[0]].date()),
            "oos_last_end": str(sk.index[valid[-1]].date()),
        })
    return result


def run_hedge_suite(weekly: pd.DataFrame, dom_col: str, usd_col: str, fx_col: str, label: str) -> dict:
    hd = pd.DataFrame({
        "dom": np.log(weekly[dom_col]).diff() * 100.0,
        "usd": np.log(weekly[usd_col]).diff() * 100.0,
        "fx": np.log(weekly[fx_col]).diff() * 100.0,
    }).dropna()

    def stats_pack(ret: pd.Series, ref_var: float) -> dict:
        v = float(ret.var())
        q01_v = float(ret.quantile(0.01))
        es99 = float(ret[ret <= q01_v].mean()) if (ret <= q01_v).any() else q01_v
        return {
            "ann_vol_pct": round(float(np.sqrt(v * 52.0)), 2),
            "he_pct": round((1.0 - v / ref_var) * 100.0, 2) if ref_var > 0 else 0.0,
            "var99_wk_pct": round(q01_v, 2),
            "es99_wk_pct": round(es99, 2),
        }

    out: dict = {"label": label, "dom_col": dom_col, "usd_col": usd_col, "fx_col": fx_col}
    for key, lbl, s_dt, e_dt in [
        ("full", "全样本 2016–2026", "2016-01-01", "2026-12-24"),
        ("post2022", "2022–2026", "2022-01-01", "2026-12-24"),
        ("y2026", "2026 极端波动期", "2026-01-01", "2026-12-24"),
    ]:
        sub = hd.loc[s_dt:e_dt]
        r_un = sub["dom"]
        m1 = sm.OLS(r_un, sm.add_constant(sub["usd"])).fit()
        h1_only = float(m1.params["usd"])
        r_s1 = r_un - h1_only * sub["usd"]

        m2 = sm.OLS(r_un, sm.add_constant(sub[["usd", "fx"]])).fit()
        h1_2 = float(m2.params["usd"])
        h2_2 = float(m2.params["fx"])
        r_s2 = r_un - h1_2 * sub["usd"] - h2_2 * sub["fx"]
        r_s2_naive = r_un - sub["usd"] - sub["fx"]
        ref_v = float(r_un.var())
        out[key] = {
            "label": lbl,
            "n_weeks": int(len(sub)),
            "h1_single": round(h1_only, 3),
            "h1_dual": round(h1_2, 3),
            "h2_dual": round(h2_2, 3),
            "unhedged": stats_pack(r_un, ref_v),
            "single_comex_ols": stats_pack(r_s1, ref_v),
            "dual_comex_cnh_ols": stats_pack(r_s2, ref_v),
            "dual_comex_cnh_1to1": stats_pack(r_s2_naive, ref_v),
        }

    out["oos_note"] = ("双腿扩张窗口 OLS，至少 104 个已结束的 k 周收益，训练终点严格早于持有期起点。"
                       "逐周滚动评价，k>1 时评价窗口重叠，oos_n 非独立样本数。"
                       "HE=100×(1−套保收益方差/同期未套保收益方差)，仅使用斜率，"
                       "残余波动按 √(52/k) 年化，未扣交易及融资成本。")
    horizon_he = []
    for k in [1, 2, 4, 8, 12]:
        sk = pd.DataFrame({
            "dom": np.log(weekly[dom_col]).diff(k) * 100.0,
            "usd": np.log(weekly[usd_col]).diff(k) * 100.0,
            "fx": np.log(weekly[fx_col]).diff(k) * 100.0,
        }).dropna()
        mk1 = sm.OLS(sk["dom"], sm.add_constant(sk["usd"])).fit()
        mk2 = sm.OLS(sk["dom"], sm.add_constant(sk[["usd", "fx"]])).fit()
        horizon_he.append({
            "horizon_weeks": k,
            **expanding_hedge_oos(sk, k),
            "n": int(len(sk)),
            "single_he_pct": round(float(mk1.rsquared * 100.0), 2),
            "dual_he_pct": round(float(mk2.rsquared * 100.0), 2),
            "h1_dual": round(float(mk2.params["usd"]), 3),
            "h2_dual": round(float(mk2.params["fx"]), 3),
            "unhedged_ann_vol": round(float(sk["dom"].std() * np.sqrt(52.0 / k)), 2),
            "dual_resid_ann_vol": round(float(mk2.resid.std() * np.sqrt(52.0 / k)), 2),
            "dual_var99_pct": round(float(mk2.resid.quantile(0.01)), 2),
        })
    out["multi_horizon"] = horizon_he

    s1_lag = pd.DataFrame({
        "dom": np.log(weekly[dom_col]).diff(1) * 100.0,
        "g0": np.log(weekly[usd_col]).diff(1) * 100.0,
        "g1": np.log(weekly[usd_col]).diff(1).shift(1) * 100.0,
        "fx0": np.log(weekly[fx_col]).diff(1) * 100.0,
        "fx1": np.log(weekly[fx_col]).diff(1).shift(1) * 100.0,
    }).dropna()
    mlag = sm.OLS(s1_lag["dom"], sm.add_constant(s1_lag[["g0", "g1", "fx0", "fx1"]])).fit()
    out["lag_check_1w"] = {
        "r2_pct": round(float(mlag.rsquared * 100.0), 2),
        "g0": round(float(mlag.params["g0"]), 3),
        "g1": round(float(mlag.params["g1"]), 3),
        "cnh0": round(float(mlag.params["fx0"]), 3),
        "cnh1": round(float(mlag.params["fx1"]), 3),
    }
    return out


def main() -> None:
    daily = pd.read_csv(PROC_DIR / "daily_panel.csv", index_col="date", parse_dates=True)
    weekly = pd.read_csv(PROC_DIR / "weekly_panel.csv", index_col="date", parse_dates=True)
    q_panel = pd.read_csv(PROC_DIR / "quarterly_gold_panel.csv", index_col="date", parse_dates=True)
    m_panel = pd.read_csv(PROC_DIR / "monthly_pboc_panel.csv", index_col="date", parse_dates=True)
    audit = json.loads((PROC_DIR / "data_audit.json").read_text(encoding="utf-8"))

    results: dict = {
        "version": "v3_wind_institutional",
        "meta": {
            "weekly_start": str(weekly.index.min().date()),
            "weekly_end": str(weekly.index.max().date()),
            "weekly_total": int(len(weekly)),
            "daily_trading_days_gold": int(daily["GC_F"].notna().sum()),
            "daily_trading_days_lbma": int(daily["LBMA_Spot"].notna().sum()),
            "daily_trading_days_au9999": int(daily["AU9999_SGE"].notna().sum()),
            "daily_rows_all_calendar": int(len(daily)),
            "quarterly_wgc_n": int(q_panel["WGC_CB_Net_t"].notna().sum()),
            "monthly_pboc_n": int(m_panel["PBOC_Gold_t"].notna().sum()),
        },
    }

    # --- Headline Market Snapshot (Public + Wind Institutional) ---
    pboc_s = m_panel["PBOC_Gold_t"].dropna()
    pboc_2022_base = float(pboc_s.loc["2021-12-01":"2021-12-31"].iloc[-1])
    wgc_2022_cum = float(q_panel.loc["2022-01-01":, "WGC_CB_Net_t"].dropna().sum())
    spdr_s = daily["SPDR_Gold_t"].dropna()
    cftc_s = weekly["CFTC_MM_Net"].dropna()
    cn10_s = daily["CN10Y"].dropna()
    cn_us_bps_s = daily["CN_US_10Y_bps"].dropna()
    exact_bps = daily["CN_US_10Y_Spread_exact"].dropna() * 100.0
    iau_s = daily["IAU9999_SGE_Clean"].dropna()

    results["headline"] = {
        "gold_start_usd": round(float(daily["GC_F"].dropna().iloc[0]), 2),
        "gold_end_usd": round(float(daily["GC_F"].dropna().iloc[-1]), 2),
        "gold_end_date": str(daily["GC_F"].dropna().index[-1].date()),
        "gold_max_usd": round(float(daily["GC_F"].dropna().max()), 2),
        "gold_max_date": str(daily["GC_F"].dropna().idxmax().date()),
        "lbma_start_usd": round(float(daily["LBMA_Spot"].dropna().iloc[0]), 2),
        "lbma_end_usd": round(float(daily["LBMA_Spot"].dropna().iloc[-1]), 2),
        "lbma_end_date": str(daily["LBMA_Spot"].dropna().index[-1].date()),
        "lbma_max_usd": round(float(daily["LBMA_Spot"].dropna().max()), 2),
        "lbma_max_date": str(daily["LBMA_Spot"].dropna().idxmax().date()),
        "shfe_end_cny_g": round(float(daily["SHFE_AU0"].dropna().iloc[-1]), 2),
        "au9999_end_cny_g": round(float(daily["AU9999_SGE"].dropna().iloc[-1]), 2),
        "iau9999_end_cny_g": round(float(iau_s.iloc[-1]), 2),
        "dxy_end": round(float(daily["DXY"].dropna().iloc[-1]), 2),
        "dfii10_end": round(float(daily["DFII10"].dropna().iloc[-1]), 2),
        "dfii10_end_date": str(daily["DFII10"].dropna().index[-1].date()),
        "dgs10_end": round(float(daily["DGS10"].dropna().iloc[-1]), 2),
        "cn10y_end": round(float(cn10_s.iloc[-1]), 4),
        "cn10y_end_date": str(cn10_s.index[-1].date()),
        "cn_us_10y_exact_bps_end": round(float(exact_bps.iloc[-1]), 2),
        "cn_us_10y_exact_end_date": str(exact_bps.index[-1].date()),
        "cn_us_10y_spread_bps_end": round(float(cn_us_bps_s.iloc[-1]), 0),
        "cn_us_10y_spread_bps_min": round(float(cn_us_bps_s.min()), 0),
        "cn_us_10y_spread_bps_min_date": str(cn_us_bps_s.idxmin().date()),
        "cnh_end": round(float(daily["CNH_F"].dropna().iloc[-1]), 4),
        "cny_end": round(float(daily["DEXCHUS"].dropna().iloc[-1]), 4),
        "usdcny_ib_end": round(float(daily["USDCNY_IB"].dropna().iloc[-1]), 4),
        "usdcnh_fx_end": round(float(daily["USDCNH_FX"].dropna().iloc[-1]), 4),
        "jpy_end": round(float(daily["DEXJPUS"].dropna().iloc[-1]), 2),
        "ndx_end": round(float(daily["NDX"].dropna().iloc[-1]), 2),
        "wti_end": round(float(daily["WTI"].dropna().iloc[-1]), 2),
        "net_liq_end_t": round(float(weekly["Fed_Net_Liq_T"].dropna().iloc[-1]), 2),
        "net_liq_peak_t": round(float(weekly["Fed_Net_Liq_T"].max()), 2),
        "net_liq_peak_date": str(weekly["Fed_Net_Liq_T"].idxmax().date()),
        "fed_debt_start_t": round(float(weekly["Fed_Debt_T"].dropna().iloc[0]), 2),
        "fed_debt_end_t": round(float(weekly["Fed_Debt_T"].dropna().iloc[-1]), 2),
        "baa10y_end": round(float(weekly["BAA10Y"].dropna().iloc[-1]), 2),
        "nfci_end": round(float(weekly["NFCI"].dropna().iloc[-1]), 3),
        "us_cpi_yoy_end": round(float(weekly["US_CPI_YoY"].dropna().iloc[-1]), 2),
        "pboc_gold_start_t": round(float(pboc_s.iloc[0]), 1),
        "pboc_gold_end_t": round(float(pboc_s.iloc[-1]), 1),
        "pboc_gold_end_date": str(pboc_s.index[-1].date()),
        "pboc_gold_2022_add_t": round(float(pboc_s.iloc[-1] - pboc_2022_base), 1),
        "spdr_start_t": round(float(spdr_s.iloc[0]), 1),
        "spdr_end_t": round(float(spdr_s.iloc[-1]), 1),
        "spdr_end_date": str(spdr_s.index[-1].date()),
        "wgc_cb_2022_2026_cum_t": round(wgc_2022_cum, 1),
        "wgc_cb_last_q_t": round(float(q_panel["WGC_CB_Net_t"].dropna().iloc[-1]), 1),
        "wgc_cb_last_q_date": str(q_panel["WGC_CB_Net_t"].dropna().index[-1].date()),
        "cftc_mm_net_end": int(round(float(cftc_s.iloc[-1]))),
        "cftc_mm_net_end_date": str(cftc_s.index[-1].date()),
    }

    # --- MODULE 1: Descriptive Statistics & Dual Unit-Root Tests (ADF + KPSS) ---
    print("=== Module 1: Descriptive Stats & ADF+KPSS (v3 Wind) ===")
    desc_cols = [
        "d_ln_Gold", "d_ln_LBMA", "d_ln_AU9999", "d_ln_SHFE",
        "d_DFII10", "d_CN_US_10Y", "d_ln_DXY", "d_ln_USDCNH_FX", "d_ln_CNH", "d_ln_NDX",
        "d_ln_NetLiq", "d_BAA10Y", "d_SPDR_t", "d_CFTC_MM_Net_k",
        "SGE_LBMA_Prem_Pct", "AU_vs_IAU_Pct", "CNH_CNY_Spot_bps", "CN_Premium_Pct",
    ]
    desc_stats = {}
    for c in desc_cols:
        s = weekly[c].dropna()
        jb_s, jb_p = jarque_bera(s)[:2]
        desc_stats[c] = {
            "n": int(len(s)),
            "mean": round(float(s.mean()), 3),
            "std": round(float(s.std()), 3),
            "min": round(float(s.min()), 2),
            "p50": round(float(s.median()), 3),
            "max": round(float(s.max()), 2),
            "skew": round(float(s.skew()), 3),
            "kurt": round(float(s.kurtosis()), 2),
            "jb_stat": round(float(jb_s), 1),
            "jb_p": round(float(jb_p), 6),
        }
    results["descriptive_stats"] = desc_stats

    ur_pairs = [
        ("GC_F", "d_ln_Gold"),
        ("LBMA_Spot", "d_ln_LBMA"),
        ("AU9999_SGE", "d_ln_AU9999"),
        ("DFII10", "d_DFII10"),
        ("CN_US_10Y_Spread", "d_CN_US_10Y"),
        ("DXY", "d_ln_DXY"),
        ("USDCNH_FX", "d_ln_USDCNH_FX"),
        ("NDX", "d_ln_NDX"),
        ("Fed_Net_Liq_B", "d_ln_NetLiq"),
        ("SPDR_Gold_t", "d_SPDR_t"),
        ("CFTC_MM_Net_k", "d_CFTC_MM_Net_k"),
        ("SGE_LBMA_Prem_Pct", "d_SGE_LBMA_Prem_Pct"),
        ("AU_vs_IAU_Pct", "d_AU_vs_IAU_Pct"),
        ("CNH_CNY_Spot_bps", "d_CNH_CNY_Spot_bps"),
    ]
    ur_levels = [dual_unit_root(weekly[lv], lv) for lv, _ in ur_pairs]
    ur_diffs = [dual_unit_root(weekly[dfv], dfv) for _, dfv in ur_pairs]
    results["unit_root_levels"] = ur_levels
    results["unit_root_diffs"] = ur_diffs

    # --- MODULE 2: Structural Break (Sup-F & Chow) + Interaction + 3-Regime HAC ---
    print("\n=== Module 2: Structural Break (Sup-F / Chow) & Regime HAC ===")
    reg_x = ["d_DFII10", "d_ln_DXY", "d_T10YIE", "d_ln_VIX"]
    brk_df = weekly[["d_ln_Gold"] + reg_x].dropna().copy()
    n_brk = len(brk_df)
    trim = int(np.floor(0.15 * n_brk))
    supf_rows = []
    for i in range(trim, n_brk - trim):
        f_val, p_val = chow_test_at(brk_df, "d_ln_Gold", reg_x, i)
        supf_rows.append({"date": str(brk_df.index[i].date()), "f_stat": round(f_val, 4), "chow_p": round(p_val, 8)})
    supf_df = pd.DataFrame(supf_rows)
    supf_df.to_csv(PROC_DIR / "supf_curve.csv", index=False)
    peak_row = supf_df.loc[supf_df["f_stat"].idxmax()]
    idx_2022 = int(np.searchsorted(brk_df.index, pd.Timestamp("2022-03-01")))
    f_2022, p_2022 = chow_test_at(brk_df, "d_ln_Gold", reg_x, idx_2022)

    def interaction_at(frame: pd.DataFrame, target: str, cutoff: str) -> dict:
        df = frame.copy()
        df["post2022"] = (df.index >= pd.Timestamp(cutoff)).astype(float)
        for col in ["d_DFII10", "d_ln_DXY"]:
            df[col + "_x_post"] = df[col] * df["post2022"]
        cols = ["post2022", "d_DFII10", "d_DFII10_x_post", "d_ln_DXY",
                "d_ln_DXY_x_post", "d_T10YIE", "d_ln_VIX"]
        model = extract_ols_hac(df[target], df[cols], maxlags=4, label=f"{target} 交互项 HAC ≥ {cutoff}")
        model["cutoff_date"] = cutoff
        return model

    inter_ols = interaction_at(brk_df, "d_ln_Gold", "2022-03-01")

    # Wind LBMA Spot robustness check for structural break
    brk_lbma = weekly[["d_ln_LBMA"] + reg_x].dropna().copy()
    n_lb = len(brk_lbma)
    trim_lb = int(np.floor(0.15 * n_lb))
    lb_supf = [(str(brk_lbma.index[i].date()), chow_test_at(brk_lbma, "d_ln_LBMA", reg_x, i)[0]) for i in range(trim_lb, n_lb - trim_lb)]
    lb_pk_dt, lb_pk_f = max(lb_supf, key=lambda x: x[1])
    lbma_inter = interaction_at(brk_lbma, "d_ln_LBMA", "2022-03-01")
    print(f"  COMEX Sup-F peak: {peak_row['date']}, F={peak_row['f_stat']:.3f} | LBMA Sup-F peak: {lb_pk_dt}, F={lb_pk_f:.3f}")
    print(f"  LBMA d_DFII10_x_post = {lbma_inter['params']['d_DFII10_x_post']}")

    regimes = [
        ("full_sample", "全样本 (2016–2026)", "2016-01-01", "2026-12-24"),
        ("r1_2016_2021", "低利率传统锚定期 (2016–2021)", "2016-01-01", "2021-12-31"),
        ("r2_2022_2023", "激进加息重构期 (2022–2023)", "2022-01-01", "2023-12-31"),
        ("r3_2024_2026", "高利率与强美元新常态 (2024–2026)", "2024-01-01", "2026-12-24"),
        ("post_2022", "脱锚后合期 (2022–2026)", "2022-01-01", "2026-12-24"),
    ]
    ols_regimes, std_regimes, corrs = {}, {}, {}
    for key, label, s_dt, e_dt in regimes:
        sub = weekly.loc[s_dt:e_dt]
        ols_regimes[key] = extract_ols_hac(sub["d_ln_Gold"], sub[reg_x], maxlags=4, label=label)
        sz = sub[["d_ln_Gold"] + reg_x].dropna()
        sz = (sz - sz.mean()) / sz.std()
        std_regimes[key] = extract_ols_hac(sz["d_ln_Gold"], sz[reg_x], maxlags=4, label=label)
        corrs[key] = {
            "level_gold_tips": round(float(sub[["GC_F", "DFII10"]].corr().iloc[0, 1]), 4),
            "level_gold_dxy": round(float(sub[["GC_F", "DXY"]].corr().iloc[0, 1]), 4),
            "diff_gold_tips": round(float(sub[["d_ln_Gold", "d_DFII10"]].corr().iloc[0, 1]), 4),
            "diff_gold_dxy": round(float(sub[["d_ln_Gold", "d_ln_DXY"]].corr().iloc[0, 1]), 4),
        }
    ols_ctrl_post = extract_ols_hac(
        weekly.loc["2022-01-01":"2026-12-24"]["d_ln_Gold"],
        weekly.loc["2022-01-01":"2026-12-24"][reg_x + ["d_BAA10Y", "d_ln_NetLiq"]],
        maxlags=4,
        label="2022–2026 控制信用利差与净流动性",
    )
    roll_df = pd.DataFrame(index=weekly.index)
    roll_df["corr_level_gold_tips_52w"] = weekly["GC_F"].rolling(52, min_periods=40).corr(weekly["DFII10"])
    roll_df["corr_diff_gold_tips_52w"] = weekly["d_ln_Gold"].rolling(52, min_periods=40).corr(weekly["d_DFII10"])
    roll_df["corr_diff_gold_dxy_52w"] = weekly["d_ln_Gold"].rolling(52, min_periods=40).corr(weekly["d_ln_DXY"])
    roll_df.to_csv(PROC_DIR / "rolling_metrics.csv")

    results["structural_break"] = {
        "trim_pct": 15,
        "scan_start": str(supf_df["date"].iloc[0]),
        "scan_end": str(supf_df["date"].iloc[-1]),
        "supf_peak_date": str(peak_row["date"]),
        "supf_peak_stat": float(peak_row["f_stat"]),
        "andrews_crit_source": ("Andrews (1993), Econometrica, Table 1, p=5, pi0=0.15. "
                                "Critical values updated using Andrews (2003), Corrigendum, "
                                "Table I, p.396: sup-Wald divided by 5 for Sup-F."),
        "supf_andrews_1pct_crit_k5": round(22.66 / 5, 3),
        "supf_andrews_5pct_crit_k5": round(18.32 / 5, 3),
        "interaction_note": "峰值日由样本扫描选出，交互项 p 值未校正断点选择。原 3 月 1 日分组保留作对照。",
        "chow_2022_03_f": round(float(f_2022), 3),
        "chow_2022_03_p": float(p_2022),
        "interaction_hac": inter_ols,
        "interaction_hac_at_peak": interaction_at(brk_df, "d_ln_Gold", peak_row["date"]),
        "lbma_break_check": {
            "supf_peak_date": lb_pk_dt,
            "supf_peak_stat": round(float(lb_pk_f), 3),
            "interaction_hac": lbma_inter,
            "interaction_hac_at_peak": interaction_at(brk_lbma, "d_ln_LBMA", lb_pk_dt),
        },
    }
    results["regime_ols"] = ols_regimes
    results["regime_ols_std"] = std_regimes
    results["regime_ols_ctrl_post"] = ols_ctrl_post
    results["correlations"] = corrs

    # --- MODULE 3: TIPS Fair Value Decoupling Gap & Fiscal Debt ---
    print("\n=== Module 3: Fair Value Gap & Fiscal Debt Attribution ===")
    fv_df = weekly[["GC_F", "LBMA_Spot", "DFII10", "DXY", "Fed_Debt_T", "Fed_Net_Liq_B", "BAA10Y", "US_CPI_YoY"]].dropna().copy()
    fv_df["ln_GC"] = np.log(fv_df["GC_F"])
    fv_df["ln_DXY"] = np.log(fv_df["DXY"])
    fv_df["ln_Debt"] = np.log(fv_df["Fed_Debt_T"])
    fv_df["ln_NetLiq"] = np.log(fv_df["Fed_Net_Liq_B"])
    train = fv_df.loc["2016-01-01":"2021-12-31"]
    m_train = sm.OLS(train["ln_GC"], sm.add_constant(train[["DFII10", "ln_DXY"]])).fit()
    fv_df["ln_Gold_Fair"] = m_train.predict(sm.add_constant(fv_df[["DFII10", "ln_DXY"]]))
    fv_df["Gold_Fair_TIPS"] = np.exp(fv_df["ln_Gold_Fair"])
    fv_df["Decouple_Gap_USD"] = fv_df["GC_F"] - fv_df["Gold_Fair_TIPS"]
    fv_df["Decouple_Gap_Pct"] = (fv_df["GC_F"] / fv_df["Gold_Fair_TIPS"] - 1.0) * 100.0
    fv_df.to_csv(PROC_DIR / "fair_value_gap.csv")

    gap_reg_full = extract_ols_hac(fv_df["Decouple_Gap_Pct"], fv_df[["ln_Debt", "ln_NetLiq", "BAA10Y"]], maxlags=8, label="脱锚溢价归因回归 (全样本 2016–2026)")
    aug_gold_full = extract_ols_hac(fv_df["ln_GC"], fv_df[["DFII10", "ln_DXY", "ln_Debt", "ln_NetLiq", "BAA10Y"]], maxlags=8, label="扩展黄金长期水平模型 (2016–2026)")
    eg_adf = adfuller(fv_df["Decouple_Gap_Pct"].dropna(), autolag="AIC")
    eg_aug_adf = adfuller(
        (fv_df["ln_GC"] - sm.OLS(fv_df["ln_GC"], sm.add_constant(fv_df[["DFII10", "ln_DXY", "ln_Debt", "ln_NetLiq", "BAA10Y"]])).fit().fittedvalues).dropna(),
        autolag="AIC",
    )
    gap_end = fv_df.iloc[-1]
    gap_peak = fv_df.loc[fv_df["Decouple_Gap_Pct"].idxmax()]
    results["fair_value_gap"] = {
        "train_r2": round(float(m_train.rsquared), 4),
        "train_params": {k: round(float(v), 4) for k, v in m_train.params.items()},
        "latest_date": str(fv_df.index[-1].date()),
        "latest_actual": round(float(gap_end["GC_F"]), 2),
        "latest_fair": round(float(gap_end["Gold_Fair_TIPS"]), 2),
        "latest_gap_usd": round(float(gap_end["Decouple_Gap_USD"]), 2),
        "latest_gap_pct": round(float(gap_end["Decouple_Gap_Pct"]), 2),
        "peak_date": str(fv_df["Decouple_Gap_Pct"].idxmax().date()),
        "peak_actual": round(float(gap_peak["GC_F"]), 2),
        "peak_fair": round(float(gap_peak["Gold_Fair_TIPS"]), 2),
        "peak_gap_pct": round(float(gap_peak["Decouple_Gap_Pct"]), 2),
        "corr_gap_debt_full": round(float(fv_df[["Decouple_Gap_Pct", "Fed_Debt_T"]].corr().iloc[0, 1]), 3),
        "corr_gap_debt_post2022": round(float(fv_df.loc["2022-01-01":, ["Decouple_Gap_Pct", "Fed_Debt_T"]].corr().iloc[0, 1]), 3),
        "gap_attribution_hac": gap_reg_full,
        "augmented_long_run_hac": aug_gold_full,
        "eg_resid_adf_tips_only": {"stat": round(float(eg_adf[0]), 3), "p": round(float(eg_adf[1]), 4)},
        "eg_resid_adf_augmented": {"stat": round(float(eg_aug_adf[0]), 3), "p": round(float(eg_aug_adf[1]), 4)},
    }

    # --- MODULE 3B: Official purchases and investor positioning ---
    print("\n=== Module 3B: Official purchases and positioning (WGC/PBOC/SPDR/CFTC) ===")
    flow_x_macro = ["d_DFII10", "d_ln_DXY", "d_T10YIE", "d_ln_VIX"]
    flow_x_aug = flow_x_macro + ["d_SPDR_t", "d_CFTC_MM_Net_k"]
    weekly_flow_models = {}
    for target, t_key in [("d_ln_LBMA", "lbma"), ("d_ln_Gold", "comex")]:
        weekly_flow_models[t_key] = {}
        for rkey, rlbl, s_dt, e_dt in [
            ("full", "全样本 2016–2026", "2016-01-01", "2026-12-24"),
            ("pre2022", "2016–2021", "2016-01-01", "2021-12-31"),
            ("post2022", "2022–2026", "2022-01-01", "2026-12-24"),
        ]:
            sub = weekly.loc[s_dt:e_dt, [target] + flow_x_aug].dropna()
            m_base = extract_ols_hac(sub[target], sub[flow_x_macro], maxlags=4, label=f"{t_key} {rlbl} 仅宏观")
            m_aug = extract_ols_hac(sub[target], sub[flow_x_aug], maxlags=4, label=f"{t_key} {rlbl} 宏观+ETF/CFTC")
            # Also flows only
            m_flow = extract_ols_hac(sub[target], sub[["d_SPDR_t", "d_CFTC_MM_Net_k"]], maxlags=4, label=f"{t_key} {rlbl} 仅资金流")
            weekly_flow_models[t_key][rkey] = {
                "n": m_aug["n"],
                "macro_only": m_base,
                "augmented": m_aug,
                "flows_only": m_flow,
                "delta_r2": round(m_aug["r2"] - m_base["r2"], 4),
            }
            print(
                f"  Weekly Flow {t_key:5s} {rlbl:8s}: macro R²={m_base['r2']:.3f} -> +SPDR/CFTC R²={m_aug['r2']:.3f} "
                f"(ΔR²={m_aug['r2']-m_base['r2']:+.3f}) | SPDR t={m_aug['params']['d_SPDR_t']['t']:.2f}, "
                f"CFTC t={m_aug['params']['d_CFTC_MM_Net_k']['t']:.2f}"
            )

    # Structural divergence table: 2016-2021 vs 2022-2024 vs 2025-2026
    div_windows = [
        ("2016–2021 低利率锚定期", "2016-01-01", "2021-12-31"),
        ("2022–2024 激进加息背离期", "2022-01-01", "2024-12-31"),
        ("2025–2026 央行+ETF共振期", "2025-01-01", "2026-12-24"),
    ]
    divergence_periods = []
    for lbl, s_dt, e_dt in div_windows:
        dl = daily.loc[s_dt:e_dt]
        ql = q_panel.loc[s_dt:e_dt]
        ml = m_panel.loc[s_dt:e_dt]
        lb_s = dl["LBMA_Spot"].dropna()
        sp_s = dl["SPDR_Gold_t"].dropna()
        pb_s = ml["PBOC_Gold_t"].dropna()
        wgc_s = ql["WGC_CB_Net_t"].dropna()
        dfii_s = dl["DFII10"].dropna()
        # Baseline pboc change uses last obs prior to window if available
        pb_prev = m_panel.loc[:s_dt, "PBOC_Gold_t"].dropna()
        pb_base = float(pb_prev.iloc[-2]) if (lbl.startswith("2022") or lbl.startswith("2025")) and len(pb_prev) >= 2 else float(pb_s.iloc[0])
        if lbl.startswith("2022"):
            pb_base = float(m_panel.loc["2021-12-01":"2021-12-31", "PBOC_Gold_t"].iloc[-1])
        elif lbl.startswith("2025"):
            pb_base = float(m_panel.loc["2024-12-01":"2024-12-31", "PBOC_Gold_t"].iloc[-1])
        sp_base = float(daily.loc[:s_dt, "SPDR_Gold_t"].dropna().iloc[-1]) if not lbl.startswith("2016") else float(sp_s.iloc[0])
        if lbl.startswith("2022"):
            sp_base = float(daily.loc["2021-12-20":"2021-12-31", "SPDR_Gold_t"].dropna().iloc[-1])
        elif lbl.startswith("2025"):
            sp_base = float(daily.loc["2024-12-20":"2024-12-31", "SPDR_Gold_t"].dropna().iloc[-1])

        divergence_periods.append({
            "period": lbl,
            "start": s_dt,
            "end": e_dt,
            "lbma_chg_pct": round((float(lb_s.iloc[-1]) / float(lb_s.iloc[0]) - 1.0) * 100.0, 1),
            "lbma_start": round(float(lb_s.iloc[0]), 0),
            "lbma_end": round(float(lb_s.iloc[-1]), 0),
            "dfii10_chg_bps": round((float(dfii_s.iloc[-1]) - float(dfii_s.iloc[0])) * 100.0, 0),
            "spdr_chg_t": round(float(sp_s.iloc[-1]) - sp_base, 1),
            "wgc_cb_n_q": int(len(wgc_s)),
            "wgc_cb_cum_t": round(float(wgc_s.sum()), 1),
            "wgc_cb_avg_q_t": round(float(wgc_s.mean()), 1),
            "pboc_chg_t": round(float(pb_s.iloc[-1]) - pb_base, 1),
        })
        dp = divergence_periods[-1]
        print(
            f"  Divergence {lbl}: LBMA {dp['lbma_chg_pct']:+.1f}% | DFII10 {dp['dfii10_chg_bps']:+.0f}bp | "
            f"SPDR {dp['spdr_chg_t']:+.1f}t | WGC CB avg={dp['wgc_cb_avg_q_t']:.1f}t/Q (cum={dp['wgc_cb_cum_t']:.1f}t) | PBOC {dp['pboc_chg_t']:+.1f}t"
        )

    # Native Quarterly WGC CB Purchases Structural Step-Up Test (zero ffill!)
    q_wgc_pre = q_panel.loc["2016-01-01":"2021-12-31", "WGC_CB_Net_t"].dropna()
    q_wgc_post = q_panel.loc["2022-01-01":, "WGC_CB_Net_t"].dropna()
    wt_stat, wt_p = stats.ttest_ind(q_wgc_post, q_wgc_pre, equal_var=False)
    mw_stat, mw_p = stats.mannwhitneyu(q_wgc_post, q_wgc_pre, alternative="greater")

    # Native Quarterly Regression on LBMA returns & Decouple Gap
    q_fv = fv_df[["Decouple_Gap_Pct", "Fed_Debt_T"]].resample("QE").last()
    qr = pd.concat([q_panel, q_fv[["Decouple_Gap_Pct"]]], axis=1).copy()
    qr["wgc_cb_100t"] = qr["WGC_CB_Net_t"] / 100.0
    qr["q_d_spdr_100t"] = qr["q_d_SPDR_t"] / 100.0
    q_reg_full = extract_ols_hac(
        qr["q_d_ln_LBMA"],
        qr[["q_d_DFII10", "q_d_ln_DXY", "wgc_cb_100t", "q_d_spdr_100t"]],
        maxlags=2,
        label="原生季度 LBMA 收益率归因回归 (2016Q2–2026Q3)",
    )
    q_gap_corr_df = qr[["Decouple_Gap_Pct", "WGC_CB_Cum_Since2022_t", "Fed_Debt_T", "WGC_CB_Net_t"]].dropna()
    q_gap_corr_cb = float(q_gap_corr_df[["Decouple_Gap_Pct", "WGC_CB_Cum_Since2022_t"]].corr().iloc[0, 1])
    q_gap_corr_debt = float(q_gap_corr_df[["Decouple_Gap_Pct", "Fed_Debt_T"]].corr().iloc[0, 1])
    q_gap_corr_post_cb = float(q_gap_corr_df.loc["2022-01-01":, ["Decouple_Gap_Pct", "WGC_CB_Cum_Since2022_t"]].corr().iloc[0, 1])
    print(
        f"  WGC CB Step-Up: 2016-21={q_wgc_pre.mean():.1f}t/Q vs 2022-26={q_wgc_post.mean():.1f}t/Q "
        f"(Welch t={wt_stat:.2f}, p={wt_p:.2e}; MW p={mw_p:.2e})"
    )
    print(f"  Quarterly LBMA reg (n={q_reg_full['n']}): R²={q_reg_full['r2']:.3f} | wgc_100t={q_reg_full['params']['wgc_cb_100t']} | spdr_100t={q_reg_full['params']['q_d_spdr_100t']}")

    # Native Monthly PBOC buying vs pause test (2022-01 ~ 2026-11)
    mp_post = m_panel.loc["2022-01-01":"2026-11-30"].dropna(subset=["d_PBOC_Gold_t", "m_d_ln_LBMA", "SGE_LBMA_Prem_Pct"]).copy()
    buy_m = mp_post[mp_post["d_PBOC_Gold_t"] > 0.05]
    pause_m = mp_post[mp_post["d_PBOC_Gold_t"] <= 0.05]
    t_ret, p_ret = stats.ttest_ind(buy_m["m_d_ln_LBMA"], pause_m["m_d_ln_LBMA"], equal_var=False)
    t_prem, p_prem = stats.ttest_ind(buy_m["SGE_LBMA_Prem_Pct"], pause_m["SGE_LBMA_Prem_Pct"], equal_var=False)
    print(
        f"  PBOC 2022-26: Buy months={len(buy_m)} (LBMA avg={buy_m['m_d_ln_LBMA'].mean():+.2f}%, SGE prem={buy_m['SGE_LBMA_Prem_Pct'].mean():+.2f}%) | "
        f"Pause months={len(pause_m)} (LBMA avg={pause_m['m_d_ln_LBMA'].mean():+.2f}%, SGE prem={pause_m['SGE_LBMA_Prem_Pct'].mean():+.2f}%) | "
        f"t_prem={t_prem:.2f} (p={p_prem:.3f})"
    )

    results["gold_blackbox"] = {
        "weekly_flow_models": weekly_flow_models,
        "divergence_periods": divergence_periods,
        "wgc_cb_stepup": {
            "pre_n": int(len(q_wgc_pre)),
            "pre_mean_t": round(float(q_wgc_pre.mean()), 1),
            "pre_std_t": round(float(q_wgc_pre.std()), 1),
            "post_n": int(len(q_wgc_post)),
            "post_mean_t": round(float(q_wgc_post.mean()), 1),
            "post_std_t": round(float(q_wgc_post.std()), 1),
            "post_peak_t": round(float(q_wgc_post.max()), 1),
            "post_peak_date": str(q_wgc_post.idxmax().date()),
            "ratio": round(float(q_wgc_post.mean() / q_wgc_pre.mean()), 2),
            "welch_t": round(float(wt_stat), 3),
            "welch_p": float(wt_p),
            "mannwhitney_p": float(mw_p),
        },
        "quarterly_lbma_reg": q_reg_full,
        "quarterly_gap_corr": {
            "full_gap_vs_cb_cum": round(q_gap_corr_cb, 3),
            "post2022_gap_vs_cb_cum": round(q_gap_corr_post_cb, 3),
            "full_gap_vs_debt": round(q_gap_corr_debt, 3),
        },
        "pboc_regime_2022_2026": {
            "buy_n": int(len(buy_m)),
            "buy_avg_add_t": round(float(buy_m["d_PBOC_Gold_t"].mean()), 1),
            "buy_lbma_ret_pct": round(float(buy_m["m_d_ln_LBMA"].mean()), 2),
            "buy_sge_prem_pct": round(float(buy_m["SGE_LBMA_Prem_Pct"].mean()), 2),
            "pause_n": int(len(pause_m)),
            "pause_lbma_ret_pct": round(float(pause_m["m_d_ln_LBMA"].mean()), 2),
            "pause_sge_prem_pct": round(float(pause_m["SGE_LBMA_Prem_Pct"].mean()), 2),
            "t_ret": round(float(t_ret), 3),
            "p_ret": round(float(p_ret), 4),
            "t_prem": round(float(t_prem), 3),
            "p_prem": round(float(p_prem), 4),
        },
    }

    # --- MODULE 4: 6-Variable Global Liquidity VAR + GIRF ---
    print("\n=== Module 4: 6-Variable VAR + GIRF (Bootstrap 400) ===")
    var6_cols = ["d_ln_NetLiq", "d_DFII10", "d_ln_DXY", "d_ln_CNH", "d_ln_Gold", "d_ln_NDX"]
    var6_full = run_var_suite(weekly, var6_cols, "全样本 VAR-6 (2016–2026)", maxlags_sel=8, fixed_p=None, horizon=12, n_boot=400)
    p_use = var6_full["lag_used"]
    var6_pre = run_var_suite(weekly.loc["2016-01-01":"2021-12-31"], var6_cols, "子样本 2016–2021", maxlags_sel=6, fixed_p=p_use, horizon=12, n_boot=400)
    var6_post = run_var_suite(weekly.loc["2022-01-01":"2026-12-24"], var6_cols, "子样本 2022–2026", maxlags_sel=6, fixed_p=p_use, horizon=12, n_boot=400)

    alt_cols = ["d_ln_DXY", "d_DFII10", "d_ln_NetLiq", "d_ln_CNH", "d_ln_Gold", "d_ln_NDX"]
    var6_alt = run_var_suite(weekly, alt_cols, "替代排序稳健性 (DXY居首)", maxlags_sel=6, fixed_p=p_use, horizon=12, n_boot=100)

    results["var6_full"] = var6_full
    results["var6_pre2022"] = var6_pre
    results["var6_post2022"] = var6_post
    results["var6_alt_cholesky"] = {
        "vars_order": alt_cols,
        "lag_selection": var6_alt["lag_selection"],
        "lag_selection_note": var6_alt["lag_selection_note"],
        "lag_used": var6_alt["lag_used"],
        "diagnostics": var6_alt["diagnostics"],
        "fevd_w12_gold": var6_alt["fevd_pct"]["d_ln_Gold"]["w12"],
        "fevd_w12_cnh": var6_alt["fevd_pct"]["d_ln_CNH"]["w12"],
        "cholesky_cum_key_dxy": {k: var6_alt["cholesky_cum_key"]["d_ln_DXY"][k] for k in ["d_ln_Gold", "d_ln_CNH", "d_ln_NDX"]},
    }
    print(f"  VAR-6 full p={p_use}, eig={var6_full['max_eigenvalue_mod']} | Gold FEVD w12 DFII10: {var6_pre['fevd_pct']['d_ln_Gold']['w12']['d_DFII10']:.1f}% -> {var6_post['fevd_pct']['d_ln_Gold']['w12']['d_DFII10']:.1f}% (own={var6_post['fevd_pct']['d_ln_Gold']['w12']['d_ln_Gold']:.1f}%)")

    # --- MODULE 4B: China-US 10Y Yield Spread & FX Transmission (WIND EXCLUSIVE) ---
    print("\n=== Module 4B: China-US 10Y Spread & FX Transmission (VAR-7 + HAC) ===")
    fx_x = ["d_ln_DXY", "d_CN_US_10Y", "d_DFII10", "d_ln_VIX"]
    fx_reg_full = extract_ols_hac(weekly["d_ln_USDCNH_FX"], weekly[fx_x], maxlags=4, label="全样本 USD/CNH 即期变动")
    fx_reg_pre = extract_ols_hac(weekly.loc["2016-01-01":"2021-12-31", "d_ln_USDCNH_FX"], weekly.loc["2016-01-01":"2021-12-31", fx_x], maxlags=4, label="2016–2021")
    fx_reg_post = extract_ols_hac(weekly.loc["2022-01-01":, "d_ln_USDCNH_FX"], weekly.loc["2022-01-01":, fx_x], maxlags=4, label="2022–2026")
    spot_spread_reg = extract_ols_hac(
        weekly["CNH_CNY_Spot_bps"],
        weekly[["CN_US_10Y_Spread", "d_ln_DXY", "d_ln_VIX"]],
        maxlags=4,
        label="即期 CNH-CNY 汇差 vs 中美 10Y 利差",
    )
    spot_spread_post = extract_ols_hac(
        weekly.loc["2022-01-01":, "CNH_CNY_Spot_bps"],
        weekly.loc["2022-01-01":, ["CN_US_10Y_Spread", "d_ln_DXY", "d_ln_VIX"]],
        maxlags=4,
        label="2022–2026 即期汇差 vs 中美 10Y 利差",
    )
    # 7-variable VAR robustness check incorporating CN-US 10Y yield spread
    var7_cols = ["d_ln_NetLiq", "d_DFII10", "d_CN_US_10Y", "d_ln_DXY", "d_ln_USDCNH_FX", "d_ln_LBMA", "d_ln_NDX"]
    var7_full = run_var_suite(weekly, var7_cols, "Wind 扩展 VAR-7 (含中美10Y利差)", maxlags_sel=6, fixed_p=1, horizon=12, n_boot=200)
    print(f"  FX HAC full: R²={fx_reg_full['r2']:.3f} | DXY={fx_reg_full['params']['d_ln_DXY']} | CN-US={fx_reg_full['params']['d_CN_US_10Y']}")
    print(f"  VAR-7 stable={var7_full['is_stable']} eig={var7_full['max_eigenvalue_mod']} | CNH FEVD w12: {var7_full['fevd_pct']['d_ln_USDCNH_FX']['w12']}")

    # Yearly/regime averages of CN-US 10Y spread
    sp_d = daily["CN_US_10Y_bps"].dropna()
    cnh_cny_d = daily["CNH_CNY_Spot_bps"].dropna()
    results["fx_rate_spread"] = {
        "cn_us_exact_bps_pre2022_mean": round(float(exact_bps.loc[:"2021-12-31"].mean()), 2),
        "cn_us_exact_bps_post2022_mean": round(float(exact_bps.loc["2022-01-01":].mean()), 2),
        "cn_us_bps_pre2022_mean": round(float(sp_d.loc["2016-01-01":"2021-12-31"].mean()), 0),
        "cn_us_bps_post2022_mean": round(float(sp_d.loc["2022-01-01":].mean()), 0),
        "corr_level_cnus_usdcnh_full": round(float(daily[["CN_US_10Y_bps", "USDCNH_FX"]].corr().iloc[0, 1]), 3),
        "corr_level_cnus_usdcnh_post2022": round(float(daily.loc["2022-01-01":, ["CN_US_10Y_bps", "USDCNH_FX"]].corr().iloc[0, 1]), 3),
        "cnh_cny_spot_bps_mean": round(float(cnh_cny_d.mean()), 1),
        "cnh_cny_spot_bps_std": round(float(cnh_cny_d.std()), 1),
        "cnh_cny_spot_bps_max": round(float(cnh_cny_d.max()), 1),
        "cnh_cny_spot_bps_min": round(float(cnh_cny_d.min()), 1),
        "fx_reg_full": fx_reg_full,
        "fx_reg_pre2022": fx_reg_pre,
        "fx_reg_post2022": fx_reg_post,
        "spot_spread_reg_full": spot_spread_reg,
        "spot_spread_reg_post2022": spot_spread_post,
        "var7_full": {
            "label": var7_full["label"],
            "vars_order": var7_full["vars_order"],
            "lag_selection": var7_full["lag_selection"],
            "lag_selection_note": var7_full["lag_selection_note"],
            "n_obs": var7_full["n_obs"],
            "lag_used": var7_full["lag_used"],
            "is_stable": var7_full["is_stable"],
            "max_eigenvalue_mod": var7_full["max_eigenvalue_mod"],
            "diagnostics": var7_full["diagnostics"],
            "fevd_w12_usdcnh": var7_full["fevd_pct"]["d_ln_USDCNH_FX"]["w12"],
            "fevd_w12_lbma": var7_full["fevd_pct"]["d_ln_LBMA"]["w12"],
            "girf_cnus_to_cnh_w4": var7_full["girf_cum"]["d_CN_US_10Y"]["d_ln_USDCNH_FX"]["w4"],
            "girf_cnus_to_cnh_w12": var7_full["girf_cum"]["d_CN_US_10Y"]["d_ln_USDCNH_FX"]["w12"],
            "girf_dxy_to_cnh_w4": var7_full["girf_cum"]["d_ln_DXY"]["d_ln_USDCNH_FX"]["w4"],
            "granger_cnh_caused_by_cnus": var7_full["granger"]["d_ln_USDCNH_FX"]["d_CN_US_10Y"],
            "granger_cnh_caused_by_dxy": var7_full["granger"]["d_ln_USDCNH_FX"]["d_ln_DXY"],
        },
    }

    # --- MODULE 5: Exact RMB Gold 3-Factor Return & Variance-Covariance Decomposition ---
    print("\n=== Module 5: RMB Gold 3-Factor Identity (Spot AU9999/LBMA + Futures SHFE/COMEX) ===")
    decomp_fut = run_three_factor_decomp(weekly, "d_ln_SHFE", "d_ln_Gold", "d_ln_CNY", "d_CN_Prem_Log_Pct", "SHFE AU0 / COMEX (期货对照)",
                                         daily=daily, price_cols=["SHFE_AU0", "GC_F", "DEXCHUS"])
    decomp_spot = run_three_factor_decomp(weekly, "d_ln_AU9999", "d_ln_LBMA", "d_ln_USDCNY_IB", "d_SGE_LBMA_Prem_Log_Pct", "SGE Au99.99 / LBMA Spot (现货基准)",
                                          daily=daily, price_cols=["AU9999_SGE", "LBMA_Spot", "USDCNY_IB"])
    results["rmb_gold_decomp"] = decomp_fut
    results["rmb_gold_decomp_spot"] = decomp_spot
    for v in decomp_spot["var_cov_periods"]:
        print(f"  Spot VarCov {v['period']:10s}: vol_AU={v['dom_ann_vol_pct']:.1f}% vs vol_LBMA={v['usd_ann_vol_pct']:.1f}%, 2Cov={v['cov2_usd_fx']:+.1f}, corr={v['corr_usd_fx']:+.3f}")

    # --- MODULE 6: SGE Spot-LBMA Premium + Mainboard vs International Board (AU9999 - iAU9999) ---
    print("\n=== Module 6: SGE Spot-LBMA Premium & Mainboard vs Intl Board ===")
    # 6a. v2 Futures premium (kept for comparison)
    prem_d = daily["CN_Premium_Pct"].dropna()
    prem_cny_g = daily["CN_Premium_CNY"].dropna()
    prem_cnh_d = daily["CN_Premium_CNH_Pct"].dropna()
    annual_prem = []
    for yr, grp in daily.groupby(daily.index.year):
        sp = grp["CN_Premium_Pct"].dropna()
        sc = grp["CN_Premium_CNY"].dropna()
        fx = grp["CNH_CNY_Spread_bps"].dropna()
        if len(sp) > 0:
            annual_prem.append({
                "year": int(yr), "n_days": int(len(sp)),
                "prem_pct_mean": round(float(sp.mean()), 3),
                "prem_pct_median": round(float(sp.median()), 3),
                "prem_pct_std": round(float(sp.std()), 3),
                "prem_pct_p90": round(float(sp.quantile(0.90)), 3),
                "prem_pct_max": round(float(sp.max()), 3),
                "prem_cny_g_mean": round(float(sc.mean()), 2),
                "fx_spread_bps_mean": round(float(fx.mean()), 1) if len(fx) else None,
            })
    wp = weekly[["CN_Premium_Pct", "d_CN_Prem_Pct", "CNH_CNY_Spread_bps", "d_CNH_CNY_bps", "d_ln_CNH", "d_ln_DXY", "d_ln_VIX", "d_DFII10"]].dropna().copy()
    wp["prem_lag1"] = wp["CN_Premium_Pct"].shift(1)
    wp["spread_pos"] = np.maximum(wp["CNH_CNY_Spread_bps"], 0.0)
    wp["spread_neg"] = np.minimum(wp["CNH_CNY_Spread_bps"], 0.0)
    wp_win = wp.copy()
    q01, q99 = wp_win["CN_Premium_Pct"].quantile(0.01), wp_win["CN_Premium_Pct"].quantile(0.99)
    wp_win["CN_Premium_Pct"] = wp_win["CN_Premium_Pct"].clip(q01, q99)
    wp_win["prem_lag1"] = wp_win["CN_Premium_Pct"].shift(1)
    wp_win["d_CN_Prem_Pct"] = wp_win["CN_Premium_Pct"].diff()
    arx_full = extract_ols_hac(wp["CN_Premium_Pct"], wp[["prem_lag1", "CNH_CNY_Spread_bps", "d_ln_CNH", "d_ln_DXY", "d_ln_VIX"]], maxlags=4, label="ARX(1) 期货全样本")
    phi = arx_full["params"]["prem_lag1"]["coef"]
    hl_fut = float(-np.log(2.0) / np.log(phi)) if 0 < phi < 1 else None
    lvl_post_win = extract_ols_hac(wp_win.loc["2022-01-01":, "CN_Premium_Pct"], wp_win.loc["2022-01-01":, ["CNH_CNY_Spread_bps", "d_ln_CNH", "d_ln_DXY", "d_ln_VIX"]], maxlags=4, label="2022–26 期货缩尾")
    results["cn_premium"] = {
        "overall_daily": {
            "n": int(len(prem_d)),
            "mean_pct": round(float(prem_d.mean()), 3),
            "median_pct": round(float(prem_d.median()), 3),
            "std_pct": round(float(prem_d.std()), 3),
            "p10_pct": round(float(prem_d.quantile(0.10)), 3),
            "p90_pct": round(float(prem_d.quantile(0.90)), 3),
            "max_pct": round(float(prem_d.max()), 3),
            "max_date": str(prem_d.idxmax().date()),
            "max_cny_g": round(float(prem_cny_g.loc[prem_d.idxmax()]), 2),
            "min_pct": round(float(prem_d.min()), 3),
            "min_date": str(prem_d.idxmin().date()),
            "mean_cny_g": round(float(prem_cny_g.mean()), 2),
            "mean_pct_cnh_basis": round(float(prem_cnh_d.mean()), 3),
            "winsor_bounds_weekly_pct": [round(float(q01), 2), round(float(q99), 2)],
        },
        "annual": annual_prem,
        "half_life_full_weeks": round(hl_fut, 2) if hl_fut else None,
        "arx_full": arx_full,
        "lvl_post2022_win": lvl_post_win,
    }

    # 6b. Wind Spot-to-Spot SGE Au99.99 vs LBMA Spot Premium
    sp_prem = daily["SGE_LBMA_Prem_Pct"].dropna()
    sp_cny = daily["SGE_LBMA_Prem_CNY"].dropna()
    sp_cnh = daily["SGE_LBMA_Prem_CNH_Pct"].dropna()
    ann_sge = []
    for yr, grp in daily.groupby(daily.index.year):
        s_p = grp["SGE_LBMA_Prem_Pct"].dropna()
        s_c = grp["SGE_LBMA_Prem_CNY"].dropna()
        fx_sp = grp["CNH_CNY_Spot_bps"].dropna()
        if len(s_p) > 0:
            ann_sge.append({
                "year": int(yr), "n_days": int(len(s_p)),
                "prem_pct_mean": round(float(s_p.mean()), 3),
                "prem_pct_median": round(float(s_p.median()), 3),
                "prem_pct_std": round(float(s_p.std()), 3),
                "prem_pct_p90": round(float(s_p.quantile(0.90)), 3),
                "prem_pct_max": round(float(s_p.max()), 3),
                "prem_cny_g_mean": round(float(s_c.mean()), 2),
                "fx_spot_bps_mean": round(float(fx_sp.mean()), 1) if len(fx_sp) else None,
            })

    wsp = weekly[["SGE_LBMA_Prem_Pct", "d_SGE_LBMA_Prem_Pct", "CNH_CNY_Spot_bps", "d_CNH_CNY_Spot_bps", "CN_US_10Y_Spread", "d_ln_USDCNH_FX", "d_ln_DXY", "d_ln_VIX"]].dropna().copy()
    wsp["prem_lag1"] = wsp["SGE_LBMA_Prem_Pct"].shift(1)
    wsp["spread_pos"] = np.maximum(wsp["CNH_CNY_Spot_bps"], 0.0)
    wsp["spread_neg"] = np.minimum(wsp["CNH_CNY_Spot_bps"], 0.0)
    wsp_win = wsp.copy()
    sq01, sq99 = wsp_win["SGE_LBMA_Prem_Pct"].quantile(0.01), wsp_win["SGE_LBMA_Prem_Pct"].quantile(0.99)
    wsp_win["SGE_LBMA_Prem_Pct"] = wsp_win["SGE_LBMA_Prem_Pct"].clip(sq01, sq99)
    wsp_win["prem_lag1"] = wsp_win["SGE_LBMA_Prem_Pct"].shift(1)

    sge_arx_full = extract_ols_hac(wsp["SGE_LBMA_Prem_Pct"], wsp[["prem_lag1", "CNH_CNY_Spot_bps", "CN_US_10Y_Spread", "d_ln_USDCNH_FX", "d_ln_DXY", "d_ln_VIX"]], maxlags=4, label="SGE 现货溢价 ARX(1) 全样本")
    phi_sge = sge_arx_full["params"]["prem_lag1"]["coef"]
    hl_sge = float(-np.log(2.0) / np.log(phi_sge)) if 0 < phi_sge < 1 else None

    sge_arx_post_win = extract_ols_hac(
        wsp_win.loc["2022-01-01":, "SGE_LBMA_Prem_Pct"],
        wsp_win.loc["2022-01-01":, ["prem_lag1", "CNH_CNY_Spot_bps", "CN_US_10Y_Spread", "d_ln_USDCNH_FX", "d_ln_DXY", "d_ln_VIX"]],
        maxlags=4,
        label="SGE 现货溢价 ARX(1) 2022–26 缩尾",
    )
    phi_sge_p = sge_arx_post_win["params"]["prem_lag1"]["coef"]
    hl_sge_p = float(-np.log(2.0) / np.log(phi_sge_p)) if 0 < phi_sge_p < 1 else None

    sge_lvl_full_win = extract_ols_hac(
        wsp_win["SGE_LBMA_Prem_Pct"],
        wsp_win[["CNH_CNY_Spot_bps", "CN_US_10Y_Spread", "d_ln_USDCNH_FX", "d_ln_DXY", "d_ln_VIX"]],
        maxlags=4,
        label="SGE 现货溢价水平回归 (全样本缩尾)",
    )
    sge_lvl_post_win = extract_ols_hac(
        wsp_win.loc["2022-01-01":, "SGE_LBMA_Prem_Pct"],
        wsp_win.loc["2022-01-01":, ["CNH_CNY_Spot_bps", "CN_US_10Y_Spread", "d_ln_USDCNH_FX", "d_ln_DXY", "d_ln_VIX"]],
        maxlags=4,
        label="SGE 现货溢价水平回归 (2022–26 缩尾)",
    )
    sge_asym_win = extract_ols_hac(
        wsp_win["SGE_LBMA_Prem_Pct"],
        wsp_win[["spread_pos", "spread_neg", "CN_US_10Y_Spread", "d_ln_USDCNH_FX", "d_ln_VIX"]],
        maxlags=4,
        label="SGE 现货溢价非对称汇差模型 (缩尾)",
    )
    print(f"  SGE-LBMA Spot Prem: mean={sp_prem.mean():+.2f}% (std={sp_prem.std():.2f}%, max={sp_prem.max():+.2f}% @ {sp_prem.idxmax().date()}) | ARX HL={hl_sge:.2f}w (post={hl_sge_p:.2f}w)")
    print(f"  SGE lvl post win: CNH-CNY={sge_lvl_post_win['params']['CNH_CNY_Spot_bps']} | CN-US={sge_lvl_post_win['params']['CN_US_10Y_Spread']}")

    results["sge_spot_premium"] = {
        "overall_daily": {
            "n": int(len(sp_prem)),
            "mean_pct": round(float(sp_prem.mean()), 3),
            "median_pct": round(float(sp_prem.median()), 3),
            "std_pct": round(float(sp_prem.std()), 3),
            "p10_pct": round(float(sp_prem.quantile(0.10)), 3),
            "p90_pct": round(float(sp_prem.quantile(0.90)), 3),
            "max_pct": round(float(sp_prem.max()), 3),
            "max_date": str(sp_prem.idxmax().date()),
            "max_cny_g": round(float(sp_cny.loc[sp_prem.idxmax()]), 2),
            "min_pct": round(float(sp_prem.min()), 3),
            "min_date": str(sp_prem.idxmin().date()),
            "mean_cny_g": round(float(sp_cny.mean()), 2),
            "mean_pct_cnh_basis": round(float(sp_cnh.mean()), 3),
            "winsor_bounds_weekly_pct": [round(float(sq01), 2), round(float(sq99), 2)],
        },
        "annual": ann_sge,
        "half_life_full_weeks": round(hl_sge, 2) if hl_sge else None,
        "half_life_post2022_win_weeks": round(hl_sge_p, 2) if hl_sge_p else None,
        "arx_full": sge_arx_full,
        "arx_post2022_win": sge_arx_post_win,
        "lvl_full_win": sge_lvl_full_win,
        "lvl_post2022_win": sge_lvl_post_win,
        "asym_full_win": sge_asym_win,
    }

    # 6c. "One-Wall" SGE Mainboard (AU9999) vs International Board (IAU9999)
    au_iau_cny = daily["AU_vs_IAU_CNY"].dropna()
    au_iau_pct = daily["AU_vs_IAU_Pct"].dropna()
    iau_lbma_cny = daily["IAU_LBMA_Prem_CNY_Pct"].dropna()
    iau_lbma_cnh = daily["IAU_LBMA_Prem_Pct"].dropna()
    vol_sh = daily["IAU_Vol_Share_Pct"].dropna()

    # Exact paired overlap comparing volatility & p90 inside vs outside quota wall
    paired = daily[["SGE_LBMA_Prem_Pct", "IAU_LBMA_Prem_CNY_Pct", "IAU_LBMA_Prem_Pct", "AU_vs_IAU_CNY", "AU_vs_IAU_Pct"]].dropna()
    ann_iau = []
    for yr, grp in daily.groupby(daily.index.year):
        d_c = grp["AU_vs_IAU_CNY"].dropna()
        d_p = grp["AU_vs_IAU_Pct"].dropna()
        vs = grp["IAU_Vol_Share_Pct"].dropna()
        ip = grp["IAU_LBMA_Prem_CNY_Pct"].dropna()
        if len(d_c) > 0:
            ann_iau.append({
                "year": int(yr),
                "n_active_days": int(len(d_c)),
                "au_iau_cny_mean": round(float(d_c.mean()), 2),
                "au_iau_pct_mean": round(float(d_p.mean()), 3),
                "au_iau_pct_std": round(float(d_p.std()), 3),
                "au_iau_pct_max": round(float(d_p.max()), 3),
                "iau_lbma_cny_mean": round(float(ip.mean()), 3) if len(ip) else None,
                "iau_vol_share_pct": round(float(vs.mean()), 2) if len(vs) else None,
            })

    w_wall = weekly[["AU_vs_IAU_Pct", "SGE_LBMA_Prem_Pct", "CNH_CNY_Spot_bps", "CN_US_10Y_Spread", "d_ln_USDCNH_FX", "d_ln_VIX"]].dropna().copy()
    wall_reg = extract_ols_hac(
        w_wall["AU_vs_IAU_Pct"],
        w_wall[["CNH_CNY_Spot_bps", "CN_US_10Y_Spread", "d_ln_USDCNH_FX", "d_ln_VIX"]],
        maxlags=4,
        label="主板−国际板价差周度 HAC 回归",
    )
    wall_corr_sge = float(paired[["AU_vs_IAU_Pct", "SGE_LBMA_Prem_Pct"]].corr().iloc[0, 1])
    # Ratio of volume share in 2024-2026 vs 2016-2019
    v_early = float(daily.loc["2016-01-01":"2019-12-31", "IAU_Vol_Share_Pct"].dropna().mean())
    v_late = float(daily.loc["2024-01-01":, "IAU_Vol_Share_Pct"].dropna().mean())
    print(
        f"  One-Wall AU9999-IAU9999 (n={len(paired)}): mean={au_iau_cny.mean():+.2f} CNY/g ({au_iau_pct.mean():+.2f}%), "
        f"std={au_iau_pct.std():.2f}%, max={au_iau_pct.max():+.2f}% @ {au_iau_pct.idxmax().date()} | "
        f"paired SGE-LBMA std={paired['SGE_LBMA_Prem_Pct'].std():.2f}% vs iAU-LBMA std={paired['IAU_LBMA_Prem_CNY_Pct'].std():.2f}%"
    )
    print(f"  IAU vol share: 2016-19 avg={v_early:.2f}% -> 2024-26 avg={v_late:.2f}% | corr(AU-iAU, SGE-LBMA)={wall_corr_sge:.3f}")

    results["sge_main_vs_intl"] = {
        "n_paired_active_days": int(len(paired)),
        "au_iau_cny_mean": round(float(au_iau_cny.mean()), 2),
        "au_iau_cny_std": round(float(au_iau_cny.std()), 2),
        "au_iau_cny_p90": round(float(au_iau_cny.quantile(0.90)), 2),
        "au_iau_cny_max": round(float(au_iau_cny.max()), 2),
        "au_iau_pct_mean": round(float(au_iau_pct.mean()), 3),
        "au_iau_pct_std": round(float(au_iau_pct.std()), 3),
        "au_iau_pct_p90": round(float(au_iau_pct.quantile(0.90)), 3),
        "au_iau_pct_max": round(float(au_iau_pct.max()), 2),
        "au_iau_pct_max_date": str(au_iau_pct.idxmax().date()),
        "au_iau_cny_at_max": round(float(au_iau_cny.loc[au_iau_pct.idxmax()]), 2),
        "paired_sge_lbma_cny_mean": round(float(paired["SGE_LBMA_Prem_Pct"].mean()), 3),
        "paired_sge_lbma_cny_std": round(float(paired["SGE_LBMA_Prem_Pct"].std()), 3),
        "paired_sge_lbma_cny_p90": round(float(paired["SGE_LBMA_Prem_Pct"].quantile(0.90)), 3),
        "paired_iau_lbma_cny_mean": round(float(paired["IAU_LBMA_Prem_CNY_Pct"].mean()), 3),
        "paired_iau_lbma_cny_std": round(float(paired["IAU_LBMA_Prem_CNY_Pct"].std()), 3),
        "paired_iau_lbma_cny_p90": round(float(paired["IAU_LBMA_Prem_CNY_Pct"].quantile(0.90)), 3),
        "paired_iau_lbma_cnh_mean": round(float(paired["IAU_LBMA_Prem_Pct"].mean()), 3),
        "paired_iau_lbma_cnh_std": round(float(paired["IAU_LBMA_Prem_Pct"].std()), 3),
        "corr_au_iau_with_sge_lbma": round(wall_corr_sge, 3),
        "vol_share_2016_2019_avg_pct": round(v_early, 2),
        "vol_share_2024_2026_avg_pct": round(v_late, 2),
        "vol_share_full_avg_pct": round(float(vol_sh.mean()), 2),
        "vol_share_max_pct": round(float(vol_sh.max()), 2),
        "vol_share_max_date": str(vol_sh.idxmax().date()),
        "annual": ann_iau,
        "weekly_wall_hac": wall_reg,
        "hygiene": {
            "raw_days": audit["wind_hygiene"]["iau_raw_price_days"],
            "clean_active_days": audit["wind_hygiene"]["iau_clean_active_days"],
            "dropped_thin_vol": audit["wind_hygiene"]["iau_filtered_thin_vol_days"],
            "dropped_outlier": audit["wind_hygiene"]["iau_filtered_outlier_spread_days"],
        },
    }

    # --- MODULE 7: Cross-Border RMB Gold Hedge Effectiveness Backtest ---
    print("\n=== Module 7: Cross-Border Hedge Backtest (Spot AU9999 & Futures SHFE) ===")
    hb_fut = run_hedge_suite(weekly, "SHFE_AU0", "GC_F", "CNH_F", "SHFE 沪金期货 ← COMEX + CME CNH")
    hb_spot_lbma = run_hedge_suite(weekly, "AU9999_SGE", "LBMA_Spot", "USDCNH_FX", "SGE Au99.99 现货 ← LBMA 现货 + 离岸即期 CNH")
    hb_spot_fut = run_hedge_suite(weekly, "AU9999_SGE", "GC_F", "CNH_F", "SGE Au99.99 现货 ← COMEX 期货 + CME CNH 期货")
    results["hedge_backtest"] = hb_fut
    results["hedge_backtest_spot"] = hb_spot_lbma
    results["hedge_backtest_spot_via_futures"] = hb_spot_fut
    for label_h, obj in [("Spot AU←LBMA+CNH", hb_spot_lbma), ("Spot AU←COMEX+CNHF", hb_spot_fut), ("Fut SHFE←COMEX+CNHF", hb_fut)]:
        mh = obj["multi_horizon"]
        print(f"  {label_h:20s}: 1W={mh[0]['dual_he_pct']:.1f}%, 4W={mh[2]['dual_he_pct']:.1f}%, 12W={mh[4]['dual_he_pct']:.1f}% | 4W resid vol={mh[2]['dual_resid_ann_vol']:.1f}%")

    # --- MODULE 8: Strong-USD Episodes & 4-Quadrant Macro Playbook ---
    print("\n=== Module 8: Strong-USD Episodes & 4-Quadrant Macro Playbook (v3 Wind) ===")
    episodes = [
        ("2018_trade", "2018 贸易摩擦强美元", "2018-04-16", "2018-11-12"),
        ("2022_hike", "2022 美联储激进加息", "2022-01-03", "2022-09-28"),
        ("2024_trump", "2024Q4 特朗普交易", "2024-09-27", "2024-12-31"),
        ("2026_q4", "2026Q4 强美元再起", "2026-09-01", "2026-12-24"),
    ]
    ep_results = []
    for key, label, s_dt, e_dt in episodes:
        sub = daily.loc[s_dt:e_dt]
        row = {"key": key, "label": label, "start": s_dt, "end": e_dt, "metrics": {}}
        for col, kind in [
            ("DXY", "pct"), ("LBMA_Spot", "pct"), ("GC_F", "pct"),
            ("AU9999_SGE", "pct"), ("SHFE_AU0", "pct"),
            ("USDCNH_FX", "pct"), ("CNH_F", "pct"), ("USDCNY_IB", "pct"), ("DEXCHUS", "pct"),
            ("DEXJPUS", "pct"), ("NDX", "pct"), ("WTI", "pct"),
            ("DFII10", "bps"), ("DGS10", "bps"), ("CN10Y", "bps"), ("CN_US_10Y_Spread", "bps"),
            ("BAA10Y", "bps"), ("Fed_Net_Liq_B", "pct"), ("SPDR_Gold_t", "abs"),
        ]:
            sc = sub[col].dropna()
            if len(sc) < 2:
                row["metrics"][col] = None
                continue
            if kind == "pct":
                row["metrics"][col] = {"start": round(float(sc.iloc[0]), 3), "end": round(float(sc.iloc[-1]), 3), "chg_pct": round(float((sc.iloc[-1] / sc.iloc[0] - 1.0) * 100.0), 2)}
            elif kind == "abs":
                row["metrics"][col] = {"start": round(float(sc.iloc[0]), 1), "end": round(float(sc.iloc[-1]), 1), "chg_abs": round(float(sc.iloc[-1] - sc.iloc[0]), 1)}
            else:
                row["metrics"][col] = {"start": round(float(sc.iloc[0]), 2), "end": round(float(sc.iloc[-1]), 2), "chg_bps": round(float((sc.iloc[-1] - sc.iloc[0]) * 100.0), 0)}
        sd_m = sub[["AU9999_SGE", "LBMA_Spot", "USDCNY_IB"]].dropna()
        if len(sd_m) >= 2:
            au_l = float(np.log(sd_m["AU9999_SGE"].iloc[-1] / sd_m["AU9999_SGE"].iloc[0]) * 100.0)
            lb_l = float(np.log(sd_m["LBMA_Spot"].iloc[-1] / sd_m["LBMA_Spot"].iloc[0]) * 100.0)
            fx_l = float(np.log(sd_m["USDCNY_IB"].iloc[-1] / sd_m["USDCNY_IB"].iloc[0]) * 100.0)
            row["decomp_spot_log_pct"] = {"au9999": round(au_l, 2), "lbma": round(lb_l, 2), "fx_cny_ib": round(fx_l, 2), "prem": round(au_l - lb_l - fx_l, 2)}
        sd_f = sub[["SHFE_AU0", "GC_F", "DEXCHUS"]].dropna()
        if len(sd_f) >= 2:
            sh_l = float(np.log(sd_f["SHFE_AU0"].iloc[-1] / sd_f["SHFE_AU0"].iloc[0]) * 100.0)
            g_l = float(np.log(sd_f["GC_F"].iloc[-1] / sd_f["GC_F"].iloc[0]) * 100.0)
            fx_l = float(np.log(sd_f["DEXCHUS"].iloc[-1] / sd_f["DEXCHUS"].iloc[0]) * 100.0)
            row["decomp_log_pct"] = {"shfe": round(sh_l, 2), "comex": round(g_l, 2), "fx_cny": round(fx_l, 2), "prem": round(sh_l - g_l - fx_l, 2)}
        ep_results.append(row)
    results["episodes"] = ep_results

    mq = weekly[["DXY", "DFII10", "DFF", "d_ln_LBMA", "d_ln_AU9999", "d_ln_Gold", "d_ln_SHFE", "d_ln_NDX", "d_ln_USDCNH_FX", "d_ln_CNH", "d_ln_JPY", "d_ln_WTI"]].copy()
    mq["dxy_ma13"] = mq["DXY"].rolling(13).mean()
    mq["tips_ma13"] = mq["DFII10"].rolling(13).mean()
    mq["strong_usd"] = mq["DXY"].shift(1) > mq["dxy_ma13"].shift(1)
    mq["tight_rate"] = mq["DFII10"].shift(1) > mq["tips_ma13"].shift(1)
    signal_ready = mq[["dxy_ma13", "tips_ma13"]].shift(1).notna().all(axis=1)
    mq = mq.loc[signal_ready].dropna(subset=["d_ln_Gold", "d_ln_NDX"])

    def assign_q(row):
        su, tr = bool(row["strong_usd"]), bool(row["tight_rate"])
        if not su and not tr:
            return "Q1_weak_ease"
        if not su and tr:
            return "Q2_weak_tight"
        if su and not tr:
            return "Q3_strong_ease"
        return "Q4_strong_tight"

    mq["quad"] = mq.apply(assign_q, axis=1)
    q_labels = {
        "Q1_weak_ease": "Q1 弱美元 + 利率下行（最佳顺风）",
        "Q2_weak_tight": "Q2 弱美元 + 利率上行（再通胀/分化）",
        "Q3_strong_ease": "Q3 强美元 + 利率下行（避险/衰退交易）",
        "Q4_strong_tight": "Q4 强美元 + 利率上行（双重紧缩逆风）",
    }
    asset_map = [
        ("d_ln_LBMA", "LBMA伦敦金现"),
        ("d_ln_AU9999", "SGE Au99.99"),
        ("d_ln_Gold", "COMEX黄金"),
        ("d_ln_SHFE", "SHFE沪金"),
        ("d_ln_NDX", "纳斯达克100"),
        ("d_ln_USDCNH_FX", "离岸USD/CNH"),
        ("d_ln_CNH", "CME USD/CNH"),
        ("d_ln_JPY", "USD/JPY"),
        ("d_ln_WTI", "WTI原油"),
    ]
    playbook = {}
    for qk in ["Q1_weak_ease", "Q2_weak_tight", "Q3_strong_ease", "Q4_strong_tight"]:
        grp = mq[mq["quad"] == qk]
        rf_ann = float(grp["DFF"].mean())
        assets = {}
        for col, aname in asset_map:
            s = grp[col].dropna()
            ann_ret = float(s.mean() * 52.0)
            ann_vol = float(s.std() * np.sqrt(52.0))
            sharpe_0 = ann_ret / ann_vol if ann_vol > 0 else 0.0
            win = float((s > 0).mean() * 100.0)
            assets[col] = {
                "name": aname,
                "ann_ret_pct": round(ann_ret, 2),
                "ann_vol_pct": round(ann_vol, 2),
                "info_ratio_0rf": round(sharpe_0, 2),
                "win_rate_pct": round(win, 1),
            }
        playbook[qk] = {
            "label": q_labels[qk],
            "n_weeks": int(len(grp)),
            "share_pct": round(len(grp) / len(mq) * 100.0, 1),
            "avg_dff_pct": round(rf_ann, 2),
            "assets": assets,
        }

    # Detect consecutive calendar weeks only. Start from the close of the
    # classified week t (signal at t-1), then measure through t+h.
    states = mq["quad"].reindex(weekly.index)
    exits = weekly.index[(states.shift(1) == "Q4_strong_tight") & (states == "Q1_weak_ease")]
    assets = ["LBMA_Spot", "AU9999_SGE", "GC_F", "SHFE_AU0", "NDX", "USDCNH_FX"]
    prices = weekly[assets].where(weekly[assets] > 0)
    fwd_exit, fwd_common, counts = {}, {}, {}
    for h_w in [4, 8, 12]:
        key = f"w{h_w}"
        fwd = ((prices.shift(-h_w) / prices - 1) * 100).loc[exits]
        common = fwd.dropna()
        fwd_exit[key] = {c: round(float(v), 2) if pd.notna(v) else None for c, v in fwd.mean().items()}
        fwd_common[key] = {
            "common_n": len(common),
            "returns_pct": {c: round(float(v), 2) if pd.notna(v) else None for c, v in common.mean().items()},
        }
        counts[key] = {
            "asset_n": fwd.count().to_dict(),
            "common_n": len(common),
            "common_dates": common.index.strftime("%Y-%m-%d").tolist(),
            "common_end_dates": (common.index + pd.Timedelta(weeks=h_w)).strftime("%Y-%m-%d").tolist(),
        }

    results["macro_playbook"] = {
        "current_date": str(mq.index[-1].date()),
        "current_quad": str(mq["quad"].iloc[-1]),
        "current_quad_label": q_labels[str(mq["quad"].iloc[-1])],
        "quadrants": playbook,
        "q4_to_q1_transitions": len(exits),
        "q4_to_q1_fwd_returns_pct": fwd_exit,
        "q4_to_q1_fwd_common": fwd_common,
        "q4_to_q1_counts": counts,
        "q4_to_q1_note": ("t−1 周判定 t 周象限，从 t 周收盘至 t+h 周收盘计算简单收益。"
                          "fwd_returns_pct 各资产独立剔除缺价，fwd_common 按期限要求六项资产首尾均有效。"
                          "common_dates 为起始周，common_end_dates 为终点周。"),
    }
    print(f"  Current quadrant @ {mq.index[-1].date()}: {q_labels[str(mq['quad'].iloc[-1])]} | Q4->Q1 exits={len(exits)}")

    out_path = OUT_DIR / "results_summary.json"
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved v3 Wind results_summary.json ({out_path.stat().st_size/1024:.1f} KB)")


if __name__ == "__main__":
    main()
