from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from io import BytesIO
from pathlib import Path
import zipfile
import pandas as pd
import streamlit as st
import yfinance as yf
import pandas_market_calendars as mcal
import plotly.graph_objects as go
from market_detail import latest_closed
from price_data import acquire
from long_core import annual_table, fundamentals, technical
from copy_ui import consultation

VERSION='1.0.0'
ROOT=Path(__file__).parent
JP=dict(zip([f'{i}.T' for i in range(1617,1634)],['食品','エネルギー','建設資材','素材化学','医薬','自動車','鉄鋼非鉄','機械','電機精密','情報通信','電力ガス','運輸物流','商社卸売','小売','銀行','金融（除く銀行）','不動産']))
US=dict(XLB='素材',XLC='通信サービス',XLE='エネルギー',XLF='金融',XLI='資本財',XLK='情報技術',XLP='生活必需品',XLRE='不動産',XLU='公益',XLV='医療',XLY='一般消費財')

def table(d):
    return pd.DataFrame([{'項目':k,'値':('未取得・対象外' if v is None else (f'{v:,.4f}' if isinstance(v,float) else str(v)))} for k,v in d.items()])

def chart(frame,date,name,mas):
    x=frame[date] if date else frame.index
    fig=go.Figure(go.Candlestick(x=x,open=frame.Open,high=frame.High,low=frame.Low,close=frame.Close,increasing_line_color='#d62828',decreasing_line_color='#16834b',name=name))
    for key,label in mas: fig.add_trace(go.Scatter(x=x,y=frame[key],name=label,connectgaps=False))
    fig.update_layout(template='plotly_white',height=450,xaxis_rangeslider_visible=False,margin=dict(l=10,r=10,t=10,b=10),legend=dict(orientation='h'))
    return fig

def download_finance(ticker,kind,today):
    t=yf.Ticker(ticker); notes=[]
    def get(name,default):
        try: return getattr(t,name)
        except Exception as e: notes.append(f'{name}: {type(e).__name__}: {e}'); return default
    info=get('info',{}) or {}
    if str(info.get('quoteType','')).upper() in ('ETF','MUTUALFUND'): kind='ETF・投資信託'
    elif kind!='ETF・投資信託' and str(info.get('sector','')).lower() in ('financial services','financial','real estate'): kind='金融・REIT等（専用確認）'
    elif kind=='一般事業会社' and (str(info.get('quoteType','')).upper()!='EQUITY' or not info.get('sector')):
        kind='分類未確認（専用確認）'
    if kind=='ETF・投資信託': f=annual_table(None,None,None,today)
    else: f=annual_table(get('income_stmt',None),get('balance_sheet',None),get('cashflow',None),today)
    return f,fundamentals(f,info,kind,today),kind,notes

st.set_page_config(page_title=f'LONG HOLD v{VERSION}',layout='wide')
st.title(f'LONG HOLD v{VERSION}｜長期保有研究')
st.caption('BOX & RS v2.1.9 とは独立したアプリ。日本・米国株、個別銘柄の長期研究。自動売買なし。')
st.info('基本＝先人の考え方・既存30週線判定。独自＝月足・財務の数値整理。先人がこの数値で売買したという意味ではありません。')
market=st.radio('市場',['日本株','米国株'],horizontal=True); japan=market=='日本株'; sectors=JP if japan else US; benchmark='1306.T' if japan else 'SPY'
watch=pd.read_csv(ROOT/('japan_watchlist.csv' if japan else 'us_watchlist.csv'),dtype=str).fillna('')
mode=st.radio('03 銘柄指定',['登録銘柄','手入力'],horizontal=True,key=market+'mode')
if mode=='登録銘柄':
    sec=st.selectbox('業種',['全業種',*sectors],format_func=lambda x: f'{x}｜{sectors[x]}' if x in sectors else x,key=market+'sec')
    choices=watch if sec=='全業種' else watch[watch.sector==sec]
    if choices.empty: st.warning('登録なし。手入力を選択してください。'); st.stop()
    choices=choices.drop_duplicates('ticker').set_index('ticker'); ticker=st.selectbox('銘柄',choices.index.tolist(),format_func=lambda x:f'{x}｜{choices.loc[x,"name"]}',key=market+'ticker'+sec)
    name=choices.loc[ticker,'name']; sector=choices.loc[ticker,'sector']
else:
    ticker=st.text_input('銘柄コード（日本株例：8354.T）',value='8354.T' if japan else 'WMT',key=market+'manual').strip().upper(); name=st.text_input('日本語名称（任意）',key=market+'name').strip() or ticker
    sector=st.selectbox('所属業種（参考）',['未確認',*sectors],format_func=lambda x:f'{x}｜{sectors[x]}' if x in sectors else x,key=market+'manualsec')
    if japan and ticker.isdigit(): ticker+='.T'
kind_options=['一般事業会社','金融・REIT等（専用確認）','ETF・投資信託','分類未確認（専用確認）']
default=1 if sector in ('1631.T','1632.T','1633.T','XLF','XLRE') else (3 if sector=='未確認' else 0)
kind=st.selectbox('企業の種類（金融・ETFは一般企業と分ける）',kind_options,index=default,key=market+ticker+sector+'kind')
thesis=st.text_area('保有理由・競争力・事業リスク（自分の言葉で／任意）',key=market+ticker+'thesis',placeholder='例：どんな事業で利益を得るか。競合に勝てる理由。保有理由が崩れる条件。')
settings=(market,ticker,name,sector,kind)
if st.button('01 分析する',type='primary'):
    st.session_state.pop('long_result',None)
    if not ticker: st.error('銘柄コードを入力してください。'); st.stop()
    try:
        now=datetime.now(ZoneInfo('Asia/Tokyo' if japan else 'America/New_York')); today=now.date()
        cal=mcal.get_calendar('JPX' if japan else 'NYSE'); start=today-timedelta(days=365*6+60)
        schedule=cal.schedule(start_date=start,end_date=today+timedelta(days=40))
        expected=pd.Timestamp(latest_closed(schedule,now)); sessions=pd.DatetimeIndex(schedule.index).tz_localize(None).normalize()
        with st.spinner('価格と年次決算を取得中'):
            data,fail,log=acquire(yf,benchmark,[],[ticker],start,expected.date()+timedelta(days=1),expected,sessions)
            st.session_state['long_logs']=(settings,log,fail)
            if ticker not in data: st.error('価格を確認できないため判定保留：'+fail.get(ticker,'取得なし')); st.stop()
            p,w,m=technical(data[ticker],data.get(benchmark),sessions)
            f,q,actual_kind,notes=download_finance(ticker,kind,today)
            st.session_state['long_result']=(settings,datetime.now(ZoneInfo('Asia/Tokyo')).isoformat(),p,w,m,f,q,actual_kind,notes,log)
    except Exception as e: st.error(f'判定保留：{type(e).__name__}: {e}')
logs=st.session_state.get('long_logs')
if logs and logs[0]==settings:
    with st.expander('07 取得確認・失敗理由'): st.dataframe(pd.DataFrame(logs[1]),hide_index=True); st.write(logs[2])
r=st.session_state.get('long_result')
if not r or r[0]!=settings: st.stop()
_,stamp,p,w,m,f,q,actual_kind,notes,log=r
st.caption(f'取得JST：{stamp}｜価格日：{p["日足基準日"]}｜調整株価／Yahoo Finance／独立照合なし。財務は現在取得できる年次資料で公表日は未照合。')
st.subheader(f'{ticker}｜{name}')
st.write(f'企業種別：{actual_kind}')
st.subheader('02 先人に基づく確認（自動売買判定ではない）')
st.write('ワインスタイン：'+p['基本ステージ']+' — '+p['基本理由'])
st.write('バフェット：事業を理解できるか、競争優位が持続するか、財務が健全か、価格が企業価値に見合うか。競争力・企業価値は自動判定しません。')
st.write('リンチ：企業の成長・財務・株価の割高感を照合。過去EPS成長率は将来の成長率ではありません。')
st.subheader('04 独自財務整理（参考）'); st.write(q['財務確認']); st.dataframe(table(q),hide_index=True,use_container_width=True)
if len(f): st.dataframe(f.sort_index(ascending=False),use_container_width=True)
if notes: st.warning('財務取得の一部に失敗：'+' / '.join(notes))
if actual_kind=='金融・REIT等（専用確認）': st.info('銀行なら自己資本比率・信用コスト・不良債権・利ざや、保険やREITなら業種固有指標を決算資料で確認。ここでは自動取得・判定しません。')
st.subheader('05 独自価格補助（基本判定は変更しない）'); st.write(p['独自価格補助']); st.dataframe(table(p),hide_index=True,use_container_width=True)
st.subheader('31 長期チャート｜確定週足・確定月足')
if len(w): st.plotly_chart(chart(w.tail(156),'Actual','週足',[('MA30','30週線')]),use_container_width=True)
if len(m): st.plotly_chart(chart(m,None,'月足',[('MA12','12か月線'),('MA24','24か月線')]),use_container_width=True)
st.subheader('08 長期保有の相談資料')
text=f'【LONG HOLD v{VERSION}】{market}｜{ticker}｜{name}｜{actual_kind}\n取得JST={stamp}｜Yahoo Finance・独立照合なし。調整株価。年次資料の公表日未照合。\n【基本】既存ワインスタイン候補：{p["基本ステージ"]}／{p["基本理由"]}\n【独自・財務参考】\n'+table(q).to_csv(index=False)+'\n【年次データ】\n'+f.to_csv()+'\n【独自・価格参考】\n'+table(p).to_csv(index=False)+'\n【保有理由（本人記入）】\n'+(thesis or '未記入')+'\n【取得注意】'+(' / '.join(notes) or '明示エラーなし（欠損は未取得）')+'\n基本と独自を分け、保有理由の維持・業績悪化・割高感・次に確認する公式資料を初心者向けに解説。売買断定なし。金融・ETFは一般企業基準を適用しない。'
consultation(st,'09 相談用コピー',text,'ChatGPTへ貼り付け、長期保有の根拠とリスクを相談')
b=BytesIO()
with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:
    for filename,frame in [('financials.csv',f),('weekly.csv',w),('monthly.csv',m),('finance_summary.csv',table(q)),('price_summary.csv',table(p)),('acquisition_log.csv',pd.DataFrame(log))]: z.writestr(filename,frame.to_csv().encode('utf-8-sig'))
    z.writestr('consultation.txt',text.encode('utf-8'))
st.download_button('10 分析資料ZIP保存',b.getvalue(),f'long_{ticker}_{p["日足基準日"]}.zip','application/zip')
st.download_button('11 相談文TXT保存',text,f'long_{ticker}.txt','text/plain')
st.caption('本アプリは学習用。企業価値や将来成長を保証せず、長期保有の成否・有効性は未検証。')
