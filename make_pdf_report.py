"""
HBL-FINDER — PDF REPORT GENERATOR  v1.0
========================================
Kya karta hai:
  hbl_finder_results.csv padh kar ek professional PDF report banata hai —
  top candidates ka poora deep-dive, imandaari ke saath.

Report me 3 alag section (ye sabse zaroori baat):
  1. 🎯 FRESH candidates    — drift window OPEN, asli mauka
  2. 🕐 Mid-drift scorers   — score achha par window aadhi band
  3. ⚠️ TRAPS               — score chamak raha par setup jhootha
                              (volume bina earnings, ya one-off profit)

Kyun 3 section? Kyunki ek hi list me sab daalna = jhooth. Score 85 wala
stock agar 63 din purana hai to wo "top pick" nahi hai — mauka mar chuka.

Kaise chalayein:
    pip install reportlab pandas
    python make_pdf_report.py                    # top 10
    python make_pdf_report.py --top 20           # top 20
    python make_pdf_report.py --csv purani.csv   # kisi aur CSV se

Output: HBL_Report_YYYY-MM-DD.pdf

⚠️ Ye educational report hai — investment advice NAHI. CANDIDATES, TIPS nahi.
"""

import argparse
import os
from datetime import datetime

import pandas as pd

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (PageBreak, Paragraph, SimpleDocTemplate,
                                    Spacer, Table, TableStyle)
except ImportError:
    raise SystemExit("Pehle install karo:  pip install reportlab pandas")

# ---- Colors (HTML report se match) ----
BG = colors.HexColor("#0A0F1E")
PANEL = colors.HexColor("#111A2E")
LINE = colors.HexColor("#1E2A44")
INK = colors.HexColor("#E8EDF7")
MUTED = colors.HexColor("#8B96AC")
ACCENT = colors.HexColor("#FFB020")
BULL = colors.HexColor("#16C784")
BEAR = colors.HexColor("#EA3943")


def styles():
    s = getSampleStyleSheet()
    return {
        "h1": ParagraphStyle("h1", parent=s["Title"], fontSize=22, textColor=ACCENT,
                             spaceAfter=4, alignment=TA_CENTER),
        "sub": ParagraphStyle("sub", parent=s["Normal"], fontSize=9, textColor=MUTED,
                              alignment=TA_CENTER, spaceAfter=14),
        "h2": ParagraphStyle("h2", parent=s["Heading2"], fontSize=13, textColor=ACCENT,
                             spaceBefore=14, spaceAfter=6),
        "h3": ParagraphStyle("h3", parent=s["Heading3"], fontSize=11, textColor=INK,
                             spaceBefore=8, spaceAfter=3),
        "body": ParagraphStyle("body", parent=s["Normal"], fontSize=9, textColor=INK,
                               leading=13, spaceAfter=4),
        "muted": ParagraphStyle("muted", parent=s["Normal"], fontSize=8, textColor=MUTED,
                                leading=11, spaceAfter=3),
        "warn": ParagraphStyle("warn", parent=s["Normal"], fontSize=8.5, textColor=BEAR,
                               leading=12, spaceAfter=3),
        "good": ParagraphStyle("good", parent=s["Normal"], fontSize=8.5, textColor=BULL,
                               leading=12, spaceAfter=3),
    }


def bg_page(canvas, doc):
    """Har page pe dark background + footer."""
    canvas.saveState()
    canvas.setFillColor(BG)
    canvas.rect(0, 0, A4[0], A4[1], fill=1, stroke=0)
    canvas.setFillColor(MUTED)
    canvas.setFont("Helvetica", 7)
    canvas.drawString(15 * mm, 10 * mm,
                      "Educational research only - NOT investment advice - Not SEBI registered")
    canvas.drawRightString(A4[0] - 15 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


def num(v, suffix=""):
    if v is None or (isinstance(v, str) and v.strip() in ("", "-", "—")):
        return "-"
    return f"{v}{suffix}"


def stock_table(df, cols_spec):
    """cols_spec: [(header, csv_col), ...]"""
    data = [[Paragraph(f"<b>{h}</b>", ParagraphStyle("th", fontSize=7, textColor=MUTED))
             for h, _ in cols_spec]]
    for _, r in df.iterrows():
        row = []
        for _, c in cols_spec:
            v = r.get(c, "-")
            v = "-" if pd.isna(v) else str(v)
            # emoji hata do (reportlab ke default font me nahi hain)
            v = "".join(ch for ch in v if ord(ch) < 0x2000).strip()
            row.append(Paragraph(v, ParagraphStyle("td", fontSize=7.2, textColor=INK, leading=9)))
        data.append(row)

    t = Table(data, repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PANEL),
        ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#0E1526")),
        ("GRID", (0, 0), (-1, -1), 0.4, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def deep_dive(r, st):
    """Ek stock ka poora scorecard — imandaari ke saath."""
    out = []
    tick = r["Ticker"]
    score = r["HBL_Score"]
    verdict = ("STRONG CANDIDATE" if score >= 70 else
               "WATCHLIST" if score >= 55 else "AVERAGE")

    out.append(Paragraph(f"{tick} &nbsp;&nbsp;<font color='#FFB020'>Score {score}/100 - {verdict}</font>", st["h3"]))

    # Numbers table
    rows = [
        ["PAT YoY", num(r.get("PAT_YoY%"), "%"), "Revenue YoY", num(r.get("Rev_YoY%"), "%")],
        ["PAT QoQ", num(r.get("PAT_QoQ%"), "%"), "Op. Margin", num(r.get("OPM_now%"), "%")],
        ["Debt/Equity", num(r.get("D/E")), "Insider % (proxy)", num(r.get("Insider%"), "%")],
        ["Market Cap", num(r.get("MCap_Cr"), " Cr"), "Turnover/din", num(r.get("Turnover_Cr"), " Cr")],
        ["Price", num(r.get("Price")), "3M Return", num(r.get("Ret_3M%"), "%")],
        ["Volume spike", num(r.get("Vol_Spike_x"), "x"), "Result age", num(r.get("Result_Age_Days"), " din")],
    ]
    t = Table([[Paragraph(f"<font color='#8B96AC' size=7>{c}</font>" if i % 2 == 0
                          else f"<font size=8>{c}</font>", st["body"]) for i, c in enumerate(row)]
               for row in rows], colWidths=[32 * mm, 28 * mm, 32 * mm, 28 * mm], hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#0E1526")),
        ("GRID", (0, 0), (-1, -1), 0.3, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    out.append(t)
    out.append(Spacer(1, 4))

    # Verdict lines — machine kya keh rahi hai
    blast = str(r.get("Blast", ""))
    oneoff = str(r.get("OneOff_Check", ""))
    vv = str(r.get("Vol_Verdict", ""))
    fresh = str(r.get("Freshness", ""))

    if "SUSPECT" in oneoff:
        out.append(Paragraph("[!] ONE-OFF SUSPECT - profit tax/other income ke jugaad se ho sakta hai. "
                             "Result PDF me 'Exceptional Items' zaroor dhundo.", st["warn"]))
    if "\u2705" in blast or blast.strip() == "":
        pass
    if "notice kiya" in vv and "blast nahi" in vv:
        out.append(Paragraph("[!] Volume to bhaaga par earnings blast nahi - ye news/deal ka shor ho sakta hai, "
                             "PEAD nahi. Kyun bhaaga, wo pata karo.", st["warn"]))
    if "ignore kiya" in vv:
        out.append(Paragraph("[!] Volume thanda - numbers achhe hain par market ne bhaav nahi diya. "
                             "Bina bade players ke drift nahi banta.", st["warn"]))
    if "stale" in fresh:
        out.append(Paragraph("[!] STALE - drift window band ho chuki. Score chahe kitna ho, mauka mar chuka.", st["warn"]))
    if "FRESH" in fresh:
        out.append(Paragraph("[OK] FRESH - drift window OPEN. Yahi asli shikaar zone hai.", st["good"]))
    if "approx" in fresh:
        out.append(Paragraph("Note: result date anumaan hai (quarter-end + 45 din). Yahoo ne asli "
                             "announcement date nahi di - NSE pe khud confirm karo.", st["muted"]))

    out.append(Paragraph("<b>Khud verify karo:</b> Screener.in pe exact promoter % + pledge (upar wala Insider% "
                         "proxy hai, galat hai) - result PDF me exceptional items - con-call me growth repeat "
                         "hoga ya one-time tha.", st["muted"]))
    out.append(Spacer(1, 8))
    return out


def build(csv_path, top_n, out_path):
    df = pd.read_csv(csv_path)
    st = styles()
    doc = SimpleDocTemplate(out_path, pagesize=A4,
                            leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=15 * mm, bottomMargin=18 * mm,
                            title="HBL-Finder Report")
    S = []
    today = datetime.now().strftime("%d %b %Y")

    # ---------- Header ----------
    S.append(Paragraph("HBL-FINDER REPORT", st["h1"]))
    S.append(Paragraph(f"Post-Earnings Drift (PEAD) Screen &nbsp;|&nbsp; NSE &nbsp;|&nbsp; {today}", st["sub"]))

    # ---------- Summary ----------
    fresh = df[df["Freshness"].str.contains("FRESH", na=False)]
    mid = df[df["Freshness"].str.contains("mid drift", na=False)]
    stale = df[df["Freshness"].str.contains("stale", na=False)]
    flags = df[df["OneOff_Check"].str.contains("SUSPECT", na=False)]
    blast_yes = df[df["Blast"] == "✅"] if "Blast" in df.columns else pd.DataFrame()

    summary = [
        ["Total scanned (filters ke baad)", str(len(df))],
        ["FRESH - drift window OPEN", str(len(fresh))],
        ["Mid drift - window aadhi band", str(len(mid))],
        ["Stale - window band", str(len(stale))],
        ["Earnings blast (PAT 40%+ & Rev 10%+)", str(len(blast_yes))],
        ["One-off suspects pakde", str(len(flags))],
    ]
    t = Table([[Paragraph(f"<font size=8 color='#8B96AC'>{a}</font>", st["body"]),
                Paragraph(f"<font size=10><b>{b}</b></font>", st["body"])] for a, b in summary],
              colWidths=[100 * mm, 20 * mm], hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), PANEL),
        ("GRID", (0, 0), (-1, -1), 0.3, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    S.append(Paragraph("SCAN SUMMARY", st["h2"]))
    S.append(t)

    # ---------- Section 1: FRESH ----------
    S.append(Paragraph("SECTION 1: FRESH CANDIDATES - window OPEN", st["h2"]))
    if len(fresh):
        S.append(Paragraph("Ye wo stocks hain jinka result naya hai - PEAD ki drift window abhi khuli hai. "
                           "Asli mauka yahi hai. Neeche har ek ka deep-dive.", st["body"]))
        f = fresh.sort_values("HBL_Score", ascending=False).head(top_n)
        S.append(Spacer(1, 4))
        S.append(stock_table(f, [("Stock", "Ticker"), ("Score", "HBL_Score"), ("PAT YoY%", "PAT_YoY%"),
                                 ("Rev YoY%", "Rev_YoY%"), ("Blast", "Blast"), ("Vol x", "Vol_Spike_x"),
                                 ("D/E", "D/E"), ("Turnover Cr", "Turnover_Cr"), ("Price", "Price")]))
        S.append(PageBreak())
        S.append(Paragraph("FRESH CANDIDATES - DEEP DIVE", st["h2"]))
        for _, r in f.head(min(6, len(f))).iterrows():
            S.extend(deep_dive(r, st))
    else:
        S.append(Paragraph("Koi FRESH candidate nahi mila.", st["body"]))
        S.append(Paragraph("Ye machine ka SAHI jawab hai, failure nahi. Result season me hi fresh naam milte hain. "
                           "Jo screener har din 20 naam thok deta hai, wo paisa khaata hai.", st["good"]))

    # ---------- Section 2: Mid-drift ----------
    S.append(PageBreak())
    S.append(Paragraph("SECTION 2: MID-DRIFT HIGH SCORERS - window aadhi band", st["h2"]))
    S.append(Paragraph("In ka score achha hai par result purana ho chuka - drift ka bada hissa nikal chuka hoga. "
                       "Padhne/seekhne ke liye, entry ke liye nahi. Late entry = kam upside, zyada risk.", st["body"]))
    if len(mid):
        m = mid.sort_values("HBL_Score", ascending=False).head(top_n)
        S.append(Spacer(1, 4))
        S.append(stock_table(m, [("Stock", "Ticker"), ("Score", "HBL_Score"), ("Age din", "Result_Age_Days"),
                                 ("PAT YoY%", "PAT_YoY%"), ("Rev YoY%", "Rev_YoY%"), ("Blast", "Blast"),
                                 ("Vol x", "Vol_Spike_x"), ("3M Ret%", "Ret_3M%"), ("Price", "Price")]))
    else:
        S.append(Paragraph("Koi mid-drift stock nahi.", st["muted"]))

    # ---------- Section 3: TRAPS ----------
    S.append(PageBreak())
    S.append(Paragraph("SECTION 3: TRAPS - score chamak raha, setup jhootha", st["h2"]))
    S.append(Paragraph("Ye sabse zaroori section hai. Ye stocks kisi bhi aam screener me 'top pick' dikhte - "
                       "par inka setup toota hua hai. Machine ne pakad liya.", st["body"]))

    traps = []
    if "Vol_Verdict" in df.columns:
        noise = df[df["Vol_Verdict"].str.contains("blast nahi", na=False)].head(5)
        for _, r in noise.iterrows():
            traps.append([r["Ticker"], str(r["HBL_Score"]), "Volume bhaaga par earnings blast nahi - news ka shor"])
    for _, r in flags.sort_values("HBL_Score", ascending=False).head(5).iterrows():
        traps.append([r["Ticker"], str(r["HBL_Score"]), "One-off suspect - profit operations se nahi aaya"])
    if len(stale):
        for _, r in stale.sort_values("HBL_Score", ascending=False).head(3).iterrows():
            traps.append([r["Ticker"], str(r["HBL_Score"]), "Stale - drift window band, mauka mar chuka"])

    if traps:
        t = Table([[Paragraph("<b>Stock</b>", st["muted"]), Paragraph("<b>Score</b>", st["muted"]),
                    Paragraph("<b>Kyun trap hai</b>", st["muted"])]] +
                  [[Paragraph(a, st["body"]), Paragraph(b, st["body"]), Paragraph(c, st["body"])]
                   for a, b, c in traps],
                  colWidths=[28 * mm, 18 * mm, 124 * mm], hAlign="LEFT", repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), PANEL),
            ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#1A0E12")),
            ("GRID", (0, 0), (-1, -1), 0.4, BEAR),
            ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        S.append(Spacer(1, 4))
        S.append(t)
    else:
        S.append(Paragraph("Koi obvious trap nahi mila is scan me.", st["muted"]))

    # ---------- Rules ----------
    S.append(Paragraph("ENTRY SE PEHLE - HAR BAAR", st["h2"]))
    for line in [
        "1. Screener.in pe exact promoter % + pledge dekho. Is report ka Insider% Yahoo ka PROXY hai aur GALAT hai "
        "(Sangam me 80% dikhata hai, asli 70.52%). Pledge to hai hi nahi.",
        "2. Result PDF kholo - 'Exceptional Items' aur 'Other Income' dhundo. Wahan se profit aaya = story jhoothi.",
        "3. Con-call padho/suno - growth repeat hoga ya one-time order tha?",
        "4. Position size: ek stock me capital ka max 5-10%. 10 candidates me se 3-4 hi chalte hain.",
        "5. Stop-loss pehle se likho: 50-DMA break ya 12-15% - jo pehle aaye.",
        "6. Exit plan: 4-5 mahine time-based, ya trailing stop.",
    ]:
        S.append(Paragraph(line, st["body"]))

    # ---------- Disclaimer ----------
    S.append(Spacer(1, 10))
    d = Table([[Paragraph(
        "<b>DISCLAIMER:</b> Ye educational research hai, investment advice NAHI. Ye tool aur iska banane wala "
        "SEBI-registered advisor nahi hai. Yahan koi buy/sell tip nahi hai - sirf research CANDIDATES hain. "
        "Data Yahoo Finance se hai aur galat ho sakta hai (promoter % ka proxy, result date ka anumaan). "
        "Past pattern future ki guarantee nahi deta. Har naam khud verify karo. Apne paise ki zimmedari aapki hai.",
        ParagraphStyle("disc", fontSize=7.5, textColor=MUTED, leading=10))]],
        colWidths=[170 * mm])
    d.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), PANEL),
                           ("BOX", (0, 0), (-1, -1), 0.5, LINE),
                           ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                           ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8)]))
    S.append(d)

    doc.build(S, onFirstPage=bg_page, onLaterPages=bg_page)
    return out_path, len(fresh), len(mid), len(flags)


def main():
    ap = argparse.ArgumentParser(description="HBL-Finder PDF report banao")
    ap.add_argument("--csv", default="hbl_finder_results.csv")
    ap.add_argument("--top", type=int, default=10)
    args = ap.parse_args()

    if not os.path.exists(args.csv):
        raise SystemExit(f"❌ {args.csv} nahi mili. Pehle scan chalao (RUN_HBL.bat me [2] ya [3]).")

    out = f"HBL_Report_{datetime.now():%Y-%m-%d}.pdf"
    print(f"📄 PDF ban rahi hai {args.csv} se...")
    path, nf, nm, ntrap = build(args.csv, args.top, out)
    print(f"\n✅ Ho gaya: {path}")
    print(f"   Section 1 - FRESH candidates : {nf}")
    print(f"   Section 2 - Mid-drift        : {nm}")
    print(f"   Section 3 - One-off traps    : {ntrap}")
    print("\n⚠️  Candidates hain, tips nahi. Screener.in pe verify karo.")


if __name__ == "__main__":
    main()
