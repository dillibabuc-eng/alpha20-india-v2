import math, datetime
import yfinance as yf
import pandas as pd
def num(x):
    try:
        v=float(x); return v if math.isfinite(v) else None
    except (ValueError,TypeError): return None

def scan(row):
    symbol=str(row['Symbol']); sector=str(row.get('Industry','Unknown'))
    try:
        t=yf.Ticker(symbol+'.NS'); i=t.info
        p=num(i.get('currentPrice') or i.get('regularMarketPrice')); eps=num(i.get('trailingEps')); roe=num(i.get('returnOnEquity')); debt=num(i.get('debtToEquity')); growth=num(i.get('earningsGrowth')); sales=num(i.get('revenueGrowth')); fcf=num(i.get('freeCashflow')); cap=num(i.get('marketCap')); pe=num(i.get('trailingPE'))
        financial=any(x in (sector+' '+str(i.get('sector',''))).lower() for x in ['financial','bank','insurance','nbfc'])
        base={'Symbol':symbol,'Company':row.get('Company Name',symbol),'Industry':sector,'Price ₹':p,'ROE %':None if roe is None else roe*100,'Debt/equity':None if debt is None else debt/100,'Earnings growth %':None if growth is None else growth*100,'Revenue growth %':None if sales is None else sales*100,'FCF ₹ cr':None if fcf is None else fcf/1e7,'Market cap ₹ cr':None if cap is None else cap/1e7,'P/E':pe,'Retrieved UTC':datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')}
        if financial: return dict(base,Status='Financial sector: separate review required')
        if any(v is None for v in [p,eps,roe,debt,growth,sales,fcf,cap,pe]) or p<=0 or eps<=0 or pe<=0: return dict(base,Status='Missing data or non-positive earnings')
        # Growth is a recent reported rate, not a forward consensus estimate.
        g=max(-.30,min(.25,growth)); multiple=min(pe,30)
        bear=eps*(1+max(-.40,g-.15))*multiple*.8; target=eps*(1+g)*multiple; bull=eps*(1+min(.40,g+.10))*multiple*1.1
        score=sum(w for ok,w in [(roe>=.15,25),(debt<=50,20),(growth>=.15,20),(sales>=.12,15),(fcf>0,10),(0<pe<=30,10)] if ok)
        passed=roe>=.15 and debt<=50 and growth>=.15 and sales>=.12 and fcf>0 and cap>=1e10
        return dict(base,**{'Score':score,'Base target ₹':target,'Base upside %':100*(target/p-1),'Bear upside %':100*(bear/p-1),'Bull upside %':100*(bull/p-1),'Assumed EPS growth %':g*100,'Assumed P/E':multiple,'Status':'Screen passed' if passed else 'Fundamental screen failed'})
    except Exception as e: return {'Symbol':symbol,'Industry':sector,'Status':'Fetch error: '+type(e).__name__}

