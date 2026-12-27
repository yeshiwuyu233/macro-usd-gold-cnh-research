"""
01_fetch_data.py  (v3 - Wind Institutional Authority Edition: 23 public + 13 Wind = 36 series)
Combines cached 2016-01-01 to 2026-12-24 public series (FRED 18 + Yahoo 4 + Sina SHFE AU0)
with the local Wind terminal Excel export (data/wind/wind_macro_gold_fx_2016_2026.xlsx):
  - Sheet1 (EDB): M0010048 (PBOC gold reserves), S0105520 (SPDR GLD ETF oz),
                  S0116174 (WGC global CB net gold purchases t),
                  S0240434/S0240435 (COMEX CFTC Managed Money Long/Short),
                  S0035819/S0035825 (SGE Au99.99 close/vol EDB cross-check)
  - Sheet2 (EDB): M0325687 (China 10Y CGB yield %, CFETS/ChinaMoney)
  - Sheet4 (WSD): IAU9999.SGE (SGE International Board gold close & vol),
                  AU9999.SGE (SGE Mainboard gold close & vol)
  - Sheet5 (WSD): SPTAUUSDOZ.IDC (LBMA Spot Gold), USDCNY.IB (CFETS spot),
                  USDCNH.FX (offshore spot) -- weekend repeats strictly stripped!

Outputs:
  - data/processed/daily_panel.csv
  - data/processed/weekly_panel.csv
  - data/processed/quarterly_gold_panel.csv   (native QE panel for WGC CB regressions)
  - data/processed/monthly_pboc_panel.csv     (native ME panel for PBOC buying-vs-pause tests)
  - data/processed/data_audit.json
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import requests

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
WIND_PATH = BASE_DIR / "data" / "wind" / "wind_macro_gold_fx_2016_2026.xlsx"
PROC_DIR = BASE_DIR / "data" / "processed"
RAW_DIR.mkdir(parents=True, exist_ok=True)
PROC_DIR.mkdir(parents=True, exist_ok=True)

START_DATE = "2016-01-01"
FETCH_BUFFER_START = "2014-12-01"  # buffer for YoY CPI / M2 calculation
END_DATE = "2026-12-24"
OZ_TO_GRAM = 31.1034768
OZ_TO_TONNE = 32150.7466  # 1 metric tonne = 32,150.7466 troy oz
IAU_MIN_VOL_KG = 10.0
IAU_MAX_REL_SPREAD = 0.05

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    )
}

FRED_SERIES = {
    # Rates & inflation expectations (daily)
    "DFII10": "DFII10",           # 10Y TIPS real yield (%)
    "DGS10": "DGS10",             # 10Y Treasury nominal yield (%)
    "DGS2": "DGS2",               # 2Y Treasury nominal yield (%)
    "T10YIE": "T10YIE",           # 10Y breakeven inflation (%)
    "DFF": "DFF",                 # Effective Federal Funds Rate (%)
    # FX, energy & risk (daily)
    "DTWEXBGS": "DTWEXBGS",       # Broad Trade-Weighted USD Index
    "DEXCHUS": "DEXCHUS",         # Onshore USD/CNY (Fed H.10)
    "DEXJPUS": "DEXJPUS",         # USD/JPY (Fed H.10)
    "DCOILWTICO": "WTI",          # WTI Crude Oil ($/bbl)
    "VIXCLS": "VIX",              # CBOE VIX Index
    # v2 Liquidity, financial conditions, credit & fiscal debt
    "WALCL": "WALCL",             # Fed Total Assets (millions USD, weekly Wed)
    "WTREGEN": "WTREGEN",         # Treasury General Account TGA (millions USD, weekly Wed)
    "RRPONTSYD": "RRPONTSYD",     # Overnight Reverse Repo ON RRP (billions USD, daily)
    "NFCI": "NFCI",               # Chicago Fed NFCI (weekly Fri; >0 tighter)
    "BAA10Y": "BAA10Y",           # Moody's Baa - 10Y Treasury spread (%, daily)
    "GFDEBTN": "GFDEBTN",         # US Federal Total Public Debt (millions USD, quarterly)
    "M2SL": "M2SL",               # US M2 Money Stock (billions USD, monthly)
    "CPIAUCSL": "CPIAUCSL",       # US CPI All Urban Consumers (index, monthly)
}

YAHOO_SERIES = {
    "GC=F": "GC_F",               # COMEX Gold Futures (USD/oz)
    "DX-Y.NYB": "DXY",            # ICE US Dollar Index
    "CNH=F": "CNH_F",             # CME Offshore USD/CNH Futures
    "^NDX": "NDX",                # Nasdaq 100 Index
}

WIND_SERIES_COLS = [
    "PBOC_Gold_10koz",
    "SPDR_Gold_oz",
    "WGC_CB_Net_t",
    "CFTC_MM_Long",
    "CFTC_MM_Short",
    "SGE_AU9999_EDB",
    "SGE_AU9999_Vol_EDB",
    "CN10Y",
    "IAU9999_SGE",
    "IAU9999_Vol",
    "AU9999_SGE",
    "AU9999_Vol",
    "LBMA_Spot",
    "USDCNY_IB",
    "USDCNH_FX",
]

# 13 distinct economic raw series added from Wind (excluding EDB duplicate close/vol cross-check & derived vars)
WIND_UNIQUE_SERIES = [
    "PBOC_Gold_10koz",
    "SPDR_Gold_oz",
    "WGC_CB_Net_t",
    "CFTC_MM_Long",
    "CFTC_MM_Short",
    "CN10Y",
    "IAU9999_SGE",
    "IAU9999_Vol",
    "AU9999_SGE",
    "AU9999_Vol",
    "LBMA_Spot",
    "USDCNY_IB",
    "USDCNH_FX",
]


def fetch_url_text(url: str, timeout: int = 25, use_ua: bool = False) -> str:
    cmd = ["curl", "-sS", "-L", "--fail", "--max-time", str(timeout)]
    if use_ua:
        cmd += ["-A", HEADERS["User-Agent"]]
    cmd.append(url)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode == 0 and proc.stdout.strip():
        return proc.stdout
    resp = requests.get(url, headers=HEADERS if use_ua else None, timeout=timeout)
    resp.raise_for_status()
    return resp.text


def fetch_urllib_text(url: str, timeout: int = 25, ua: str | None = "Mozilla/5.0") -> str:
    hdrs = {"User-Agent": ua} if ua else {}
    req = urllib.request.Request(url, headers=hdrs)
    return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8")


def fetch_fred(series_id: str, col_name: str, keep_from: str = START_DATE, retries: int = 3) -> pd.Series:
    raw_path = RAW_DIR / f"fred_{series_id}.csv"
    if raw_path.exists() and raw_path.stat().st_size > 200:
        df = pd.read_csv(raw_path)
    else:
        last_err = None
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
        for attempt in range(1, retries + 1):
            try:
                text = fetch_url_text(url, timeout=25, use_ua=False)
                raw_path.write_text(text, encoding="utf-8")
                df = pd.read_csv(raw_path)
                break
            except Exception as e:
                last_err = e
                print(f"[WARN] FRED {series_id} attempt {attempt} failed: {e}", file=sys.stderr)
                time.sleep(1.5 * attempt)
        else:
            raise RuntimeError(f"Failed to fetch FRED {series_id}: {last_err}")
    date_col, val_col = df.columns[0], df.columns[1]
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
    df[val_col] = pd.to_numeric(df[val_col], errors="coerce")
    df = df.dropna(subset=[date_col]).sort_values(date_col)
    s = df.set_index(date_col)[val_col]
    s.name = col_name
    return s.loc[keep_from:END_DATE]


def fetch_yahoo(symbol: str, col_name: str, retries: int = 3) -> pd.Series:
    raw_path = RAW_DIR / f"yahoo_{col_name}.csv"
    if raw_path.exists() and raw_path.stat().st_size > 1000:
        df = pd.read_csv(raw_path)
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        return df.dropna(subset=["date"]).set_index("date")[col_name].loc[START_DATE:END_DATE].dropna()

    p1 = int(datetime(2016, 1, 1, tzinfo=timezone.utc).timestamp())
    p2 = int(datetime(2026, 12, 26, tzinfo=timezone.utc).timestamp())
    last_err = None
    for attempt in range(1, retries + 1):
        host = "query1" if attempt % 2 == 1 else "query2"
        url = (
            f"https://{host}.finance.yahoo.com/v8/finance/chart/{symbol}"
            f"?period1={p1}&period2={p2}&interval=1d"
        )
        try:
            text = fetch_urllib_text(url, timeout=25, ua="Mozilla/5.0")
            payload = json.loads(text)
            result = payload["chart"]["result"][0]
            ts = result["timestamp"]
            closes = result["indicators"]["quote"][0]["close"]
            dates = [datetime.fromtimestamp(t, tz=timezone.utc).strftime("%Y-%m-%d") for t in ts]
            df = pd.DataFrame({"date": pd.to_datetime(dates), col_name: pd.to_numeric(closes, errors="coerce")})
            df = df.dropna(subset=["date"]).drop_duplicates(subset=["date"], keep="last").sort_values("date")
            df.to_csv(raw_path, index=False)
            return df.set_index("date")[col_name].loc[START_DATE:END_DATE].dropna()
        except Exception as e:
            last_err = e
            print(f"[WARN] Yahoo {symbol} attempt {attempt} failed: {e}", file=sys.stderr)
            time.sleep(1.5 * attempt)
    raise RuntimeError(f"Failed to fetch Yahoo {symbol}: {last_err}")


def fetch_sina_shfe_au0(retries: int = 3) -> pd.Series:
    raw_jsonp = RAW_DIR / "sina_SHFE_AU0.jsonp"
    raw_csv = RAW_DIR / "sina_SHFE_AU0.csv"
    if raw_csv.exists() and raw_csv.stat().st_size > 1000:
        df = pd.read_csv(raw_csv)
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        s = df.dropna(subset=["date"]).set_index("date")["close"].loc[START_DATE:END_DATE]
        s.name = "SHFE_AU0"
        return s

    if not (raw_jsonp.exists() and raw_jsonp.stat().st_size > 1000):
        url = (
            "https://stock2.finance.sina.com.cn/futures/api/jsonp.php/x/"
            "InnerFuturesNewService.getDailyKLine?symbol=AU0"
        )
        last_err = None
        for attempt in range(1, retries + 1):
            try:
                cmd = [
                    "curl", "-sS", "-L", "--fail", "--max-time", "25",
                    "-H", "Referer: https://finance.sina.com.cn",
                    url,
                ]
                proc = subprocess.run(cmd, capture_output=True, text=True)
                if proc.returncode == 0 and len(proc.stdout) > 1000:
                    raw_jsonp.write_text(proc.stdout, encoding="utf-8")
                    break
                raise RuntimeError(proc.stderr or "empty response")
            except Exception as e:
                last_err = e
                print(f"[WARN] Sina AU0 attempt {attempt} failed: {e}", file=sys.stderr)
                time.sleep(1.5 * attempt)
        else:
            raise RuntimeError(f"Failed to fetch Sina SHFE AU0: {last_err}")

    txt = raw_jsonp.read_text(encoding="utf-8", errors="ignore")
    m = re.search(r"x\((\[.*\])\)", txt, re.S)
    if not m:
        raise RuntimeError("Failed to parse Sina SHFE AU0 JSONP payload")
    rows = json.loads(m.group(1))
    df = pd.DataFrame(rows).rename(
        columns={"d": "date", "o": "open", "h": "high", "l": "low", "c": "close", "v": "volume", "p": "oi", "s": "settle"}
    )
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    for c in ["open", "high", "low", "close", "volume", "oi", "settle"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["date", "close"]).drop_duplicates(subset=["date"], keep="last").sort_values("date")
    df = df[(df["date"] >= START_DATE) & (df["date"] <= END_DATE)]
    df.to_csv(raw_csv, index=False)
    s = df.set_index("date")["close"]
    s.name = "SHFE_AU0"
    return s


def _clean_dated_df(df: pd.DataFrame, date_col: int | str, col_map: dict[int | str, str]) -> pd.DataFrame:
    out = pd.DataFrame()
    dt = pd.to_datetime(df[date_col], errors="coerce")
    out["date"] = dt
    for src, dst in col_map.items():
        out[dst] = pd.to_numeric(df[src], errors="coerce")
    out = out.dropna(subset=["date"]).drop_duplicates(subset=["date"], keep="first").sort_values("date")
    out["date"] = out["date"].dt.normalize()
    out = out[(out["date"] >= START_DATE) & (out["date"] <= END_DATE)]
    return out.set_index("date")


def load_wind_workbook(path: Path) -> tuple[dict[str, pd.Series], dict]:
    if not path.exists():
        raise FileNotFoundError(
            f"Wind workbook not found at {path}.\n"
            "Per Wind terminal data licensing rules, raw Excel exports are excluded from the public repository.\n"
            "To reproduce locally, export the Wind EDB/WSD tickers listed in README.md to that path; "
            "otherwise inspect pre-computed outputs in output/results_summary.json and data/processed/data_audit.json."
        )

    print(f"\n=== Loading Wind Institutional Workbook: {path.name} ===")
    wind_audit: dict = {
        "file": path.name,
        "sheet5_raw_rows": 0,
        "sheet5_weekend_rows_dropped": 0,
        "sge_edb_vs_wsd_overlap_days": 0,
        "sge_edb_vs_wsd_max_abs_diff_cny": None,
        "iau_raw_price_days": 0,
        "iau_filtered_thin_vol_days": 0,
        "iau_filtered_outlier_spread_days": 0,
        "iau_clean_active_days": 0,
        "iau_sample_outliers": [],
        "tickers": {
            "PBOC_Gold_10koz": "M0010048",
            "SPDR_Gold_oz": "S0105520",
            "WGC_CB_Net_t": "S0116174",
            "CFTC_MM_Long": "S0240434",
            "CFTC_MM_Short": "S0240435",
            "SGE_AU9999_EDB": "S0035819",
            "SGE_AU9999_Vol_EDB": "S0035825",
            "CN10Y": "M0325687",
            "IAU9999_SGE": "IAU9999.SGE",
            "AU9999_SGE": "AU9999.SGE",
            "LBMA_Spot": "SPTAUUSDOZ.IDC",
            "USDCNY_IB": "USDCNY.IB",
            "USDCNH_FX": "USDCNH.FX",
        },
    }

    # Sheet1 (EDB reverse chronological, data starts row 6 -> iloc[5:])
    s1_raw = pd.read_excel(path, sheet_name="Sheet1", engine="openpyxl", header=None)
    s1_df = _clean_dated_df(
        s1_raw.iloc[5:],
        date_col=0,
        col_map={
            1: "PBOC_Gold_10koz",
            2: "SPDR_Gold_oz",
            3: "WGC_CB_Net_t",
            4: "CFTC_MM_Long",
            5: "CFTC_MM_Short",
            # col 6 (S0059749) is empty in Sheet1 -> CN10Y is loaded from Sheet2
            7: "SGE_AU9999_EDB",
            8: "SGE_AU9999_Vol_EDB",
        },
    )

    # Sheet2 M0325687 中国货币网（CFETS）10Y 国债收益率
    s2_raw = pd.read_excel(path, sheet_name="Sheet2", engine="openpyxl", header=None)
    s2_df = _clean_dated_df(s2_raw.iloc[5:], date_col=0, col_map={1: "CN10Y"})

    # Sheet4 (WSD ascending, headers rows 1..6 -> iloc[6:])
    s4_raw = pd.read_excel(path, sheet_name="Sheet4", engine="openpyxl", header=None)
    s4_iau = _clean_dated_df(
        s4_raw.iloc[6:], date_col=0, col_map={1: "IAU9999_SGE", 2: "IAU9999_Vol"}
    )
    s4_au = _clean_dated_df(
        s4_raw.iloc[6:], date_col=4, col_map={5: "AU9999_SGE", 6: "AU9999_Vol"}
    )

    # Sheet5 (WSD ascending, headers rows 1..5 -> iloc[5:], INCLUDES weekend forward-fill!)
    s5_raw = pd.read_excel(path, sheet_name="Sheet5", engine="openpyxl", header=None)
    s5_all = _clean_dated_df(
        s5_raw.iloc[5:],
        date_col=0,
        col_map={1: "LBMA_Spot", 2: "USDCNY_IB", 3: "USDCNH_FX"},
    )
    wind_audit["sheet5_raw_rows"] = int(len(s5_all))
    weekend_mask = s5_all.index.day_of_week >= 5
    wind_audit["sheet5_weekend_rows_dropped"] = int(weekend_mask.sum())
    s5_df = s5_all.loc[~weekend_mask].copy()

    # Cross-verify Sheet1 EDB SGE Au99.99 vs Sheet4 WSD AU9999.SGE
    sge_cmp = pd.concat(
        [s1_df["SGE_AU9999_EDB"], s4_au["AU9999_SGE"]], axis=1
    ).dropna()
    diff_sge = (sge_cmp["SGE_AU9999_EDB"] - sge_cmp["AU9999_SGE"]).abs()
    wind_audit["sge_edb_vs_wsd_overlap_days"] = int(len(sge_cmp))
    wind_audit["sge_edb_vs_wsd_max_abs_diff_cny"] = round(float(diff_sge.max()), 6) if len(diff_sge) else None

    # Clean IAU9999.SGE: drop zero/tiny volume (<10 kg), or thin-volume (<50 kg) >5% anomalous print vs AU9999.SGE.
    # Preserves genuine high-volume quota-squeeze episodes such as 2023-09-14 (vol=531.34 kg, +5.87%).
    iau_chk = pd.concat([s4_iau, s4_au["AU9999_SGE"]], axis=1)
    has_px = iau_chk["IAU9999_SGE"].notna() & (iau_chk["IAU9999_SGE"] > 0)
    thin_vol = has_px & (iau_chk["IAU9999_Vol"].fillna(0.0) < IAU_MIN_VOL_KG)
    rel_sp = (iau_chk["AU9999_SGE"] - iau_chk["IAU9999_SGE"]).abs() / iau_chk["AU9999_SGE"]
    big_sp = has_px & (~thin_vol) & (iau_chk["IAU9999_Vol"].fillna(0.0) < 50.0) & (rel_sp > IAU_MAX_REL_SPREAD)
    outlier_any = thin_vol | big_sp

    # Capture notable extreme-price anomalies for transparency
    anom_df = iau_chk.loc[has_px & (rel_sp > 0.02)].copy()
    anom_df["rel_diff_pct"] = (
        (anom_df["AU9999_SGE"] - anom_df["IAU9999_SGE"]) / anom_df["AU9999_SGE"] * 100.0
    )
    anom_df = anom_df.reindex(anom_df["rel_diff_pct"].abs().sort_values(ascending=False).index)
    for dt_i, row_i in anom_df.head(8).iterrows():
        wind_audit["iau_sample_outliers"].append(
            {
                "date": str(dt_i.date()),
                "iau_close": round(float(row_i["IAU9999_SGE"]), 2),
                "au_close": round(float(row_i["AU9999_SGE"]), 2),
                "iau_vol_kg": round(float(row_i["IAU9999_Vol"]), 2) if pd.notna(row_i["IAU9999_Vol"]) else 0.0,
                "diff_pct": round(float(row_i["rel_diff_pct"]), 2),
            }
        )

    iau_clean = s4_iau["IAU9999_SGE"].copy()
    iau_clean.loc[~has_px | outlier_any] = np.nan

    wind_audit["iau_raw_price_days"] = int(has_px.sum())
    wind_audit["iau_filtered_thin_vol_days"] = int(thin_vol.sum())
    wind_audit["iau_filtered_outlier_spread_days"] = int(big_sp.sum())
    wind_audit["iau_clean_active_days"] = int(iau_clean.notna().sum())

    w_series: dict[str, pd.Series] = {}
    for col in s1_df.columns:
        w_series[col] = s1_df[col].dropna()
    w_series["CN10Y"] = s2_df["CN10Y"].dropna()
    w_series["IAU9999_SGE"] = s4_iau["IAU9999_SGE"].dropna()
    w_series["IAU9999_Vol"] = s4_iau["IAU9999_Vol"].dropna()
    w_series["IAU9999_SGE_Clean"] = iau_clean.dropna()
    w_series["AU9999_SGE"] = s4_au["AU9999_SGE"].dropna()
    w_series["AU9999_Vol"] = s4_au["AU9999_Vol"].dropna()
    for col in s5_df.columns:
        w_series[col] = s5_df[col].dropna()

    for col in WIND_SERIES_COLS + ["IAU9999_SGE_Clean"]:
        s = w_series[col]
        if len(s):
            print(
                f"  Wind {col:18s}: n={s.notna().sum():4d} | "
                f"{s.first_valid_index().date()} ~ {s.last_valid_index().date()} | last={s.iloc[-1]:,.4f}"
            )
    print(
        f"  [HYGIENE] Sheet5 dropped {wind_audit['sheet5_weekend_rows_dropped']} weekend rows | "
        f"SGE EDB vs WSD max diff = {wind_audit['sge_edb_vs_wsd_max_abs_diff_cny']} CNY/g | "
        f"IAU9999 clean active = {wind_audit['iau_clean_active_days']}/{wind_audit['iau_raw_price_days']} "
        f"(dropped {wind_audit['iau_filtered_thin_vol_days']} thin-vol <{IAU_MIN_VOL_KG:.0f}kg, "
        f"{wind_audit['iau_filtered_outlier_spread_days']} thin-vol<50kg & spread>5%)"
    )
    return w_series, wind_audit


def main() -> None:
    print("=== Loading cached / fetching FRED series (18 series) ===")
    raw_series: dict[str, pd.Series] = {}
    for fid, col in FRED_SERIES.items():
        keep_from = FETCH_BUFFER_START if fid in {"CPIAUCSL", "M2SL", "GFDEBTN"} else START_DATE
        s = fetch_fred(fid, col, keep_from=keep_from)
        raw_series[col] = s
        print(f"  FRED {fid:10s} -> {col:10s}: n={s.notna().sum():4d} | {s.first_valid_index().date()} ~ {s.last_valid_index().date()} | last={s.dropna().iloc[-1]:.4f}")

    # YoY uses observation months, without release-lag or vintage adjustments.
    cpi_m = raw_series["CPIAUCSL"].dropna().copy()
    cpi_yoy_m = cpi_m.pct_change(12) * 100.0
    cpi_yoy_m.name = "US_CPI_YoY"
    m2_m = raw_series["M2SL"].dropna().copy()
    m2_yoy_m = m2_m.pct_change(12) * 100.0
    m2_yoy_m.name = "US_M2_YoY"

    print("\n=== Loading cached / fetching Yahoo Finance series (4 series) ===")
    for sym, col in YAHOO_SERIES.items():
        s = fetch_yahoo(sym, col)
        raw_series[col] = s
        print(f"  Yahoo {sym:9s} -> {col:10s}: n={s.notna().sum():4d} | {s.first_valid_index().date()} ~ {s.last_valid_index().date()} | last={s.dropna().iloc[-1]:.4f}")

    print("\n=== Loading cached / fetching Sina Finance SHFE AU0 ===")
    s_au = fetch_sina_shfe_au0()
    raw_series["SHFE_AU0"] = s_au
    print(f"  Sina SHFE AU0 -> SHFE_AU0  : n={s_au.notna().sum():4d} | {s_au.first_valid_index().date()} ~ {s_au.last_valid_index().date()} | last={s_au.dropna().iloc[-1]:.2f}")

    # Load Wind institutional workbook
    wind_series, wind_audit = load_wind_workbook(WIND_PATH)
    for k, s in wind_series.items():
        raw_series[k] = s

    # Merge into unified daily panel
    panel_inputs = dict(raw_series)
    panel_inputs["US_CPI_YoY"] = cpi_yoy_m
    panel_inputs["US_M2_YoY"] = m2_yoy_m

    daily_full = pd.concat(panel_inputs.values(), axis=1, sort=True)
    daily_full.columns = list(panel_inputs.keys())
    daily_full.index.name = "date"

    # Clean non-positive market prices
    for price_col in [
        "GC_F", "DXY", "CNH_F", "NDX", "SHFE_AU0", "DEXCHUS", "DEXJPUS", "DTWEXBGS",
        "VIX", "WALCL", "GFDEBTN", "M2SL", "CPIAUCSL",
        "LBMA_Spot", "AU9999_SGE", "IAU9999_SGE", "IAU9999_SGE_Clean",
        "USDCNY_IB", "USDCNH_FX", "SPDR_Gold_oz", "PBOC_Gold_10koz",
    ]:
        if price_col in daily_full.columns:
            daily_full.loc[daily_full[price_col] <= 0, price_col] = np.nan

    # Unit conversions before ffill (native observations)
    daily_full["PBOC_Gold_t"] = daily_full["PBOC_Gold_10koz"] * 10000.0 / OZ_TO_TONNE
    daily_full["SPDR_Gold_t"] = daily_full["SPDR_Gold_oz"] / OZ_TO_TONNE
    daily_full["CFTC_MM_Net"] = daily_full["CFTC_MM_Long"] - daily_full["CFTC_MM_Short"]
    daily_full["CFTC_MM_Net_k"] = daily_full["CFTC_MM_Net"] / 1000.0

    # Carry observations forward by period date, not by real-time availability.
    for macro_col in [
        "GFDEBTN", "M2SL", "CPIAUCSL", "US_CPI_YoY", "US_M2_YoY",
        "WALCL", "WTREGEN", "NFCI",
        "PBOC_Gold_t", "WGC_CB_Net_t", "SPDR_Gold_t", "CFTC_MM_Net", "CFTC_MM_Net_k",
        "CN10Y", "DGS10",
    ]:
        daily_full[f"{macro_col}_ffill"] = daily_full[macro_col].ffill()

    daily = daily_full.loc[START_DATE:END_DATE].dropna(how="all").copy()

    # Exact derived daily columns (v2 public + v3 Wind institutional)
    daily["Spread_10Y_2Y"] = daily["DGS10"] - daily["DGS2"]
    daily["CN_US_10Y_Spread"] = daily["CN10Y_ffill"] - daily["DGS10_ffill"]
    daily["CN_US_10Y_bps"] = daily["CN_US_10Y_Spread"] * 100.0
    # Strict same-day overlap CN-US spread (for exact daily stats)
    daily["CN_US_10Y_Spread_exact"] = daily["CN10Y"] - daily["DGS10"]

    daily["COMEX_CNY_g"] = daily["GC_F"] * daily["DEXCHUS"] / OZ_TO_GRAM
    daily["COMEX_CNH_g"] = daily["GC_F"] * daily["CNH_F"] / OZ_TO_GRAM
    daily["CN_Premium_CNY"] = daily["SHFE_AU0"] - daily["COMEX_CNY_g"]
    daily["CN_Premium_Pct"] = daily["CN_Premium_CNY"] / daily["COMEX_CNY_g"] * 100.0
    daily["CN_Premium_CNH_Pct"] = (daily["SHFE_AU0"] - daily["COMEX_CNH_g"]) / daily["COMEX_CNH_g"] * 100.0
    daily["CNH_CNY_Spread_bps"] = (daily["CNH_F"] - daily["DEXCHUS"]) * 10000.0

    # Wind institutional spot-to-spot gold & FX
    daily["LBMA_CNY_g"] = daily["LBMA_Spot"] * daily["USDCNY_IB"] / OZ_TO_GRAM
    daily["LBMA_CNH_g"] = daily["LBMA_Spot"] * daily["USDCNH_FX"] / OZ_TO_GRAM
    daily["SGE_LBMA_Prem_CNY"] = daily["AU9999_SGE"] - daily["LBMA_CNY_g"]
    daily["SGE_LBMA_Prem_Pct"] = daily["SGE_LBMA_Prem_CNY"] / daily["LBMA_CNY_g"] * 100.0
    daily["SGE_LBMA_Prem_CNH_Pct"] = (daily["AU9999_SGE"] - daily["LBMA_CNH_g"]) / daily["LBMA_CNH_g"] * 100.0
    daily["IAU_LBMA_Prem_Pct"] = (daily["IAU9999_SGE_Clean"] - daily["LBMA_CNH_g"]) / daily["LBMA_CNH_g"] * 100.0
    daily["IAU_LBMA_Prem_CNY_Pct"] = (daily["IAU9999_SGE_Clean"] - daily["LBMA_CNY_g"]) / daily["LBMA_CNY_g"] * 100.0
    daily["AU_vs_IAU_CNY"] = daily["AU9999_SGE"] - daily["IAU9999_SGE_Clean"]
    daily["AU_vs_IAU_Pct"] = daily["AU_vs_IAU_CNY"] / daily["IAU9999_SGE_Clean"] * 100.0
    tot_sge_vol = daily["AU9999_Vol"].fillna(0.0) + daily["IAU9999_Vol"].fillna(0.0)
    daily["IAU_Vol_Share_Pct"] = np.where(
        (tot_sge_vol > 0) & daily["AU9999_Vol"].notna() & daily["IAU9999_Vol"].notna(),
        daily["IAU9999_Vol"] / tot_sge_vol * 100.0,
        np.nan,
    )
    daily["CNH_CNY_Spot_bps"] = (daily["USDCNH_FX"] - daily["USDCNY_IB"]) * 10000.0

    daily["Fed_Debt_T"] = daily["GFDEBTN_ffill"] / 1e6  # millions -> trillions USD
    daily["Fed_Net_Liq_B"] = (daily["WALCL_ffill"] - daily["WTREGEN_ffill"]) / 1000.0 - daily["RRPONTSYD"].ffill()
    daily["CN_Premium_Pct_MA5"] = daily["CN_Premium_Pct"].rolling(5, min_periods=3).mean()
    daily["CN_Premium_Pct_MA20"] = daily["CN_Premium_Pct"].rolling(20, min_periods=10).mean()
    daily["SGE_LBMA_Prem_Pct_MA20"] = daily["SGE_LBMA_Prem_Pct"].rolling(20, min_periods=10).mean()
    daily["IAU_LBMA_Prem_CNY_Pct_MA20"] = daily["IAU_LBMA_Prem_CNY_Pct"].rolling(20, min_periods=10).mean()
    daily["AU_vs_IAU_CNY_MA20"] = daily["AU_vs_IAU_CNY"].rolling(20, min_periods=10).mean()

    daily.to_csv(PROC_DIR / "daily_panel.csv")

    # Weekly alignment (W-FRI last valid observation)
    base_cols = (
        list(FRED_SERIES.values())
        + list(YAHOO_SERIES.values())
        + ["SHFE_AU0", "US_CPI_YoY", "US_M2_YoY"]
        + [
            "PBOC_Gold_t", "SPDR_Gold_t", "WGC_CB_Net_t",
            "CFTC_MM_Long", "CFTC_MM_Short", "CFTC_MM_Net", "CFTC_MM_Net_k",
            "CN10Y", "AU9999_SGE", "AU9999_Vol",
            "IAU9999_SGE_Clean", "IAU9999_Vol",
            "LBMA_Spot", "USDCNY_IB", "USDCNH_FX",
        ]
    )
    weekly_full = daily_full[base_cols].resample("W-FRI").last()
    # Same observation-period convention as daily data. Only quadrant signals use t-1.
    for col in [
        "WALCL", "WTREGEN", "RRPONTSYD", "NFCI", "BAA10Y",
        "GFDEBTN", "M2SL", "CPIAUCSL", "US_CPI_YoY", "US_M2_YoY",
        "PBOC_Gold_t", "WGC_CB_Net_t", "SPDR_Gold_t",
        "CFTC_MM_Long", "CFTC_MM_Short", "CFTC_MM_Net", "CFTC_MM_Net_k",
        "CN10Y", "DGS10",
    ]:
        weekly_full[col] = weekly_full[col].ffill()

    weekly = weekly_full.loc[START_DATE:END_DATE].copy()

    # Exact unit-verified synthetic macro variables
    weekly["Fed_Net_Liq_B"] = (weekly["WALCL"] - weekly["WTREGEN"]) / 1000.0 - weekly["RRPONTSYD"]
    weekly["Fed_Net_Liq_T"] = weekly["Fed_Net_Liq_B"] / 1000.0
    weekly["Fed_Debt_T"] = weekly["GFDEBTN"] / 1e6
    weekly["Spread_10Y_2Y"] = weekly["DGS10"] - weekly["DGS2"]
    weekly["CN_US_10Y_Spread"] = weekly["CN10Y"] - weekly["DGS10"]
    weekly["CN_US_10Y_bps"] = weekly["CN_US_10Y_Spread"] * 100.0

    # Futures-to-futures benchmark (v2)
    weekly["COMEX_CNY_g"] = weekly["GC_F"] * weekly["DEXCHUS"] / OZ_TO_GRAM
    weekly["COMEX_CNH_g"] = weekly["GC_F"] * weekly["CNH_F"] / OZ_TO_GRAM
    weekly["CN_Premium_CNY"] = weekly["SHFE_AU0"] - weekly["COMEX_CNY_g"]
    weekly["CN_Premium_Pct"] = weekly["CN_Premium_CNY"] / weekly["COMEX_CNY_g"] * 100.0
    weekly["CN_Premium_CNH_Pct"] = (weekly["SHFE_AU0"] - weekly["COMEX_CNH_g"]) / weekly["COMEX_CNH_g"] * 100.0
    weekly["CN_Premium_Log_Pct"] = np.log(weekly["SHFE_AU0"] / weekly["COMEX_CNY_g"]) * 100.0
    weekly["CNH_CNY_Spread_bps"] = (weekly["CNH_F"] - weekly["DEXCHUS"]) * 10000.0

    # Spot-to-spot Wind benchmark (v3)
    weekly["LBMA_CNY_g"] = weekly["LBMA_Spot"] * weekly["USDCNY_IB"] / OZ_TO_GRAM
    weekly["LBMA_CNH_g"] = weekly["LBMA_Spot"] * weekly["USDCNH_FX"] / OZ_TO_GRAM
    weekly["SGE_LBMA_Prem_CNY"] = weekly["AU9999_SGE"] - weekly["LBMA_CNY_g"]
    weekly["SGE_LBMA_Prem_Pct"] = weekly["SGE_LBMA_Prem_CNY"] / weekly["LBMA_CNY_g"] * 100.0
    weekly["SGE_LBMA_Prem_CNH_Pct"] = (weekly["AU9999_SGE"] - weekly["LBMA_CNH_g"]) / weekly["LBMA_CNH_g"] * 100.0
    weekly["SGE_LBMA_Prem_Log_Pct"] = np.log(weekly["AU9999_SGE"] / weekly["LBMA_CNY_g"]) * 100.0
    weekly["IAU_LBMA_Prem_Pct"] = (weekly["IAU9999_SGE_Clean"] - weekly["LBMA_CNH_g"]) / weekly["LBMA_CNH_g"] * 100.0
    weekly["IAU_LBMA_Prem_CNY_Pct"] = (weekly["IAU9999_SGE_Clean"] - weekly["LBMA_CNY_g"]) / weekly["LBMA_CNY_g"] * 100.0
    weekly["AU_vs_IAU_CNY"] = weekly["AU9999_SGE"] - weekly["IAU9999_SGE_Clean"]
    weekly["AU_vs_IAU_Pct"] = weekly["AU_vs_IAU_CNY"] / weekly["IAU9999_SGE_Clean"] * 100.0
    weekly["CNH_CNY_Spot_bps"] = (weekly["USDCNH_FX"] - weekly["USDCNY_IB"]) * 10000.0

    # Weekly mean active volume share (avoid single Friday distortion)
    w_vol_sum = daily[["AU9999_Vol", "IAU9999_Vol"]].resample("W-FRI").sum(min_count=1)
    weekly["AU9999_Vol_W"] = w_vol_sum["AU9999_Vol"].reindex(weekly.index)
    weekly["IAU9999_Vol_W"] = w_vol_sum["IAU9999_Vol"].reindex(weekly.index)
    tot_w_vol = weekly["AU9999_Vol_W"].fillna(0.0) + weekly["IAU9999_Vol_W"].fillna(0.0)
    weekly["IAU_Vol_Share_Pct"] = np.where(tot_w_vol > 0, weekly["IAU9999_Vol_W"] / tot_w_vol * 100.0, np.nan)

    # First differences & log-differences (% approx)
    weekly["d_DFII10"] = weekly["DFII10"].diff()
    weekly["d_DGS10"] = weekly["DGS10"].diff()
    weekly["d_DGS2"] = weekly["DGS2"].diff()
    weekly["d_CN10Y"] = weekly["CN10Y"].diff()
    weekly["d_CN_US_10Y"] = weekly["CN_US_10Y_Spread"].diff()
    weekly["d_T10YIE"] = weekly["T10YIE"].diff()
    weekly["d_DFF"] = weekly["DFF"].diff()
    weekly["d_BAA10Y"] = weekly["BAA10Y"].diff()
    weekly["d_NFCI"] = weekly["NFCI"].diff()
    weekly["d_ln_NetLiq"] = np.log(weekly["Fed_Net_Liq_B"]).diff() * 100.0
    weekly["d_NetLiq_13w_B"] = weekly["Fed_Net_Liq_B"].diff(13)
    weekly["d_ln_DXY"] = np.log(weekly["DXY"]).diff() * 100.0
    weekly["d_ln_DTWEXBGS"] = np.log(weekly["DTWEXBGS"]).diff() * 100.0
    weekly["d_ln_CNH"] = np.log(weekly["CNH_F"]).diff() * 100.0
    weekly["d_ln_CNY"] = np.log(weekly["DEXCHUS"]).diff() * 100.0
    weekly["d_ln_USDCNY_IB"] = np.log(weekly["USDCNY_IB"]).diff() * 100.0
    weekly["d_ln_USDCNH_FX"] = np.log(weekly["USDCNH_FX"]).diff() * 100.0
    weekly["d_ln_JPY"] = np.log(weekly["DEXJPUS"]).diff() * 100.0
    weekly["d_ln_Gold"] = np.log(weekly["GC_F"]).diff() * 100.0
    weekly["d_ln_LBMA"] = np.log(weekly["LBMA_Spot"]).diff() * 100.0
    weekly["d_ln_AU9999"] = np.log(weekly["AU9999_SGE"]).diff() * 100.0
    weekly["d_ln_COMEX_CNY_g"] = np.log(weekly["COMEX_CNY_g"]).diff() * 100.0
    weekly["d_ln_SHFE"] = np.log(weekly["SHFE_AU0"]).diff() * 100.0
    weekly["d_ln_NDX"] = np.log(weekly["NDX"]).diff() * 100.0
    weekly["d_ln_WTI"] = np.log(weekly["WTI"]).diff() * 100.0
    weekly["d_ln_VIX"] = np.log(weekly["VIX"]).diff() * 100.0
    weekly["d_CN_Prem_Pct"] = weekly["CN_Premium_Pct"].diff()
    weekly["d_CN_Prem_Log_Pct"] = weekly["CN_Premium_Log_Pct"].diff()
    weekly["d_SGE_LBMA_Prem_Pct"] = weekly["SGE_LBMA_Prem_Pct"].diff()
    weekly["d_SGE_LBMA_Prem_Log_Pct"] = weekly["SGE_LBMA_Prem_Log_Pct"].diff()
    weekly["d_AU_vs_IAU_Pct"] = weekly["AU_vs_IAU_Pct"].diff()
    weekly["d_CNH_CNY_bps"] = weekly["CNH_CNY_Spread_bps"].diff()
    weekly["d_CNH_CNY_Spot_bps"] = weekly["CNH_CNY_Spot_bps"].diff()
    weekly["d_SPDR_t"] = weekly["SPDR_Gold_t"].diff()
    weekly["d_CFTC_MM_Net_k"] = weekly["CFTC_MM_Net_k"].diff()

    weekly.to_csv(PROC_DIR / "weekly_panel.csv")

    # Native Quarterly Panel (NO ffill pseudo-replication for WGC CB purchases!)
    q_wgc = wind_series["WGC_CB_Net_t"].resample("QE").last()
    q_end = daily[["LBMA_Spot", "GC_F", "DFII10", "DXY", "SPDR_Gold_t", "PBOC_Gold_t_ffill", "Fed_Debt_T", "AU9999_SGE", "CN_US_10Y_Spread"]].resample("QE").last()
    q_df = pd.concat([q_wgc.rename("WGC_CB_Net_t"), q_end.rename(columns={"PBOC_Gold_t_ffill": "PBOC_Gold_t"})], axis=1)
    q_df.index.name = "date"
    q_df["q_d_ln_LBMA"] = np.log(q_df["LBMA_Spot"]).diff() * 100.0
    q_df["q_d_ln_GC_F"] = np.log(q_df["GC_F"]).diff() * 100.0
    q_df["q_d_DFII10"] = q_df["DFII10"].diff()
    q_df["q_d_ln_DXY"] = np.log(q_df["DXY"]).diff() * 100.0
    q_df["q_d_SPDR_t"] = q_df["SPDR_Gold_t"].diff()
    q_df["q_d_PBOC_t"] = q_df["PBOC_Gold_t"].diff()
    q_df["q_d_Debt_T"] = q_df["Fed_Debt_T"].diff()
    q_df["WGC_CB_Cum_Since2022_t"] = q_df["WGC_CB_Net_t"].where(q_df.index >= pd.Timestamp("2022-01-01"), 0.0).cumsum()
    q_df = q_df.loc[START_DATE:END_DATE]
    q_df.to_csv(PROC_DIR / "quarterly_gold_panel.csv")

    # Native Monthly Panel (NO ffill pseudo-replication for PBOC official reserves!)
    m_pboc = (wind_series["PBOC_Gold_10koz"] * 10000.0 / OZ_TO_TONNE).resample("ME").last().rename("PBOC_Gold_t")
    m_end = daily[["LBMA_Spot", "GC_F", "AU9999_SGE", "SPDR_Gold_t", "DFII10", "DXY", "USDCNH_FX", "CN_US_10Y_Spread"]].resample("ME").last()
    m_mean = daily[["SGE_LBMA_Prem_Pct", "AU_vs_IAU_Pct", "AU_vs_IAU_CNY", "CNH_CNY_Spot_bps", "IAU_Vol_Share_Pct"]].resample("ME").mean()
    m_df = pd.concat([m_pboc, m_end, m_mean], axis=1)
    m_df.index.name = "date"
    m_df["d_PBOC_Gold_t"] = m_df["PBOC_Gold_t"].diff()
    m_df["m_d_ln_LBMA"] = np.log(m_df["LBMA_Spot"]).diff() * 100.0
    m_df["m_d_ln_AU9999"] = np.log(m_df["AU9999_SGE"]).diff() * 100.0
    m_df["m_d_SPDR_t"] = m_df["SPDR_Gold_t"].diff()
    m_df["m_d_DFII10"] = m_df["DFII10"].diff()
    m_df["m_d_ln_DXY"] = np.log(m_df["DXY"]).diff() * 100.0
    m_df = m_df.loc[START_DATE:END_DATE]
    m_df.to_csv(PROC_DIR / "monthly_pboc_panel.csv")

    # Exact identity verifications (both futures & spot-to-spot)
    chk_fut = weekly[["d_ln_SHFE", "d_ln_Gold", "d_ln_CNY", "d_CN_Prem_Log_Pct"]].dropna()
    max_err_fut = float((chk_fut["d_ln_SHFE"] - (chk_fut["d_ln_Gold"] + chk_fut["d_ln_CNY"] + chk_fut["d_CN_Prem_Log_Pct"])).abs().max())

    chk_spot = weekly[["d_ln_AU9999", "d_ln_LBMA", "d_ln_USDCNY_IB", "d_SGE_LBMA_Prem_Log_Pct"]].dropna()
    max_err_spot = float((chk_spot["d_ln_AU9999"] - (chk_spot["d_ln_LBMA"] + chk_spot["d_ln_USDCNY_IB"] + chk_spot["d_SGE_LBMA_Prem_Log_Pct"])).abs().max())

    print("\n=== Unit & Identity Sanity Audit (v3 Wind) ===")
    print(f"  Latest WALCL     = {weekly['WALCL'].dropna().iloc[-1]:,.0f} M USD | NetLiq = {weekly['Fed_Net_Liq_T'].dropna().iloc[-1]:.2f} T USD")
    print(f"  Latest Debt      = {weekly['Fed_Debt_T'].dropna().iloc[-1]:.2f} T USD | BAA10Y={weekly['BAA10Y'].dropna().iloc[-1]:.2f}% | NFCI={weekly['NFCI'].dropna().iloc[-1]:+.3f}")
    print(f"  Latest CN10Y     = {weekly['CN10Y'].dropna().iloc[-1]:.4f}% | DGS10={weekly['DGS10'].dropna().iloc[-1]:.2f}% | CN-US={weekly['CN_US_10Y_bps'].dropna().iloc[-1]:+.0f} bps")
    print(f"  Latest PBOC Gold = {m_pboc.dropna().iloc[-1]:,.1f} t ({m_pboc.dropna().index[-1].date()}) | SPDR={weekly['SPDR_Gold_t'].dropna().iloc[-1]:,.1f} t | CFTC Net={weekly['CFTC_MM_Net'].dropna().iloc[-1]:,.0f}")
    print(f"  Latest WGC Qtr   = {q_wgc.dropna().iloc[-1]:.1f} t ({q_wgc.dropna().index[-1].date()}) | n_quarters={q_wgc.notna().sum()}")
    print(f"  Futures Identity Max Abs Error (pp): {max_err_fut:.2e} (n={len(chk_fut)})")
    print(f"  Spot    Identity Max Abs Error (pp): {max_err_spot:.2e} (n={len(chk_spot)})")

    core_var_cols = ["d_ln_NetLiq", "d_DFII10", "d_ln_DXY", "d_ln_CNH", "d_ln_Gold", "d_ln_NDX"]
    var7_cols = ["d_ln_NetLiq", "d_DFII10", "d_CN_US_10Y", "d_ln_DXY", "d_ln_USDCNH_FX", "d_ln_LBMA", "d_ln_NDX"]
    n_var_complete = len(weekly[core_var_cols].dropna())
    n_var7_complete = len(weekly[var7_cols].dropna())
    print(f"  Weekly total={len(weekly)}, VAR-6 complete={n_var_complete}, VAR-7 complete={n_var7_complete}")

    # Build total series inventory (18 FRED + 4 Yahoo + 1 Sina + 13 Wind unique columns = 36 raw columns;
    # note CFTC Long/Short and AU/IAU price+vol tracked distinctly -> report exact counts clearly)
    total_raw_series = len(FRED_SERIES) + len(YAHOO_SERIES) + 1 + len(WIND_UNIQUE_SERIES)
    audit = {
        "version": "v3_wind_institutional",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "date_range": [START_DATE, END_DATE],
        "total_raw_series": total_raw_series,
        "fred_series_count": len(FRED_SERIES),
        "yahoo_series_count": len(YAHOO_SERIES),
        "sina_series_count": 1,
        "wind_series_count": len(WIND_UNIQUE_SERIES),
        "daily_rows_all_calendar": int(len(daily)),
        "daily_trading_days_gold": int(raw_series["GC_F"].loc[START_DATE:END_DATE].notna().sum()),
        "daily_trading_days_lbma": int(raw_series["LBMA_Spot"].loc[START_DATE:END_DATE].notna().sum()),
        "daily_trading_days_au9999": int(raw_series["AU9999_SGE"].loc[START_DATE:END_DATE].notna().sum()),
        "weekly_rows": int(len(weekly)),
        "quarterly_rows_wgc": int(q_wgc.notna().sum()),
        "monthly_rows_pboc": int(m_pboc.notna().sum()),
        "var6_complete_weeks": int(n_var_complete),
        "var7_complete_weeks": int(n_var7_complete),
        "identity_max_err": float(max_err_fut),
        "identity_max_err_spot": float(max_err_spot),
        "wind_hygiene": wind_audit,
        "series": {},
        "latest_values": {},
        "notes": [
            f"样本截至 {END_DATE}。CPI/M2 同比预留历史缓冲，低频 ffill 按观测期向后对齐，未处理实时发布日滞后和历史修订（vintage）。仅四象限交易信号采用 t-1 周信息。",
            "CN10Y 为 Wind M0325687 中国货币网（CFETS）10Y 国债收益率。CN_US_10Y_Spread_exact 仅在 CN10Y、DGS10 同日均非空时相减（百分点），CN_US_10Y_bps 则沿用各自前值。",
            "Wind Sheet5 weekend forward-fill rows strictly removed (dayofweek < 5) before panel merge or volatility estimation.",
            "IAU9999.SGE 仅保留正价格，缺失成交量按零处理。剔除 volume < 10 kg 或 (volume < 50 kg and |AU9999 - IAU9999|/AU9999 > 5%)。",
            "Native quarterly_gold_panel.csv and monthly_pboc_panel.csv exported so WGC/PBOC regressions avoid forward-fill pseudo-replication.",
            "SGE Au99.99 vs LBMA Spot (CFETS USDCNY.IB) gives true institutional spot-to-spot comparison; SHFE AU0 vs COMEX retained as futures robustness.",
        ],
    }
    tracked = (
        list(FRED_SERIES.values())
        + list(YAHOO_SERIES.values())
        + ["SHFE_AU0"]
        + WIND_UNIQUE_SERIES
        + ["IAU9999_SGE_Clean"]
    )
    for c in tracked:
        sd = raw_series[c].loc[START_DATE:END_DATE].dropna()
        if len(sd) == 0:
            continue
        audit["series"][c] = {
            "count": int(len(sd)),
            "start": str(sd.index.min().date()),
            "end": str(sd.index.max().date()),
            "weekly_missing": int(weekly[c].isna().sum()) if c in weekly.columns else None,
            "min": round(float(sd.min()), 4),
            "max": round(float(sd.max()), 4),
            "last": round(float(sd.iloc[-1]), 4),
        }
        audit["latest_values"][c] = {"date": str(sd.index.max().date()), "value": round(float(sd.iloc[-1]), 4)}

    (PROC_DIR / "data_audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved v3 Wind processed panels & audit ({total_raw_series} raw series).")


if __name__ == "__main__":
    main()
