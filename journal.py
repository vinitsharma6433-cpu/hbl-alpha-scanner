"""DECISION JOURNAL"""
import argparse, os
from datetime import datetime
import pandas as pd
try: import yfinance as yf
except ImportError: yf=None
J="journal.csv"; C=["date","ticker","action","score","price","why","stop"]
def load(): return pd.read_csv(J) if os.path.exists(J) else pd.DataFrame(columns=C)
def main():
    ap=argparse.ArgumentParser(); s=ap.add_subparsers(dest="cmd")
    a=s.add_parser("add"); a.add_argument("ticker"); a.add_argument("--action",required=True)
    a.add_argument("--score",required=True); a.add_argument("--price",required=True)
    a.add_argument("--why",required=True); a.add_argument("--stop",default="")
    s.add_parser("list"); s.add_parser("review"); args=ap.parse_args()
    if args.cmd=="add":
        df=load(); row={"date":datetime.now().strftime("%Y-%m-%d"),"ticker":args.ticker.upper(),
            "action":args.action.upper(),"score":args.score,"price":args.price,"why":args.why,"stop":args.stop}
        df=pd.concat([df,pd.DataFrame([row])],ignore_index=True); df.to_csv(J,index=False)
        print(f"\n[OK] {row['ticker']} - {row['action']} @ Rs {row['price']}")
        print(f"     Wajah: {row['why']}\n     Total: {len(df)} entries")
        if args.action.upper()=="BUY" and not args.stop: print("\n  [!] Stop-loss nahi likha! Bina stop = jua.")
    elif args.cmd=="list":
        df=load()
        if df.empty: print("\nJournal khali."); return
        print(f"\n{'='*80}\nDECISION JOURNAL - {len(df)} entries\n{'='*80}")
        for act in ["BUY","WATCH","SKIP"]:
            sub=df[df["action"]==act]
            if len(sub):
                print(f"\n  {act} ({len(sub)}):")
                for _,r in sub.iterrows(): print(f"    {r['date']}  {r['ticker']:<12} score {r['score']:<6} @Rs{r['price']:<9} {r['why']}")
        print(f"\n3 mahine baad: python journal.py review")
    elif args.cmd=="review":
        if yf is None: raise SystemExit("pip install yfinance")
        df=load()
        if df.empty: raise SystemExit("Journal khali.")
        rows=[]
        for _,r in df.iterrows():
            age=(datetime.now()-pd.to_datetime(r["date"])).days
            if age<30: continue
            try:
                now=float(yf.Ticker(f"{r['ticker']}.NS").history(period="5d")["Close"].iloc[-1])
                rows.append({"ticker":r["ticker"],"action":r["action"],"score":float(r["score"]),
                    "entry":float(r["price"]),"now":round(now,1),"return":round((now-float(r["price"]))/float(r["price"])*100,1)})
            except: pass
        if not rows: print("\n  Koi entry 30 din purani nahi."); return
        res=pd.DataFrame(rows); print("\n"+res.to_string(index=False))
        b=res[res["action"]=="BUY"]["return"]; sk=res[res["action"]=="SKIP"]["return"]
        if len(b): print(f"\n  BUY  avg {b.mean():+.1f}%")
        if len(sk): print(f"  SKIP avg {sk.mean():+.1f}%")
    else:
        ap.print_help()
if __name__=="__main__": main()
