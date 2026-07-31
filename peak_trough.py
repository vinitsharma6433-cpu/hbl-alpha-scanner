"""PEAK/TROUGH ANALYZER"""
import argparse, warnings
import pandas as pd
warnings.filterwarnings("ignore")
try: import yfinance as yf
except ImportError: raise SystemExit("pip install yfinance pandas")
SEASONS=[((4,10),(5,31),"Q4 result season"),((7,10),(8,20),"Q1 result season"),
    ((10,10),(11,20),"Q2 result season"),((1,10),(2,20),"Q3 result season")]
def season_of(d):
    for (m1,d1),(m2,d2),n in SEASONS:
        if pd.Timestamp(d.year,m1,d1)<=pd.Timestamp(d.year,d.month,d.day)<=pd.Timestamp(d.year,m2,d2): return n
    return None
def main():
    ap=argparse.ArgumentParser(); ap.add_argument("ticker")
    ap.add_argument("--period",default="2y"); ap.add_argument("--moves",type=int,default=6); a=ap.parse_args()
    t=a.ticker.upper(); tk=yf.Ticker(f"{t}.NS" if not t.endswith(".NS") else t)
    df=tk.history(period=a.period)
    if df is None or len(df)<60: raise SystemExit(f"{t} data nahi mila")
    try: df.index=df.index.tz_localize(None)
    except: pass
    c=df["Close"]; sw=[]; W=15; L=45
    for i in range(W,len(c)-W):
        v=c.iloc[i]; after=c.iloc[i+1:i+L+1]
        if len(after)<5: continue
        if v==max(c.iloc[i-W:i+W+1]):
            d=((v-after.min())/v)*100
            if d>=8: sw.append({"date":c.index[i],"type":"PEAK","price":v,"move":-d})
        elif v==min(c.iloc[i-W:i+W+1]):
            r=((after.max()-v)/v)*100
            if r>=8: sw.append({"date":c.index[i],"type":"TROUGH","price":v,"move":r})
    out=[]
    for s in sw:
        if not out or (s["date"]-out[-1]["date"]).days>15: out.append(s)
        elif abs(s["move"])>abs(out[-1]["move"]): out[-1]=s
    out=sorted(out,key=lambda x:abs(x["move"]),reverse=True)[:a.moves]
    out=sorted(out,key=lambda x:x["date"],reverse=True)
    print(f"\n{'='*70}\n  PEAK/TROUGH - {t} ({a.period})\n{'='*70}")
    print(f"  CMP Rs {c.iloc[-1]:,.1f} | Range Rs {df['Low'].min():,.0f}-{df['High'].max():,.0f}")
    if not out: print("\n  Koi bada move nahi."); return
    print(f"\n  {len(out)} bade moves:\n"); Q=[]
    for s in out:
        d=s["date"]; ic="^" if s["type"]=="PEAK" else "v"; ar="phir gira" if s["type"]=="PEAK" else "phir chadha"
        print(f"  [{ic}] {d.strftime('%d %b %Y')}  Rs {s['price']:,.1f}  -> {ar} {abs(s['move']):.0f}%")
        se=season_of(d)
        if se: print(f"       * {se}")
        Q.append(f"{t} share price {d.strftime('%B %Y')} news"); print()
    print("  AB YE KARO (Google search):\n")
    for q in Q[:5]: print(f'     "{q}"')
    sm=sum(1 for s in out if season_of(s["date"]))
    print(f"\n  Result season me moves: {sm}/{len(out)} -> {'RESULT pe chalta hai' if sm>=len(out)/2 else 'news pe chalta hai'}")
    print(f"\n{'='*70}\n  Correlation = wajah nahi. Educational only.\n{'='*70}\n")
if __name__=="__main__": main()
