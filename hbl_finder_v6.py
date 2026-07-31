"""
HBL-FINDER MACHINE  v6.0  —  Trend + Cash Quality Edition
==========================================================
v4/v5 se kya theek hua — ye DONO galtiyan aaj BEPL research me pakdi gayi thi:

  1️⃣ 5-SAAL KA TREND (Layer 7 — naya)
     v4 ki galti: BEPL ko 86 score diya. Par 5-saal ka record dekha to
     PAT Rs 350cr (FY22) se Rs 180cr (FY26) — AADHA ho gaya! Revenue
     5-yr CAGR -2.2%. Machine ne ye nahi dekha kyunki wo sirf 1 quarter
     dekhti thi.
     v6 fix: annual data se 5-saal ka revenue/PAT trend nikalta hai.
       • Trend UPAR + quarter achha  = asli compounder (bonus points)
       • Trend NEECHE + quarter achha = cyclical bounce (penalty + flag)
     Ye fark hi "quality" aur "trap" me farak karta hai.

  2️⃣ CASH QUALITY — CFO vs PAT (Layer 8 — naya)
     Sabse bada fraud detector. Profit Rs 180cr dikha rahe ho par cash
     sirf Rs 50cr aa raha? Matlab profit KAAGZI hai.
     v6 fix: cumulative CFO / cumulative PAT (3-5 saal).
       • > 0.8x  = cash asli hai ✅
       • 0.5-0.8 = thoda dhyan ⚠️
       • < 0.5x  = 🚩 CASH RED FLAG (bada penalty)

  Baaki sab v4 wala: fresh filter, liquidity filter, one-off detector,
  volume gating, HTML report, snapshot tracker.

Kaise chalayein:
    pip install --upgrade yfinance pandas
    python hbl_finder_v6.py --tickers universe_1000.txt --fresh 15
    python hbl_finder_v6.py --tickers universe_1000.txt --calendar
    python hbl_finder_v6.py --verify

⚠️ Educational screener — investment advice NAHI. CANDIDATES deta hai, TIPS nahi.
   Promoter %/pledge ab bhi Screener.in pe khud verify karna.
"""

import argparse
import os
import time
import warnings
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

import pandas as pd

warnings.filterwarnings("ignore")

try:
    import yfinance as yf
except ImportError:
    raise SystemExit("Pehle install karo:  pip install --upgrade yfinance pandas")

TRACKER_DIR = "tracker"
FALLBACK = ["BEPL.NS", "JUBLINGREA.NS", "SANGAMIND.NS", "DIXON.NS", "KAYNES.NS"]


# ------------------------------------------------------------------
def pick_row(df, names):
    if df is None or df.empty:
        return None
    for n in names:
        if n in df.index:
            s = df.loc[n].dropna()
            if len(s) > 0:
                return s
    return None


def growth(curr, prev):
    if curr is None or prev is None or pd.isna(curr) or pd.isna(prev) or prev == 0:
        return None
    if prev < 0 < curr:
        return 999.0
    return ((curr - prev) / abs(prev)) * 100


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def load_universe(path):
    if not path:
        return FALLBACK
    if not os.path.exists(path):
        raise SystemExit(f"❌ File nahi mili: {path}\n   universe_1000.txt isi folder me rakho.")
    seen, out = set(), []
    with open(path) as f:
        for line in f:
            t = line.strip()
            if t and not t.startswith("#") and t not in seen:
                seen.add(t)
                out.append(t)
    return out


def real_result_date(tk, q_end_date):
    """Asli announcement date. Return (age_days, source)."""
    try:
        ed = tk.get_earnings_dates(limit=8)
        if ed is not None and not ed.empty:
            idx = pd.to_datetime(ed.index)
            try:
                idx = idx.tz_localize(None)
            except (TypeError, AttributeError):
                pass
            past = [d for d in idx if d <= datetime.now()]
            if past:
                return (datetime.now() - max(past)).days, "exact"
    except Exception:
        pass
    if q_end_date is not None:
        try:
            qe = pd.to_datetime(q_end_date).tz_localize(None)
            age = (datetime.now() - (qe + pd.Timedelta(days=45))).days
            return (max(age, 0), "approx")
        except Exception:
            pass
    return None, "none"


def get_size_liquidity(tk, hist):
    mcap_cr = None
    try:
        fi = tk.fast_info
        mc = fi.get("marketCap") if hasattr(fi, "get") else getattr(fi, "market_cap", None)
        if mc:
            mcap_cr = mc / 1e7
    except Exception:
        pass
    turnover_cr = None
    try:
        if hist is not None and len(hist) >= 20:
            recent = hist.tail(20)
            turnover_cr = float((recent["Close"] * recent["Volume"]).mean()) / 1e7
    except Exception:
        pass
    return mcap_cr, turnover_cr


# ------------------------------------------------------------------
# NAYA #1 — 5-saal ka trend (BEPL wali galti ka fix)
# ------------------------------------------------------------------
def five_year_trend(tk):
    """
    Annual data se multi-saal trend. Return dict:
      rev_cagr, pat_cagr, years, trend_verdict, trend_score (-10 to +12)

    BEPL example: revenue CAGR -2.2%, PAT FY22 350 -> FY26 180.
    Ye function usko pakad leta hai.
    """
    out = {"rev_cagr": None, "pat_cagr": None, "years": 0,
           "trend": "❓ data nahi", "score": 0.0, "pat_peak_gap": None}
    try:
        a = tk.income_stmt
        if a is None or a.empty or a.shape[1] < 3:
            return out
        a = a.sort_index(axis=1, ascending=False)  # latest pehle

        rev = pick_row(a, ["Total Revenue", "Operating Revenue"])
        pat = pick_row(a, ["Net Income", "Net Income Common Stockholders",
                           "Net Income Continuous Operations"])
        if rev is None or pat is None or len(rev) < 3 or len(pat) < 3:
            return out

        n = min(len(rev), len(pat))
        out["years"] = n
        yrs = n - 1  # CAGR ke liye periods

        # CAGR (latest vs oldest available)
        r_new, r_old = float(rev.iloc[0]), float(rev.iloc[n - 1])
        p_new, p_old = float(pat.iloc[0]), float(pat.iloc[n - 1])
        if r_old > 0 and yrs > 0:
            out["rev_cagr"] = ((r_new / r_old) ** (1 / yrs) - 1) * 100
        if p_old > 0 and p_new > 0 and yrs > 0:
            out["pat_cagr"] = ((p_new / p_old) ** (1 / yrs) - 1) * 100
        elif p_old <= 0 < p_new:
            out["pat_cagr"] = 999.0  # loss se profit

        # PAT peak se kitna neeche (BEPL: peak 350, ab 180 = -49%)
        pat_vals = [float(x) for x in pat.iloc[:n] if not pd.isna(x)]
        if pat_vals:
            peak = max(pat_vals)
            if peak > 0:
                out["pat_peak_gap"] = ((p_new - peak) / peak) * 100

        rc, pc = out["rev_cagr"], out["pat_cagr"]
        gap = out["pat_peak_gap"]

        # ---- Verdict + score ----
        if rc is None:
            return out

        if pc == 999.0:
            out["trend"], out["score"] = "🔄 loss se profit (turnaround)", 6.0
        elif rc >= 12 and (pc or 0) >= 12:
            out["trend"], out["score"] = "🚀 COMPOUNDER (rev+PAT dono badh rahe)", 12.0
        elif rc >= 8 and (pc or 0) >= 5:
            out["trend"], out["score"] = "✅ healthy growth", 8.0
        elif rc >= 0 and (pc or 0) >= 0:
            out["trend"], out["score"] = "😐 flat/slow growth", 3.0
        elif rc < 0 and (pc or 0) < 0:
            out["trend"], out["score"] = "🚩 CYCLICAL BOUNCE (5-saal me rev+PAT GIRE)", -10.0
        else:
            out["trend"], out["score"] = "⚠️ mixed (ek badha ek gira)", -3.0

        # PAT peak se 35%+ neeche = extra warning (BEPL: -49%)
        if gap is not None and gap < -35 and out["score"] > -10:
            out["trend"] += f" | PAT peak se {gap:.0f}%"
            out["score"] -= 5.0
    except Exception:
        pass
    return out


# ------------------------------------------------------------------
# NAYA #2 — Cash quality (CFO vs PAT)
# ------------------------------------------------------------------
def cash_quality(tk):
    """
    Cumulative CFO / cumulative PAT (3-5 saal).
    Profit kaagzi hai ya cash asli aa raha — sabse bada fraud detector.
    Return: (ratio, verdict, score -12 to +8)
    """
    try:
        cf = tk.cashflow
        a = tk.income_stmt
        if cf is None or cf.empty or a is None or a.empty:
            return None, "❓ data nahi", 0.0

        cfo = pick_row(cf, ["Operating Cash Flow", "Total Cash From Operating Activities",
                            "Cash Flow From Continuing Operating Activities"])
        pat = pick_row(a, ["Net Income", "Net Income Common Stockholders",
                           "Net Income Continuous Operations"])
        if cfo is None or pat is None:
            return None, "❓ data nahi", 0.0

        n = min(len(cfo), len(pat), 5)
        if n < 2:
            return None, "❓ data kam", 0.0

        cfo_sum = float(sum(float(x) for x in cfo.iloc[:n] if not pd.isna(x)))
        pat_sum = float(sum(float(x) for x in pat.iloc[:n] if not pd.isna(x)))
        if pat_sum <= 0:
            return None, "❓ PAT negative", 0.0

        ratio = cfo_sum / pat_sum
        if ratio >= 1.0:
            return ratio, "💰 cash asli (CFO > PAT)", 8.0
        if ratio >= 0.8:
            return ratio, "✅ healthy cash", 6.0
        if ratio >= 0.5:
            return ratio, "⚠️ cash thoda kam", 1.0
        if ratio >= 0.2:
            return ratio, "🚩 CASH RED FLAG (profit kaagzi?)", -8.0
        return ratio, "🚩🚩 SEVERE — cash nahi aa raha", -12.0
    except Exception:
        return None, "❓ data nahi", 0.0


# ------------------------------------------------------------------
def analyze(ticker):
    tk = yf.Ticker(ticker)
    q = tk.quarterly_income_stmt
    if q is None or q.empty or q.shape[1] < 5:
        return None
    q = q.sort_index(axis=1, ascending=False)

    pat = pick_row(q, ["Net Income", "Net Income Common Stockholders",
                       "Net Income Continuous Operations"])
    rev = pick_row(q, ["Total Revenue", "Operating Revenue"])
    op = pick_row(q, ["Operating Income", "Total Operating Income As Reported", "EBIT"])
    if pat is None or rev is None or len(pat) < 5 or len(rev) < 5:
        return None

    age, date_src = real_result_date(tk, q.columns[0])

    pat_yoy = growth(pat.iloc[0], pat.iloc[4])
    pat_qoq = growth(pat.iloc[0], pat.iloc[1])
    rev_yoy = growth(rev.iloc[0], rev.iloc[4])
    op_yoy = growth(op.iloc[0], op.iloc[4]) if op is not None and len(op) >= 5 else None
    if pat_yoy is None or rev_yoy is None:
        return None

    hist = None
    try:
        hist = tk.history(period="6mo")
    except Exception:
        pass
    mcap_cr, turnover_cr = get_size_liquidity(tk, hist)

    # ---- L1: Earnings blast (max 30) ----
    score_e = (clamp((pat_yoy / 100) * 13, 0, 13)
               + clamp(((pat_qoq or 0) / 40) * 7, 0, 7)
               + clamp((rev_yoy / 25) * 10, 0, 10))
    blast = (pat_yoy >= 40 or pat_yoy == 999.0) and rev_yoy >= 10

    # ---- L2: One-off detector (-15) ----
    one_off, penalty = "❓ op data nahi", 0.0
    if op_yoy is not None:
        if pat_yoy >= 50 and op_yoy < max(15.0, pat_yoy * 0.4):
            one_off, penalty = "🚩 ONE-OFF SUSPECT", 15.0
        else:
            one_off = "✅ operations-driven"

    # ---- L3: Margin (max 7) ----
    score_m, opm_now = 0.0, None
    if op is not None and len(op) >= 5 and rev.iloc[0] and rev.iloc[4]:
        opm_now = (op.iloc[0] / rev.iloc[0]) * 100
        score_m = clamp((opm_now - (op.iloc[4] / rev.iloc[4]) * 100) * 1.4, 0, 7)

    # ---- L4: Debt (max 7) ----
    score_d, de = 3.5, None
    try:
        bs = tk.quarterly_balance_sheet
        debt = pick_row(bs, ["Total Debt", "Net Debt"])
        eq = pick_row(bs, ["Stockholders Equity", "Common Stock Equity",
                           "Total Equity Gross Minority Interest"])
        if debt is not None and eq is not None and eq.iloc[0]:
            de = debt.iloc[0] / eq.iloc[0]
            score_d = 7.0 if de < 0.3 else 5.0 if de < 0.7 else 2.5 if de < 1.0 else 0.0
    except Exception:
        pass

    # ---- L5: Ownership (max 10) — PROXY ----
    score_o, insider = 3.0, None
    try:
        mh = tk.major_holders
        if mh is not None and not mh.empty and "insidersPercentHeld" in getattr(mh, "index", []):
            insider = float(mh.loc["insidersPercentHeld"].iloc[0]) * 100
            score_o = 10.0 if insider >= 60 else 8.0 if insider >= 50 else 5.0 if insider >= 35 else 2.0
    except Exception:
        pass

    # ---- L6: Momentum + volume (max 14) ----
    score_mom, above_dma, vol_x, price, ret_3m = 0.0, None, None, None, None
    if hist is not None and len(hist) >= 60:
        close, vol = hist["Close"], hist["Volume"]
        price = float(close.iloc[-1])
        above_dma = price > close.rolling(50).mean().iloc[-1]
        v20, v90 = vol.tail(20).mean(), vol.mean()
        vol_x = (v20 / v90) if v90 else None
        ret_3m = ((price / close.iloc[-63]) - 1) * 100 if len(close) > 63 else None
        score_mom += 6.0 if above_dma else 0.0
        if vol_x and blast:
            score_mom += clamp((vol_x - 1.0) * 10, 0, 8)
        elif vol_x and vol_x >= 2.0:
            score_mom += 2.0

    # ---- L7: Freshness (max 20, stale = -12) ----
    if age is None:
        score_f, fv = 6.0, "❓ date nahi mili"
    elif age <= 15:
        score_f, fv = 20.0, "🎯 FRESH — window OPEN"
    elif age <= 45:
        score_f, fv = 14.0, "⏳ early drift"
    elif age <= 75:
        score_f, fv = 7.0, "🕐 mid drift"
    else:
        score_f, fv = -12.0, "💤 stale — window band"
    if date_src == "approx" and age is not None:
        fv += " (~approx)"

    # ---- L8 (NAYA): 5-saal trend (-15 to +12) ----
    tr = five_year_trend(tk)
    score_trend = tr["score"]

    # ---- L9 (NAYA): Cash quality (-12 to +8) ----
    cq_ratio, cq_verdict, score_cash = cash_quality(tk)

    total = round(max(0.0, score_e + score_m + score_d + score_o + score_mom
                      + score_f + score_trend + score_cash - penalty), 1)

    # Volume verdict
    if vol_x is None:
        vv = "—"
    elif vol_x >= 2.0:
        vv = "🔥 notice kiya" + ("" if blast else " (par earnings blast nahi)")
    elif vol_x >= 1.2:
        vv = "✅ healthy"
    elif vol_x >= 0.8:
        vv = "😐 flat"
    else:
        vv = "❄️ ignore kiya"

    # Quality tag — v6 ka asli output
    if score_trend >= 8 and score_cash >= 6:
        qtag = "⭐ QUALITY (trend upar + cash asli)"
    elif score_trend <= -8:
        qtag = "🚩 CYCLICAL TRAP (5-saal me gira)"
    elif score_cash <= -8:
        qtag = "🚩 CASH PROBLEM"
    elif score_trend >= 3 and score_cash >= 1:
        qtag = "😐 average"
    else:
        qtag = "⚠️ mixed signals"

    return {
        "Ticker": ticker.replace(".NS", ""),
        "HBL_Score": total,
        "Quality_Tag": qtag,
        "Freshness": fv,
        "Result_Age_Days": age if age is not None else "—",
        "Date_Source": date_src,
        "PAT_YoY%": "TURNAROUND" if pat_yoy == 999.0 else round(pat_yoy, 0),
        "PAT_QoQ%": "TURNAROUND" if (pat_qoq or 0) == 999.0 else (round(pat_qoq, 0) if pat_qoq is not None else "—"),
        "Rev_YoY%": round(rev_yoy, 0),
        "Blast": "✅" if blast else "❌",
        "OneOff_Check": one_off,
        # v6 naye columns
        "Trend_5yr": tr["trend"],
        "Rev_CAGR%": round(tr["rev_cagr"], 1) if tr["rev_cagr"] is not None else "—",
        "PAT_CAGR%": ("TURNAROUND" if tr["pat_cagr"] == 999.0
                      else (round(tr["pat_cagr"], 1) if tr["pat_cagr"] is not None else "—")),
        "PAT_vs_Peak%": round(tr["pat_peak_gap"], 0) if tr["pat_peak_gap"] is not None else "—",
        "CFO_PAT_x": round(cq_ratio, 2) if cq_ratio is not None else "—",
        "Cash_Quality": cq_verdict,
        # baaki
        "OPM_now%": round(opm_now, 1) if opm_now is not None else "—",
        "D/E": round(de, 2) if de is not None else "—",
        "Insider%": round(insider, 1) if insider is not None else "—",
        "MCap_Cr": round(mcap_cr, 0) if mcap_cr else "—",
        "Turnover_Cr": round(turnover_cr, 2) if turnover_cr else "—",
        "Above_50DMA": "✅" if above_dma else ("❌" if above_dma is False else "—"),
        "Vol_Spike_x": round(vol_x, 2) if vol_x else "—",
        "Vol_Verdict": vv,
        "Price": round(price, 1) if price else "—",
        "Ret_3M%": round(ret_3m, 1) if ret_3m is not None else "—",
        "Badge": "🔥 TURNAROUND" if (pat_yoy == 999.0 or (pat_qoq or 0) == 999.0) else "",
    }


# ------------------------------------------------------------------
def scan_parallel(universe, workers=5):
    rows, failed, done = [], 0, 0
    total = len(universe)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(analyze, t): t for t in universe}
        for fut in as_completed(futs):
            done += 1
            try:
                r = fut.result()
            except Exception:
                r = None
            if r:
                rows.append(r)
                if r["HBL_Score"] >= 60 or "QUALITY" in r["Quality_Tag"]:
                    print(f"  ⭐ [{done:>3}/{total}] {r['Ticker']:<13} {r['HBL_Score']:>5}  "
                          f"{r['Quality_Tag']:<38} {r['Freshness']}")
            else:
                failed += 1
            if done % 50 == 0:
                print(f"  ... {done}/{total} ({len(rows)} mile, {failed} skip)")
    return rows, failed


def apply_filters(df, min_mcap, min_turnover):
    before = len(df)
    mc = pd.to_numeric(df["MCap_Cr"], errors="coerce")
    to = pd.to_numeric(df["Turnover_Cr"], errors="coerce")
    keep = ((mc.isna()) | (mc >= min_mcap)) & ((to.isna()) | (to >= min_turnover))
    out = df[keep].copy()
    print(f"\n🧹 Liquidity filter: {before} → {len(out)} stocks "
          f"(mcap ≥ ₹{min_mcap}Cr, turnover ≥ ₹{min_turnover}Cr/din)")
    return out


def show_calendar(rows):
    df = pd.DataFrame([r for r in rows if r["Result_Age_Days"] != "—"])
    if df.empty:
        raise SystemExit("Result date data nahi mila.")
    df = df.sort_values("Result_Age_Days")
    exact_n = (df["Date_Source"] == "exact").sum()
    print(f"\n{'='*90}\n📅 RESULT CALENDAR  (exact date: {exact_n}/{len(df)})\n{'='*90}")
    for label, lo, hi in [("🎯 FRESH (0-15 din) — WINDOW OPEN", 0, 15),
                          ("⏳ EARLY DRIFT (16-45 din)", 16, 45),
                          ("🕐 MID DRIFT (46-75 din)", 46, 75),
                          ("💤 STALE (75+ din)", 76, 9999)]:
        sub = df[(df["Result_Age_Days"] >= lo) & (df["Result_Age_Days"] <= hi)]
        print(f"\n{label}   [{len(sub)} stocks]")
        if len(sub):
            print(sub.head(15)[["Ticker", "Result_Age_Days", "HBL_Score",
                                "Quality_Tag", "Blast"]].to_string(index=False))


# ------------------------------------------------------------------
def build_html(df, top, min_score, scanned, failed_n, fresh_days, min_mcap, min_turnover):
    today = datetime.now().strftime("%d %b %Y")
    flags = int((df["OneOff_Check"] == "🚩 ONE-OFF SUSPECT").sum())
    fresh_n = int(df["Freshness"].str.contains("FRESH", na=False).sum())
    quality_n = int(df["Quality_Tag"].str.contains("QUALITY", na=False).sum())
    cyclical_n = int(df["Quality_Tag"].str.contains("CYCLICAL TRAP", na=False).sum())
    cash_n = int(df["Cash_Quality"].str.contains("RED FLAG|SEVERE", na=False).sum())
    mode = f"FRESH {fresh_days}d" if fresh_days else "FULL SCAN"

    def rows(d):
        out = []
        for i, r in d.iterrows():
            sc = r["HBL_Score"]
            col = "var(--bull)" if sc >= 65 else ("var(--accent)" if sc >= 50 else "var(--muted)")
            qt = str(r["Quality_Tag"])
            qcol = ("var(--bull)" if "QUALITY" in qt else
                    "var(--bear)" if "TRAP" in qt or "CASH PROBLEM" in qt else "var(--muted)")
            fcol = ("var(--bull)" if "FRESH" in str(r["Freshness"])
                    else "var(--bear)" if "stale" in str(r["Freshness"]) else "var(--muted)")
            out.append(f"""<tr>
              <td class="mono muted">{i}</td>
              <td><b>{r['Ticker']}</b> {r['Badge']}</td>
              <td class="mono" style="color:{col};font-weight:700">{sc}</td>
              <td style="font-size:11px;color:{qcol}">{qt}</td>
              <td style="font-size:11px;color:{fcol}">{r['Freshness']}</td>
              <td class="mono">{r['PAT_YoY%']}</td>
              <td class="mono">{r['Rev_CAGR%']}</td>
              <td class="mono">{r['PAT_vs_Peak%']}</td>
              <td class="mono">{r['CFO_PAT_x']}x</td>
              <td style="text-align:center">{r['Blast']}</td>
              <td class="mono">{r['Vol_Spike_x']}x</td>
              <td class="mono">{r['Price']}</td>
            </tr>""")
        return "\n".join(out)

    return f"""<!DOCTYPE html><html lang="hi"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>HBL-Finder v6 — {today}</title><style>
:root{{--bg:#0A0F1E;--panel:#111A2E;--line:#1E2A44;--ink:#E8EDF7;--muted:#8B96AC;--accent:#FFB020;--bull:#16C784;--bear:#EA3943}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:var(--bg);color:var(--ink);font-family:'Inter',-apple-system,'Segoe UI',sans-serif;padding:24px 14px 48px;line-height:1.6}}
.wrap{{max-width:1250px;margin:0 auto}}
.mono{{font-family:'JetBrains Mono',ui-monospace,Menlo,monospace}}
.card{{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:20px;margin-bottom:14px}}
h1{{font-size:26px;letter-spacing:-.5px}}
h2{{font-size:14px;color:var(--accent);text-transform:uppercase;letter-spacing:1.5px;margin-bottom:12px}}
table{{width:100%;border-collapse:collapse;font-size:12px}}
th{{color:var(--muted);text-align:left;padding:8px 5px;border-bottom:1px solid var(--line);font-size:9.5px;text-transform:uppercase}}
td{{padding:8px 5px;border-bottom:1px solid var(--line)}}
tr:hover td{{background:rgba(255,176,32,.04)}}
.muted{{color:var(--muted)}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(115px,1fr));gap:14px}}
.kpi .l{{font-size:9.5px;color:var(--muted);text-transform:uppercase;letter-spacing:1px}}
.kpi .v{{font-size:23px;font-weight:800;margin-top:2px}}
.fix{{border:1px solid var(--bull);border-radius:14px;padding:18px;margin-bottom:14px;background:rgba(22,199,132,.05)}}
.fix h2{{color:var(--bull)}}
.warn{{border:1px solid var(--bear);border-radius:14px;padding:18px;margin-bottom:14px;background:rgba(234,57,67,.06)}}
.warn h2{{color:var(--bear)}}
ul{{padding-left:20px}}li{{margin-bottom:6px;font-size:13px}}
.badge{{display:inline-block;background:var(--accent);color:#1A1204;font-weight:800;padding:4px 12px;border-radius:999px;font-size:11px}}
.foot{{border-top:1px solid var(--line);padding-top:14px;font-size:12px;color:var(--muted)}}
.scroll{{overflow-x:auto}}
</style></head><body><div class="wrap">

<div class="card">
  <h1><span style="color:var(--accent)">₹</span> HBL-Finder <span class="muted mono" style="font-size:14px">v6.0 — Trend + Cash Quality</span></h1>
  <div class="muted">{today} · PEAD Screen · NSE · <span class="badge">{mode}</span></div>
</div>

<div class="card"><h2>Scan Summary</h2><div class="kpis">
  <div class="kpi"><div class="l">Scanned</div><div class="v mono">{scanned}</div></div>
  <div class="kpi"><div class="l">Filter baad</div><div class="v mono">{len(df)}</div></div>
  <div class="kpi"><div class="l">🎯 Fresh</div><div class="v mono" style="color:var(--bull)">{fresh_n}</div></div>
  <div class="kpi"><div class="l">⭐ Quality</div><div class="v mono" style="color:var(--bull)">{quality_n}</div></div>
  <div class="kpi"><div class="l">🚩 Cyclical trap</div><div class="v mono" style="color:var(--bear)">{cyclical_n}</div></div>
  <div class="kpi"><div class="l">🚩 Cash problem</div><div class="v mono" style="color:var(--bear)">{cash_n}</div></div>
  <div class="kpi"><div class="l">🚩 One-off</div><div class="v mono" style="color:var(--bear)">{flags}</div></div>
</div></div>

<div class="fix"><h2>✅ v6 me kya naya — BEPL research se seekha</h2><ul>
<li><b>5-saal trend (Layer 8):</b> v4 ne BEPL ko 86 diya, par 5-saal me PAT Rs 350cr→180cr (AADHA) tha aur revenue CAGR -2.2%. Ab machine ye khud pakadti hai — "🚩 CYCLICAL BOUNCE" tag ke saath, -10 penalty.</li>
<li><b>Cash quality (Layer 9):</b> cumulative CFO ÷ PAT. Profit kaagzi hai ya cash asli aa raha — sabse bada fraud detector. &lt;0.5x = 🚩 red flag.</li>
<li><b>Quality Tag:</b> ab har stock pe saaf label — ⭐ QUALITY (trend upar + cash asli) vs 🚩 CYCLICAL TRAP vs 🚩 CASH PROBLEM.</li>
<li><b>PAT vs Peak:</b> abhi ka profit apne 5-saal ke peak se kitna neeche hai. -35% se zyada = extra warning.</li>
</ul></div>

<div class="card"><h2>🏆 Candidates (Score ≥ {min_score})</h2><div class="scroll"><table>
<tr><th>#</th><th>Stock</th><th>Score</th><th>Quality Tag</th><th>Freshness</th><th>PAT YoY%</th><th>Rev CAGR%</th><th>PAT vs Peak%</th><th>CFO/PAT</th><th>Blast</th><th>Vol</th><th>Price</th></tr>
{rows(top) if len(top) else '<tr><td colspan="12" class="muted">Koi candidate nahi — --min-score kam karo. (Ye machine ka SAHI jawab bhi ho sakta hai!)</td></tr>'}
</table></div></div>

<div class="warn"><h2>🚩 Padhne ka tareeka</h2><ul>
<li><b>⭐ QUALITY tag dhundo</b> — trend upar + cash asli. Yahi asli compounder hote hain.</li>
<li><b>🚩 CYCLICAL TRAP</b> = quarter achha par 5-saal me gira. Ye BEPL jaisa case hai — sasta lagta hai par cycle pe depend.</li>
<li><b>CFO/PAT &lt; 0.5x</b> = profit kaagzi ho sakta hai. Result PDF + cash flow statement khud dekho.</li>
<li><b>Promoter %/pledge:</b> Yahoo ka Insider% GALAT hai — Screener.in pe khud verify karo.</li>
<li><b>Score ≠ guarantee.</b> Position max 5-10%, stop-loss pehle se.</li>
</ul></div>

<div class="card foot">⚠️ Educational screener — investment advice NAHI. SEBI-registered nahi. Data: Yahoo Finance. Past pattern future ki guarantee nahi deta.</div>

</div></body></html>"""


# ------------------------------------------------------------------
def save_snapshot(df):
    os.makedirs(TRACKER_DIR, exist_ok=True)
    p = os.path.join(TRACKER_DIR, f"snapshot_{datetime.now():%Y-%m-%d}.csv")
    cols = ["Ticker", "HBL_Score", "Price", "Quality_Tag", "Vol_Spike_x",
            "Result_Age_Days", "Blast", "OneOff_Check", "CFO_PAT_x"]
    df[[c for c in cols if c in df.columns]].to_csv(p, index=False)
    return p


def verify_snapshots():
    if not os.path.isdir(TRACKER_DIR):
        raise SystemExit("Koi snapshot nahi. Pehle ek scan chalao.")
    snaps = sorted(f for f in os.listdir(TRACKER_DIR) if f.startswith("snapshot_"))
    if not snaps:
        raise SystemExit("Koi snapshot nahi. Pehle ek scan chalao.")

    for s in snaps:
        date = s.replace("snapshot_", "").replace(".csv", "")
        age = (datetime.now() - datetime.strptime(date, "%Y-%m-%d")).days
        old = pd.read_csv(os.path.join(TRACKER_DIR, s))
        old = old[pd.to_numeric(old["Price"], errors="coerce").notna()]
        if old.empty:
            continue
        print(f"\n{'='*80}\n📓 SNAPSHOT {date}  ({age} din purana)\n{'='*80}")
        if age < 30:
            print("   ⏳ Abhi naya hai — PEAD ko 3-4 mahine chahiye.")
            continue

        def fetch(r):
            try:
                now = float(yf.Ticker(f"{r['Ticker']}.NS").history(period="5d")["Close"].iloc[-1])
                return {"Ticker": r["Ticker"], "Score": r["HBL_Score"],
                        "Tag": str(r.get("Quality_Tag", ""))[:22],
                        "Entry": float(r["Price"]), "Now": round(now, 1),
                        "Return%": round(((now - float(r["Price"])) / float(r["Price"])) * 100, 1)}
            except Exception:
                return None

        rows = []
        with ThreadPoolExecutor(max_workers=6) as ex:
            for f in as_completed([ex.submit(fetch, r) for _, r in old.iterrows()]):
                v = f.result()
                if v:
                    rows.append(v)
        if not rows:
            print("   Data nahi mila.")
            continue

        res = pd.DataFrame(rows)
        print(res.sort_values("Score", ascending=False).head(12).to_string(index=False))
        hi, lo = res[res["Score"] >= 65]["Return%"], res[res["Score"] < 50]["Return%"]
        print("\n   📊 SCORE ne kaam kiya?")
        if len(hi):
            print(f"      Score 65+ : avg {hi.mean():+.1f}%  ({len(hi)} stocks, {(hi>0).sum()} chale)")
        if len(lo):
            print(f"      Score <50 : avg {lo.mean():+.1f}%  ({len(lo)} stocks)")
        if len(hi) and len(lo):
            edge = hi.mean() - lo.mean()
            print(f"      {'✅' if edge > 0 else '❌'} EDGE: {edge:+.1f}%")

        # v6: quality tag ka bhi test
        q = res[res["Tag"].str.contains("QUALITY", na=False)]["Return%"]
        c = res[res["Tag"].str.contains("CYCLICAL", na=False)]["Return%"]
        if len(q) and len(c):
            print(f"\n   ⭐ QUALITY tag  : avg {q.mean():+.1f}%  ({len(q)} stocks)")
            print(f"   🚩 CYCLICAL tag : avg {c.mean():+.1f}%  ({len(c)} stocks)")
            print(f"      {'✅ Quality tag kaam kar raha' if q.mean() > c.mean() else '❌ Tag tuning chahiye'}")
        print("      (15-20 predictions ke baad hi bharosa karo)")


# ------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="HBL-Finder v6 — trend + cash quality")
    ap.add_argument("--tickers")
    ap.add_argument("--min-score", type=float, default=55.0)
    ap.add_argument("--fresh", type=int, metavar="DAYS")
    ap.add_argument("--min-mcap", type=float, default=500.0)
    ap.add_argument("--min-turnover", type=float, default=2.0)
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--calendar", action="store_true")
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args()

    if args.verify:
        verify_snapshots()
        return

    universe = load_universe(args.tickers)
    print(f"🔎 HBL-Finder v6 — {len(universe)} stocks, {args.workers} threads")
    print(f"🆕 Naya: 5-saal trend + cash quality (CFO/PAT) check")
    if args.fresh:
        print(f"🎯 FRESH MODE: sirf {args.fresh} din ke andar wale results")
    print("⏱️  v6 zyada data laata hai — thoda slow hai, sabar rakho\n")

    t0 = time.time()
    rows, failed = scan_parallel(universe, args.workers)
    print(f"\n⏱️  {time.time()-t0:.0f}s me {len(rows)} scan hue ({failed} skip)")
    if not rows:
        raise SystemExit("❌ Data nahi mila. Internet check karo.")

    if args.calendar:
        show_calendar(rows)
        return

    df_all = pd.DataFrame(rows)
    scanned = len(df_all)
    df = apply_filters(df_all, args.min_mcap, args.min_turnover)

    if args.fresh:
        before = len(df)
        ages = pd.to_numeric(df["Result_Age_Days"], errors="coerce")
        df = df[ages.notna() & (ages <= args.fresh)]
        print(f"🎯 Fresh filter: {before} → {len(df)}")
        if df.empty:
            print("\n😴 Koi fresh result nahi — abhi shikaar ka mausam nahi hai."
                  "\n   Ye machine ka SAHI jawab hai, failure nahi!")
            return

    df = df.sort_values("HBL_Score", ascending=False).reset_index(drop=True)
    df.index += 1
    df.to_csv("hbl_finder_results.csv", index_label="Rank")
    top = df[df["HBL_Score"] >= args.min_score]

    html_path = f"hbl_report_{datetime.now():%Y-%m-%d}.html"
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(build_html(df, top, args.min_score, scanned, failed, args.fresh,
                           args.min_mcap, args.min_turnover))
    snap = save_snapshot(df)

    print(f"\n{'='*95}\n🏆 {len(top)} CANDIDATES (Score ≥ {args.min_score})\n{'='*95}")
    if len(top):
        print(top[["Ticker", "HBL_Score", "Quality_Tag", "Rev_CAGR%",
                   "PAT_vs_Peak%", "CFO_PAT_x", "Blast", "Price"]].head(15).to_string())
        # v6 highlight
        q = top[top["Quality_Tag"].str.contains("QUALITY", na=False)]
        if len(q):
            print(f"\n⭐ QUALITY wale (trend upar + cash asli): {', '.join(q['Ticker'].tolist())}")
        c = top[top["Quality_Tag"].str.contains("CYCLICAL TRAP", na=False)]
        if len(c):
            print(f"🚩 CYCLICAL TRAP (5-saal me gire): {', '.join(c['Ticker'].tolist())}")
    else:
        print("Koi nahi — --min-score kam karo.")

    print(f"\n📄 HTML : {html_path}   <- BROWSER ME KHOLO")
    print(f"💾 CSV  : hbl_finder_results.csv")
    print(f"📓 Snap : {snap}  (mat delete karna!)")
    print("\n⚠️  Promoter %/pledge Screener.in pe khud verify karo.")


import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders

def send_email_report():
    sender = os.environ.get('SENDER_EMAIL')
    password = os.environ.get('EMAIL_PASSWORD')
    receiver = os.environ.get('RECEIVER_EMAIL')
    
    if not sender or not password or not receiver:
        print("❌ Email credentials missing!")
        return

    msg = MIMEMultipart('alternative')
    msg['From'] = sender
    msg['To'] = receiver
    msg['Subject'] = '🔥 Today HBL Best Stock Pick & Scan Report'

    # Finding generated HTML report
    html_file = None
    for f in os.listdir('.'):
        if f.startswith('hbl_report_') and f.endswith('.html'):
            html_file = f
            break

    html_content = ""
    if html_file and os.path.exists(html_file):
        with open(html_file, 'r', encoding='utf-8') as f:
            html_content = f.read()
    else:
        html_content = "<h2>Daily HBL Scan Complete!</h2><p>Check attached CSV files for full details.</p>"

    # Attach HTML body so it displays directly in Gmail
    msg.attach(MIMEText(html_content, 'html'))

    # Attach CSV Files for Backup
    for file_name in os.listdir('.'):
        if file_name.endswith('.csv'):
            try:
                with open(file_name, 'rb') as attachment:
                    part = MIMEBase('application', 'octet-stream')
                    part.set_payload(attachment.read())
                    encoders.encode_base64(part)
                    part.add_header('Content-Disposition', f'attachment; filename={file_name}')
                    msg.attach(part)
                    print(f"✅ Attached file: {file_name}")
            except Exception as e:
                print(f"❌ Could not attach {file_name}: {e}")
try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(sender, password)
        server.sendmail(sender, receiver, msg.as_string())
        server.quit()
        print("✅ Stylish HTML Email with attachments successfully sent!")
    except Exception as e:
        print(f"❌ Failed to send email: {e}")

if __name__ == "__main__":
    main()
    send_email_report()
    
