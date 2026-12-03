import os, io, time, smtplib, ssl
from email.message import EmailMessage
import pandas as pd
import requests
from engine import scan

def main():
    r=requests.get('https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv',headers={'User-Agent':'Mozilla/5.0'},timeout=30); r.raise_for_status(); u=pd.read_csv(io.BytesIO(r.content)); u.columns=u.columns.str.strip()
    rows=[]
    for row in u.dropna(subset=['Symbol']).drop_duplicates('Symbol').to_dict('records'):
        rows.append(scan(row)); time.sleep(.25)
    d=pd.DataFrame(rows); d.to_csv('daily_scan.csv',index=False)
    q=d[d.Status.eq('Screen passed')].copy()
    if not q.empty: q=q[(q['Base upside %']>=20)&(q.Score>=75)].sort_values(['Score','Base upside %'],ascending=False)
    q.to_csv('daily_shortlist.csv',index=False)
    msg=EmailMessage(); msg['Subject']='Alpha20 daily research scan'; msg['From']=os.getenv('SMTP_USER',''); msg['To']=os.getenv('ALERT_TO',''); msg.set_content(f'Scanned {len(d)}; qualifying {len(q)}; fetch/missing issues {d.Status.str.contains("error|Missing",case=False).sum()}. Modeled upside is not guaranteed.\n\n'+q.head(20).to_string(index=False)); msg.add_attachment(q.to_csv(index=False).encode(),maintype='text',subtype='csv',filename='shortlist.csv')
    if all(os.getenv(k) for k in ['SMTP_USER','SMTP_PASSWORD','ALERT_TO']):
        with smtplib.SMTP_SSL('smtp.gmail.com',465,context=ssl.create_default_context(),timeout=30) as server: server.login(os.environ['SMTP_USER'],os.environ['SMTP_PASSWORD']); server.send_message(msg)
    else: print('Email skipped: configure secrets')
if __name__=='__main__': main()
