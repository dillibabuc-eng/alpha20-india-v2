import streamlit as st
import pandas as pd
import yfinance as yf
import requests, io, math, datetime
from concurrent.futures import ThreadPoolExecutor
st.set_page_config(page_title='Alpha20 India', layout='wide')
st.title('Alpha20 | Indian equity research')
st.caption('Nifty 500 • Fundamental screening • 12-month scenario analysis')
st.warning('Research only. A 20% modeled upside is not a forecast or guarantee. Free data can be delayed or incomplete.')
URL='https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv'
@st.cache_data(ttl=86400)
def universe():
    r=requests.get(URL,headers={'User-Agent':'Mozilla/5.0'},timeout=25); r.raise_for_status()
    d=pd.read_csv(io.BytesIO(r.content)); d.columns=d.columns.str.strip(); return d

from engine import scan
from upgrades import render_upgrades
with st.sidebar:
    st.header('Scan settings'); threshold=st.number_input('Minimum modeled upside (%)',value=20,min_value=0,max_value=100); minscore=st.slider('Minimum score',0,100,75); limit=st.selectbox('Companies to scan',[25,100,500],index=0); st.caption('Full scan may take several minutes and encounter provider rate limits.')
    upload=st.file_uploader('Fallback: official Nifty 500 constituent CSV',type='csv')
try:
    u=pd.read_csv(upload) if upload else universe(); u.columns=u.columns.str.strip(); u=u.dropna(subset=['Symbol']).drop_duplicates('Symbol')
except Exception as e:
    st.error('Unable to load constituents. Upload the official index CSV in the sidebar.'); st.stop()
if 'Industry' not in u: u['Industry']='Unknown'
sectors=st.multiselect('Industry filter',sorted(u.Industry.dropna().unique())); pool=u[u.Industry.isin(sectors)] if sectors else u
st.write(f'{len(pool)} constituents available in selected universe. Scan covers the first {min(limit,len(pool))} in file order.')
if st.button('Run stock scan',type='primary'):
    rows=pool.head(limit).to_dict('records'); results=[]; progress=st.progress(0)
    with ThreadPoolExecutor(max_workers=3) as ex:
        for n,result in enumerate(ex.map(scan,rows),1): results.append(result); progress.progress(n/len(rows))
    st.session_state['results']=pd.DataFrame(results)
if 'results' in st.session_state:
    d=st.session_state['results']; q=d[d.Status.eq('Screen passed')].copy()
    if not q.empty: q=q[(q['Base upside %']>=threshold)&(q.Score>=minscore)].sort_values(['Score','Base upside %'],ascending=False)
    a,b,c=st.columns(3); a.metric('Scanned',len(d)); b.metric('Qualifying',len(q)); c.metric('Fetch / data issues',int(d.Status.str.contains('error|Missing',case=False).sum()))
    st.subheader('Research shortlist'); st.dataframe(q,hide_index=True,use_container_width=True)
    if not q.empty:
        st.bar_chart(q.set_index('Symbol')[['Bear upside %','Base upside %','Bull upside %']].head(20)); st.download_button('Download shortlist CSV',q.to_csv(index=False),'alpha20_shortlist.csv')
    else: st.info('No qualifying stocks in this scan. This does not imply none exist in the full market.')
    st.subheader('All scan results and exclusions'); st.dataframe(d,hide_index=True,use_container_width=True); st.download_button('Download full scan CSV',d.to_csv(index=False),'alpha20_scan.csv')
render_upgrades()
with st.expander('Methodology and limitations'):
    st.markdown('''Non-financial screen: ROE ≥15%, debt/equity ≤0.5, reported earnings growth ≥15%, reported revenue growth ≥12%, positive free cash flow and market cap ≥₹1,000 crore. Score weights: ROE 25, debt 20, earnings growth 20, revenue growth 15, cash flow 10, P/E ≤30 10. Base target = trailing EPS × (1 + capped reported earnings growth) × min(current P/E, 30). Bear and bull vary growth and multiples. Price returns exclude dividends, tax and fees. These are heuristic scenarios, not calibrated probabilities. Recent growth is not three-year CAGR. The historical test is a separate price-momentum experiment, not validation of the fundamental screen. Promoter holdings are user-supplied. Financial companies are excluded from ranking. Verify data and reporting dates against exchange filings. Retrieved time is not the quote timestamp. Yahoo Finance access is unofficial and subject to terms and rate limits.''')
