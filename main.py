from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from io import BytesIO
from pathlib import Path
import zipfile
import pandas as pd
import streamlit as st
import yfinance as yf
import pandas_market_calendars as mcal
from mobile_chart218 import chart_html
from mobile_long import long_html
from streamlit.components.v1 import html as embed_chart
from long_chart import chart_frame, daily_boxes, window, price_figure, finance_figure, dividend_years, reference_box_chart, CONFIG
from market_detail import latest_closed
from price_data import acquire, limited
from long_core import annual_table, fundamentals, technical
from copy_ui import consultation
from dividend_study import study, fiscal_dividends, NOTE, FISCAL_NOTE
from return_study import study_returns
from return_ui import show_returns

from company_study import company_data, show_company

VERSION='1.0.8'
ROOT=Path(__file__).parent
JP=dict(zip([f'{i}.T' for i in range(1617,1634)],['食品','エネルギー','建設資材','素材化学','医薬','自動車','鉄鋼非鉄','機械','電機精密','情報通信','電力ガス','運輸物流','商社卸売','小売','銀行','金融（除く銀行）','不動産']))
US=dict(XLB='素材',XLC='通信サービス',XLE='エネルギー',XLF='金融',XLI='資本財',XLK='情報技術',XLP='生活必需品',XLRE='不動産',XLU='公益',XLV='医療',XLY='一般消費財')

def table(d):
    return pd.DataFrame([{'項目':k,'値':('未取得・対象外' if v is None else (f'{v:,.4f}' if isinstance(v,float) else str(v)))} for k,v in d.items()])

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
    cash=None; income=None; balance=None
    if kind=='ETF・投資信託': f=annual_table(None,None,None,today)
    else:
        cash=get('cashflow',None)
        income=get('income_stmt',None); balance=get('balance_sheet',None)
        f=annual_table(income,balance,cash,today)
    try: div_fiscal=fiscal_dividends(f,cash,kind)
    except Exception as e:
        notes.append(f"配当財務集計失敗：{type(e).__name__}: {e}"); div_fiscal=pd.DataFrame(index=f.index)
    try: research=company_data(f,info,income,balance,kind)
    except Exception as e:
        notes.append(f"企業研究集計失敗：{type(e).__name__}: {e}"); research=company_data(f,{},None,None,kind)
    return f,fundamentals(f,info,kind,today),kind,notes,div_fiscal,research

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
    st.session_state.pop('long_result_108',None)
    if not ticker: st.error('銘柄コードを入力してください。'); st.stop()
    try:
        now=datetime.now(ZoneInfo('Asia/Tokyo' if japan else 'America/New_York')); today=now.date()
        cal=mcal.get_calendar('JPX' if japan else 'NYSE'); base_start=today-timedelta(days=365*6+60); start=today-timedelta(days=365*12+60)
        schedule=cal.schedule(start_date=start,end_date=today+timedelta(days=40))
        expected=pd.Timestamp(latest_closed(schedule,now)); sessions=pd.DatetimeIndex(schedule.index).tz_localize(None).normalize()
        with st.spinner('価格と年次決算を取得中'):
            data,fail,log=acquire(yf,benchmark,[],[ticker],start,expected.date()+timedelta(days=1),expected,sessions)
            if ticker not in data and not any(limited(str(v)) for v in fail.values()):
                # The added long chart request must not prevent the original six-year analysis.
                st.info('長期データの取得が不成功。従来の取得期間で再確認します。')
                sessions=sessions[sessions>=pd.Timestamp(base_start)]
                data,fail,short_log=acquire(yf,benchmark,[],[ticker],base_start,expected.date()+timedelta(days=1),expected,sessions)
                log=log+short_log
            st.session_state['long_logs']=(settings,log,fail)
            if ticker not in data: st.error('価格を確認できないため判定保留：'+fail.get(ticker,'取得なし')); st.stop()
            # Preserve the original six-year decision input; extended history is chart-only.
            base_sessions=sessions[sessions>=pd.Timestamp(base_start)]
            base_ref=data[benchmark].loc[pd.Timestamp(base_start):] if benchmark in data else None
            p,w,m=technical(data[ticker].loc[pd.Timestamp(base_start):],base_ref,base_sessions)
            d=data[ticker]; ref=data.get(benchmark)
            chart_note=''
            try: _,cw,cm=technical(d,ref,sessions)
            except Exception as e:
                cw,cm=w,m; chart_note=f'長期足の計算失敗：{type(e).__name__}: {e}。従来の期間の週・月足を表示。'
            bh,box_note=daily_boxes(d,sessions)
            div_note=''; history=None
            try:
                history=yf.Ticker(ticker).history(start=f'{today.year-11}-01-01',end=str(expected.date()+timedelta(days=1)),interval='1d',auto_adjust=False,actions=True,repair=False,timeout=15,raise_errors=True)
            except Exception as e: div_note=f'{type(e).__name__}: {e}'
            try:
                dividends,div_summary=study(history,schedule.index,today,d.index[-1])
            except Exception as e:
                div_note+=f" 配当集計失敗：{type(e).__name__}: {e}"
                dividends,div_summary=study(None,schedule.index,today,d.index[-1])
            return_note=div_note
            try:
                return_annual,return_periods=study_returns(history,schedule.index,today,d.index[-1])
            except Exception as e:
                return_note+=f' 収益率集計失敗：{type(e).__name__}: {e}'
                return_annual,return_periods=study_returns(None,schedule.index,today,d.index[-1])
            f,q,actual_kind,notes,div_fiscal,research=download_finance(ticker,kind,today)
            st.session_state['long_result_108']=(settings,datetime.now(ZoneInfo('Asia/Tokyo')).isoformat(),p,w,m,f,q,actual_kind,notes,log,d,ref,sessions,cw,cm,bh,box_note,dividends,div_note,chart_note,div_summary,div_fiscal,return_annual,return_periods,return_note,research,history)
    except Exception as e: st.error(f'判定保留：{type(e).__name__}: {e}')
logs=st.session_state.get('long_logs')
if logs and logs[0]==settings:
    with st.expander('07 取得確認・失敗理由'): st.dataframe(pd.DataFrame(logs[1]),hide_index=True); st.write(logs[2])
r=st.session_state.get('long_result_108')
if not r or r[0]!=settings: st.stop()
_,stamp,p,w,m,f,q,actual_kind,notes,log,d,ref,sessions,cw,cm,bh,box_note,dividends,div_note,chart_note,div_summary,div_fiscal,return_annual,return_periods,return_note,research,history=r
div=dividends['年間配当（1株）']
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
st.subheader('31 BOXチャート・長期チャート')
st.caption('BOX & RS v2.1.9 のスマホ用チャートをそのまま使用。表示変更のみ。先人の基本判定・財務判定は変更しません。')
style=st.radio('チャートの種類',['固定BOX（BOX & RSと同じ表示）','長期チャート（日足・週足・月足）'],key='lh102_style')
if style=='固定BOX（BOX & RSと同じ表示）':
    price_unit=q['株価通貨'] if q['株価通貨']!='不明' else ('円（日本市場の表示単位・配信元通貨未確認）' if japan else '通貨未確認')
    try:
        mobile=reference_box_chart(d,sessions)
        mobile_html=chart_html(mobile,price_unit)
        st.markdown(f'**{ticker}｜{name}**')
        embed_chart(mobile_html,height=620,scrolling=True)
        st.caption('水色＝確定BOX、紫破線＝参考床。足をタップすると日付・終値・天井・床・判定を確認できます。20／60／120／252営業日を切替。BOX & RSの通常基準日と同じ1050暦日の入力範囲で計算します。配信価格・履歴が異なれば結果も異なります。')
        st.download_button('32 BOXチャートHTML保存',mobile_html,f'box_{ticker}_mobile.html','text/html',key='lh102_mobile_html')
    except Exception as e:
        st.warning(f'固定BOX表示不可：{type(e).__name__}: {e}。長期チャートへ切り替えてください。')
else:
    st.caption('白背景・陽線赤／陰線緑。確定足だけを表示。長期日足BOXは長期履歴で計算する参考表示で、固定BOX画面と異なる場合があります。')
    unit=st.radio('足の種類',['日足','週足','月足'],index=1,horizontal=True,key='lh102_unit')
    years=st.radio('表示期間（取得できた範囲）',[1,3,5,10],index=0,format_func=lambda x:f'{x}年',horizontal=True,key='lh102_years')
    ma_options={'日足':['MA30','MA12','MA24'],'週足':['MA30'],'月足':['MA12','MA24']}[unit]
    ma_labels={'MA30':'30週線','MA12':'12か月線','MA24':'24か月線'}
    mas=st.multiselect('移動平均線',ma_options,default=ma_options,format_func=lambda k:ma_labels[k],key='lh102_ma_'+unit)
    show_box=unit=='日足' and st.checkbox('固定BOX（日足のみ）',value=True,key='lh103_box')
    st.caption('上の「RS拡大チャート」で専用の大きなRS表示へ切替。出来高・半年／1年RSは従来どおりグラフ下のボタンで切替。週足1年を初期表示とし、期間は自由に変更できます。')
    show_vol=False
    show_rs=False
    if chart_note: st.warning(chart_note)
    frame=window(chart_frame(d,cw,cm,ref,sessions,unit),years,d.index[-1])
    if frame.empty: st.info('表示期間に確定足がありません。')
    else:
        st.caption(f'表示：{frame.index[0].date()} ～ {frame.index[-1].date()}／{len(frame):,}本。取得範囲：{d.index[0].date()} ～ {d.index[-1].date()}。')
        if d.index[0]>d.index[-1]-pd.DateOffset(years=years): st.warning('希望期間の全履歴を取得できていません。取得できた範囲のみ表示。')
        if unit=='日足' and show_box and box_note: st.warning('固定BOXは比較不可：'+box_note)
        if unit=='日足' and show_box and not box_note and len(bh) and bh.index[0]>frame.index[0]: st.info(f'BOX計算の有効履歴は {bh.index[0].date()} 以降です。')
        if frame[['RS126','RS252']].isna().all().all(): st.info('半年・1年RSは連続データ不足のため未表示。')
        if frame['RSRatio'].isna().all(): st.info('RS拡大チャートは比較できる価格がありません。')
        price_unit=q['株価通貨'] if q['株価通貨']!='不明' else ('円（表示単位・配信元通貨未確認）' if japan else '通貨未確認')
        title=f'{ticker}｜{name}　{unit}・{years}年'
        try:
            mobile=long_html(frame,title,unit,price_unit,bh if unit=='日足' else None,mas,show_box,show_vol,show_rs)
            embed_chart(mobile,height=760,scrolling=True)
            st.download_button('32 長期チャートHTML保存（ブラウザで表示）',mobile,f'long_{ticker}_{unit}_{years}y.html','text/html',key='lh103_html')
        except ValueError as e:
            st.warning(f'スマホ表示不可：{e}。下の詳細表示をお試しください。')
        with st.expander('従来の詳細チャート（拡大・PC向け）'):
            fig=price_figure(frame,title,unit,bh if unit=='日足' else None,show_box,True,True,mas)
            st.plotly_chart(fig,use_container_width=True,config=CONFIG,key='lh103_detail')
        st.caption('RS拡大：表示期間の最初の比較可能日＝100。RS20日線は日足20営業日の平均を同じ基準で表示。拡大操作では基準日を維持。比較先：TOPIX連動ETF（日本株）／SPY（米国株）との半年126日・1年252日の相対騰落率。0より上は市場より強い。日足の長期線は確定週・月の値を表示。BOXの確定前にさかのぼって描きません。')
        if unit!='日足': st.caption('固定BOXを確認するには日足に切り替えてください。週・月への変換で途中の突破を隠さないためです。')
st.subheader('33 業績・配当グラフ（独自参考）')
if len(f):
    curr=q['財務通貨']; scale=1e8 if curr=='JPY' else 1e6 if curr!='不明' else 1
    money_unit='億円' if curr=='JPY' else f'百万 {curr}' if curr!='不明' else '配信元単位（通貨不明）'
    for col,label,den,lab in [('純利益','年間純利益',scale,money_unit),('希薄化EPS','希薄化EPS',1,curr if curr!='不明' else '配信元単位（通貨不明）')]:
        if f[col].notna().any(): st.plotly_chart(finance_figure(f[col]/den,label,lab),use_container_width=True,config=CONFIG,key='lh101_fin_'+col)
        else: st.info(label+'：未取得')
else: st.info('年次財務データなし。')
if div.notna().any(): st.plotly_chart(finance_figure(div,'年間配当（暦年・確定年）',q['株価通貨']),use_container_width=True,config=CONFIG,key='lh101_div')
else: st.info('配当履歴未取得、または確認できる支払記録なし。'+div_note)
st.caption(NOTE)
st.subheader('34 配当学習・10年間の分析（独自参考）')
if div_note: st.warning('配当取得失敗：'+div_note)
st.caption('実績参考利回りは直近12か月の配信元配当÷配当調整なし終値。株式分割調整・実際の取引価格は要照合。会社予想・今年の年間確定値とは別です。')
st.dataframe(table(div_summary),hide_index=True,use_container_width=True)
st.dataframe(dividends.sort_index(ascending=False),use_container_width=True)
st.caption('10年の年次データから比較できるのは最大9回。欠損をまたいだ増減は数えません。回数は取得範囲内の参考値。')
if dividends['増減率%'].notna().any(): st.plotly_chart(finance_figure(dividends['増減率%'],'配当の前年比増減率','%'),use_container_width=True,config=CONFIG,key='lh105_div_growth')
st.caption(FISCAL_NOTE)
if actual_kind=='一般事業会社' and not div_fiscal.empty: st.dataframe(div_fiscal.sort_index(ascending=False),use_container_width=True)
else: st.info('一般事業会社向け財務配当比率は対象外または未取得。')
if len(f) and actual_kind=='一般事業会社' and f['簡易FCF'].notna().any(): st.caption('簡易FCFの原数値は04の年次財務表を確認してください。')
lesson=f'【LONG HOLD v{VERSION} 配当学習】{market}｜{ticker}｜{name}｜{actual_kind}\n取得JST={stamp}／価格日={p["日足基準日"]}／株価通貨={q["株価通貨"]}／財務通貨={q["財務通貨"]}\n{NOTE}\n{FISCAL_NOTE}\n【配当集計】\n'+table(div_summary).to_csv(index=False)+'\n【過去10暦年】\n'+dividends.to_csv()+'\n【決算期別配当負担】\n'+div_fiscal.to_csv()+'\n【年次財務】\n'+f.to_csv()+'\n【取得注意】'+(div_note or '明示エラーなし・独立照合なし')+'\n初心者向けに配当利回り、増配率、減配回数、配当性向、FCF負担、配当の持続性と注意点を順に説明。会社予想と実績、暦年と決算期を区別し、公式IRで分割・特別配当・予想配当・配当方針を確認。売買断定なし。最後に理解確認の質問を1問。'
consultation(st,'35 配当学習相談用コピー',lesson,'ChatGPTに貼り付け、配当の見方を初心者向けに相談')
return_lesson=show_returns(st,return_annual,return_periods,ticker,name,market,stamp,p['日足基準日'],q['株価通貨'],VERSION,return_note)
profile,company_hist,company_ratios=research
company_lesson,valuation_history,valuation_summary=show_company(st,ticker,name,market,actual_kind,stamp,p['日足基準日'],VERSION,profile,company_hist,company_ratios,q,notes,history,sessions)
st.subheader('08 長期保有の相談資料')
text=f'【LONG HOLD v{VERSION}】{market}｜{ticker}｜{name}｜{actual_kind}\n取得JST={stamp}｜Yahoo Finance・独立照合なし。調整株価。年次資料の公表日未照合。\n【基本】既存ワインスタイン候補：{p["基本ステージ"]}／{p["基本理由"]}\n【独自・財務参考】\n'+table(q).to_csv(index=False)+'\n【年次データ】\n'+f.to_csv()+'\n【独自・価格参考】\n'+table(p).to_csv(index=False)+'\n【保有理由（本人記入）】\n'+(thesis or '未記入')+'\n【取得注意】'+(' / '.join(notes) or '明示エラーなし（欠損は未取得）')+'\n基本と独自を分け、保有理由の維持・業績悪化・割高感・次に確認する公式資料を初心者向けに解説。売買断定なし。金融・ETFは一般企業基準を適用しない。'
text+='\n'+lesson+'\n'+return_lesson+'\n'+company_lesson
consultation(st,'09 相談用コピー',text,'ChatGPTへ貼り付け、長期保有の根拠とリスクを相談')
b=BytesIO()
with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:
    for filename,frame in [('financials.csv',f),('weekly.csv',w),('monthly.csv',m),('daily_chart.csv',d.join(bh,how='left')),('annual_dividends.csv',dividends),('dividend_summary.csv',table(div_summary)),('dividend_fiscal.csv',div_fiscal),('annual_returns.csv',return_annual),('long_returns.csv',return_periods),('finance_summary.csv',table(q)),('price_summary.csv',table(p)),('acquisition_log.csv',pd.DataFrame(log))]: z.writestr(filename,frame.to_csv().encode('utf-8-sig'))
    z.writestr('consultation.txt',text.encode('utf-8'))
    z.writestr('dividend_consultation.txt',lesson.encode('utf-8'))
    z.writestr('return_consultation.txt',return_lesson.encode('utf-8'))
    z.writestr('company_consultation.txt',company_lesson.encode('utf-8'))
    z.writestr('company_annual.csv',company_hist.to_csv(index_label='決算期末').encode('utf-8-sig'))
    z.writestr('company_ratios.csv',company_ratios.to_csv(index=False).encode('utf-8-sig'))
    z.writestr('company_valuation_history.csv',valuation_history.to_csv(index=False).encode('utf-8-sig'))
    z.writestr('company_valuation_summary.csv',valuation_summary.to_csv(index=False).encode('utf-8-sig'))
st.download_button('10 分析資料ZIP保存',b.getvalue(),f'long_{ticker}_{p["日足基準日"]}.zip','application/zip')
st.download_button('11 相談文TXT保存',text,f'long_{ticker}.txt','text/plain')
st.caption('本アプリは学習用。企業価値や将来成長を保証せず、長期保有の成否・有効性は未検証。')
