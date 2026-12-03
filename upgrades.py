import streamlit as st
import pandas as pd
import yfinance as yf
import io

def backtest(prices, benchmark, cost=.002):
    # Month-end signal uses only past prices; trade at next available close.
    p=prices.dropna().sort_index(); b=benchmark.dropna().sort_index()
    d=pd.concat([p.rename('stock'),b.rename('benchmark')],axis=1,join='inner').dropna()
    if len(d)<260: raise ValueError('At least 260 aligned trading days required')
    monthly=d.groupby(d.index.to_period('M')).tail(1).index
    signal=(d.stock/d.stock.shift(126)-1>0)&(d.stock>d.stock.rolling(200).mean())
    signal=signal.where(d.stock.rolling(200).count()==200)
    position=signal.loc[monthly].reindex(d.index).ffill().shift(2)
    valid=position.notna(); pos=position[valid].astype(float)
    ret=d.stock.pct_change().loc[pos.index]*pos-cost*pos.diff().abs().fillna(pos)
    out=pd.DataFrame({'Strategy':(1+ret).cumprod(),'Buy and hold':(1+d.stock.pct_change().loc[pos.index]).cumprod(),'Nifty 50':(1+d.benchmark.pct_change().loc[pos.index]).cumprod()})
    return out

@st.cache_data(ttl=3600)
def history(symbol):
    return yf.Ticker(symbol).history(period='max',auto_adjust=True)['Close']

@st.cache_data(ttl=3600)
def details(symbol):
    t=yf.Ticker(symbol+'.NS'); return t.quarterly_income_stmt, t.quarterly_balance_sheet, t.quarterly_cashflow

def render_upgrades():
    st.header('Research workspace')
    a,b,c,d=st.tabs(['Quarterly results','Promoter holdings','Portfolio tracker','Historical experiment'])
    with a:
        symbol=st.text_input('NSE symbol for quarterly results','RELIANCE').strip().upper()
        if st.button('Load quarterly results'):
            try:
                for label,frame in zip(['Income statement','Balance sheet','Cash flow'],details(symbol)):
                    st.subheader(label)
                    if frame.empty: st.info('Data unavailable'); continue
                    frame=frame.sort_index(axis=1,ascending=False)/1e7
                    st.caption('₹ crore; provider-reported quarterly periods')
                    st.dataframe(frame)
                    for metric in ['Total Revenue','Net Income','Operating Cash Flow']:
                        if metric in frame.index:
                            x=frame.loc[metric].dropna()
                            if len(x)>=2 and x.iloc[1]!=0: st.write(f'{metric}: latest vs prior quarter change {(x.iloc[0]-x.iloc[1])/abs(x.iloc[1]):.1%}')
            except Exception as e: st.error(f'Quarterly data unavailable: {type(e).__name__}')
    with b:
        st.caption('Upload verified exchange filing data. No inference from institutional holdings.')
        st.download_button('Promoter CSV template','Symbol,Date,PromoterPct,PledgedPct\n','promoter_template.csv')
        f=st.file_uploader('Promoter history CSV',type='csv')
        if f:
            try:
                x=pd.read_csv(f); x.Date=pd.to_datetime(x.Date,errors='raise'); cols=['PromoterPct','PledgedPct']; x[cols]=x[cols].apply(pd.to_numeric,errors='raise')
                if x[cols].isna().any().any() or not x[cols].apply(lambda s:s.between(0,100)).all().all(): raise ValueError('Percentages must be 0–100')
                x=x.sort_values('Date'); x['Holding change pp']=x.groupby('Symbol').PromoterPct.diff(); x['Flag']=x.apply(lambda r:'Review' if r.PledgedPct>0 or r['Holding change pp']<0 else 'No rule triggered',axis=1); st.dataframe(x)
            except Exception as e: st.error(str(e))
    with c:
        st.caption('Session-only holdings; download CSV to retain. No brokerage connection.')
        f=st.file_uploader('Portfolio CSV (Symbol,Quantity,Cost)',type='csv')
        initial=pd.read_csv(f) if f else pd.DataFrame(columns=['Symbol','Quantity','Cost'])
        x=st.data_editor(initial,num_rows='dynamic',key='portfolio_editor')
        st.download_button('Save holdings CSV',x.to_csv(index=False),'holdings.csv')
        if st.button('Refresh portfolio prices'):
            rows=[]
            for _,r in x.iterrows():
                try:
                    q=float(r.Quantity); cost=float(r.Cost); assert q>0 and cost>0
                    h=yf.Ticker(str(r.Symbol).strip().upper()+'.NS').history(period='5d',auto_adjust=False); price=float(h.Close.dropna().iloc[-1]); rows.append({'Symbol':r.Symbol,'Invested':q*cost,'Value':q*price,'P/L':q*(price-cost),'Quote date':str(h.index[-1].date())})
                except Exception: rows.append({'Symbol':r.get('Symbol'),'Status':'Invalid holding or unavailable price'})
            z=pd.DataFrame(rows); st.dataframe(z)
            if 'Value' in z: st.metric('Priced holdings P/L ₹',f'{z["P/L"].sum():,.2f}'); st.caption('Excludes dividends, fees, tax and unpriced holdings.')
    with d:
        st.warning('Price-only momentum experiment; not a historical test of Alpha20 fundamentals. Current ticker selection can introduce survivorship bias.')
        sym=st.text_input('Historical NSE symbol','RELIANCE',key='backsymbol').strip().upper(); years=st.slider('Years',2,10,5); fee=st.number_input('One-way trading cost (%)',0.,5.,.2)
        if st.button('Run historical experiment'):
            try:
                p=history(sym+'.NS'); b=history('^NSEI'); p.index=p.index.tz_localize(None); b.index=b.index.tz_localize(None); cutoff=pd.Timestamp.today().normalize()-pd.DateOffset(years=years+1); out=backtest(p.loc[cutoff:],b.loc[cutoff:],fee/100); out=out.loc[pd.Timestamp.today().normalize()-pd.DateOffset(years=years):]; out=out/out.iloc[0]; st.line_chart(out)
                for col in out:
                    s=out[col]; elapsed=(s.index[-1]-s.index[0]).days/365.25; annual=s.iloc[-1]**(1/elapsed)-1; dd=(s/s.cummax()-1).min(); rolling=s/s.shift(252)-1; hit=(rolling.dropna()>=.2).mean(); st.write(f'{col}: CAGR {annual:.1%} | max drawdown {dd:.1%} | overlapping 252-session windows reaching 20%: {hit:.1%}')
            except Exception as e: st.error(str(e))
