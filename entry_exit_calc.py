"""ENTRY/EXIT CALCULATOR"""
import argparse, warnings
import pandas as pd
warnings.filterwarnings("ignore")
try: import yfinance as yf
except ImportError: raise SystemExit("pip install yfinance pandas")
def atr(df,p=14):
    h,l,c=df["High"],df["Low"],df["Close"].shift(1)
    return pd.concat([h-l,(h-c).abs(),(l-c).abs()],axis=1).max(axis=1).rolling(p).mean().iloc[-1]
def main():
    ap=argparse.ArgumentParser(); ap.add_argument("ticker")
    ap.add_argument("--capital",type=float,default=100000); ap.add_argument("--risk",type=float,default=1.0)
    ap.add_argument("--max-alloc",type=float,default=10.0); ap.add_argument("--entry",type=float); a=ap.parse_args()
    t=a.ticker.upper(); tk=yf.Ticker(f"{t}.NS" if not t.endswith(".NS") else t)
    df=tk.history(period="1y")
    if df is None or len(df)<60: raise SystemExit(f"{t} data nahi mila")
    price=float(df["Close"].iloc[-1]); entry=float(a.entry) if a.entry else price
    A=float(atr(df)); dma50=float(df["Close"].rolling(50).mean().iloc[-1]); dma20=float(df["Close"].rolling(20).mean().iloc[-1])
    hi=float(df["High"].tail(252).max()); lo=float(df["Low"].tail(252).min()); swing=float(df["Low"].tail(10).min())
    fd=((price-dma50)/dma50)*100
    print(f"\n{'='*64}\n  ENTRY/EXIT PLAN - {t}\n{'='*64}")
    print(f"  CMP Rs {price:,.1f} | 52W {lo:,.0f}-{hi:,.0f} | ATR Rs {A:,.1f}")
    print(f"  20-DMA {dma20:,.0f} | 50-DMA {dma50:,.0f}")
    print(f"\n  1. ENTRY ZONE")
    if price<dma50: print("  [X] RUKO - 50-DMA ke NEECHE. Trend toot chuka."); ok=False
    elif fd>25: print(f"  [!] EXTENDED ({fd:.0f}% upar). Pullback {dma20:.0f} pe."); ok=False
    elif fd>12: print(f"  [~] THODA UPAR ({fd:.0f}%). Aadhi ab, aadhi {dma20:.0f} pe."); ok=True
    else: print(f"  [OK] THEEK ({fd:.0f}% upar). Zone achha."); ok=True
    stops={"ATR 2x":entry-2*A,"50-DMA":dma50*0.98,"12% rule":entry*0.88,"Swing low":swing*0.99}
    valid={k:v for k,v in stops.items() if v<entry}; bn=max(valid,key=valid.get); stop=valid[bn]; rps=entry-stop
    print(f"\n  2. STOP-LOSS")
    for k,v in stops.items(): print(f"     {k:<12} Rs {v:>9,.1f}  {'<- YE' if k==bn else ''}")
    print(f"  Stop Rs {stop:,.1f} | risk/share Rs {rps:,.1f} ({(rps/entry)*100:.1f}%)")
    ra=a.capital*(a.risk/100); qr=int(ra/rps) if rps>0 else 0
    qa=int(a.capital*(a.max_alloc/100)/entry); qty=min(qr,qa)
    print(f"\n  3. POSITION SIZE")
    print(f"     Capital Rs {a.capital:,.0f} | risk {a.risk}% = Rs {ra:,.0f}")
    print(f"  KHARIDO: {qty} shares (Rs {qty*entry:,.0f})")
    print(f"     Stop lage to nuksan Rs {qty*rps:,.0f} ({(qty*rps/a.capital)*100:.1f}% capital)")
    print(f"\n  4. TARGETS\n     2R: Rs {entry+2*rps:,.1f}  |  3R: Rs {entry+3*rps:,.1f}")
    print(f"     Time exit: result se 4-5 mahine")
    print(f"\n  {'[OK] Setup theek' if ok else '[X] Abhi zone nahi'}\n{'='*64}")
    print("  Calculator hai, tip nahi. Verify: Screener.in, con-call.\n")
if __name__=="__main__": main()
