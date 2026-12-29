"""Long-horizon study. No investment instructions; no imputation of missing fundamentals."""
import numpy as np
import pandas as pd
from market_detail import basic_weekly_regime, S2, S4, UNKNOWN


def number(v):
    try:
        v=float(v)
        return v if np.isfinite(v) else None
    except (ValueError,TypeError): return None


def ratio(a,b):
    a,b=number(a),number(b)
    return a/b if a is not None and b is not None and b>0 else None


def series_from(frame, names):
    if not isinstance(frame,pd.DataFrame) or frame.empty: return pd.Series(dtype=float)
    for name in names:
        if name in frame.index:
            s=frame.loc[name]
            if not isinstance(s,pd.Series): continue
            s=pd.to_numeric(s,errors='coerce'); s.index=pd.to_datetime(s.index,errors='coerce').tz_localize(None).normalize()
            s=s[s.index.notna()]; s=s[~s.index.duplicated(keep=False)].sort_index()
            return s
    return pd.Series(dtype=float)


def annual_table(income,balance,cash,today):
    fields={
        '売上高':(income,['Total Revenue']), '純利益':(income,['Net Income Common Stockholders','Net Income']),
        '希薄化EPS':(income,['Diluted EPS']), '営業CF':(cash,['Operating Cash Flow','Total Cash From Operating Activities']),
        '設備投資':(cash,['Capital Expenditure']), '自己資本':(balance,['Stockholders Equity','Common Stock Equity']),
        '総負債（有利子等）':(balance,['Total Debt']), '現金等':(balance,['Cash And Cash Equivalents'])}
    f=pd.DataFrame({k:series_from(a,b) for k,(a,b) in fields.items()}).sort_index()
    f.index=pd.DatetimeIndex(f.index)
    f=f.loc[f.index<=pd.Timestamp(today).normalize()].tail(6)
    f['簡易FCF']=f['営業CF']-f['設備投資'].abs()
    gap=f.index.to_series().diff().dt.days.between(300,430)
    avg_equity=(f['自己資本']+f['自己資本'].shift())/2
    f['ROE%']=(100*f['純利益']/avg_equity).where(gap & (f['自己資本']>0) & (f['自己資本'].shift()>0))
    f['負債/自己資本']= (f['総負債（有利子等）']/f['自己資本']).where((f['自己資本']>0)&(f['総負債（有利子等）']>=0))
    return f.replace([np.inf,-np.inf],np.nan)


def cagr3(f,col):
    if len(f)<4: return None
    s=f[col].tail(4); gaps=s.index.to_series().diff().iloc[1:].dt.days
    if s.isna().any() or (s<=0).any() or not gaps.between(300,430).all(): return None
    return 100*((s.iloc[-1]/s.iloc[0])**(1/3)-1)


def fundamentals(f,info,kind,today):
    pe=number(info.get('trailingPE')); pe=pe if pe is not None and pe>0 else None
    pb=number(info.get('priceToBook')); pb=pb if pb is not None and pb>0 else None
    currency=info.get('financialCurrency') or '不明'; price_currency=info.get('currency') or '不明'
    out={'決算期末':str(f.index[-1].date()) if len(f) else '未取得','財務通貨':currency,'株価通貨':price_currency,'実績PER（配信元）':pe,'PBR（配信元）':pb,'売上3年CAGR%':cagr3(f,'売上高'),'EPS3年CAGR%':cagr3(f,'希薄化EPS')}
    g=out['EPS3年CAGR%']; out['過去成長率PEG参考']=ratio(pe,g)
    for col in ['純利益','簡易FCF','ROE%','負債/自己資本','自己資本']:
        out[col]=number(f[col].iloc[-1]) if len(f) else None
    out['直近3期FCFプラス']=bool((f['簡易FCF'].tail(3)>0).all()) if len(f)>=3 and f['簡易FCF'].tail(3).notna().all() and f.index.to_series().diff().tail(2).dt.days.between(300,430).all() else None
    age=(pd.Timestamp(today).normalize()-f.index[-1]).days if len(f) else None
    out['決算期末から日数']=age
    if kind!='一般事業会社':
        out['財務確認']='専用指標・公式資料の確認が必要（一般企業ルール対象外）'
        if kind=='ETF・投資信託': out['財務確認']='企業財務対象外：指数・経費率・分散・運用方針を確認'
    elif age is None or age>550:
        out['財務確認']='資料不足・古い決算：保留'
    elif any(out[k] is not None and out[k]<=0 for k in ['純利益','簡易FCF','EPS3年CAGR%','自己資本']) or out['直近3期FCFプラス'] is False:
        out['財務確認']='利益・資金・資本の再確認（欠損項目は別途確認）'
    elif any(out[k] is None for k in ['純利益','簡易FCF','ROE%','負債/自己資本','EPS3年CAGR%','直近3期FCFプラス']):
        out['財務確認']='資料不足：保留'
    else: out['財務確認']='利益とFCFが正、EPS成長が正（競争力・割高感は別途確認）'
    return out


def monthly(d,sessions):
    result=[]
    for period,g in d.groupby(d.index.to_period('M')):
        need=sessions[sessions.to_period('M')==period]
        if len(need) and g.index[-1]>=need[-1] and not len(need.difference(g.index)):
            result.append(dict(日付=g.index[-1],Open=g.Open.iloc[0],High=g.High.max(),Low=g.Low.min(),Close=g.Close.iloc[-1],Volume=g.Volume.sum(),period=period))
    if not result: return pd.DataFrame(columns=['Open','High','Low','Close','Volume','MA12','MA24'])
    f=pd.DataFrame(result).set_index('日付')
    # Missing entire months must invalidate moving averages rather than skip over the gap.
    p=f.set_index('period').Close.reindex(pd.period_range(f.period.iloc[0],f.period.iloc[-1],freq='M'))
    for n in (12,24): f[f'MA{n}']=p.rolling(n).mean().reindex(f.period).to_numpy()
    return f.drop(columns='period')


def relative(d,ref,sessions,n):
    if ref is None: return None
    end=d.index[-1]; dates=sessions[sessions<=end][-(n+1):]
    if len(dates)!=n+1 or len(dates.difference(d.index)) or len(dates.difference(ref.index)): return None
    a,b=dates[0],dates[-1]
    return 100*((d.Close.loc[b]/d.Close.loc[a])/(ref.Close.loc[b]/ref.Close.loc[a])-1)


def technical(d,ref,sessions):
    w=basic_weekly_regime(d,sessions); m=monthly(d,sessions)
    a=w.iloc[-1] if len(w) else None; b=m.iloc[-1] if len(m) else None
    p=d.Close.iloc[-1]; required=sessions[sessions<=d.index[-1]][-252:]
    high=d.loc[required,'High'].max() if len(required)==252 and not len(required.difference(d.index)) else np.nan
    out={'日足基準日':str(d.index[-1].date()),'調整価格':float(p),'週足日':str(a.Actual.date()) if a is not None else '未確認','基本ステージ':a.Stage if a is not None else UNKNOWN,'基本理由':a.StageReason if a is not None else '週足不足','30週線':number(a.MA30) if a is not None else None,'30週線前週比%':number(a.MAChange1) if a is not None else None,'月足日':str(m.index[-1].date()) if len(m) else '未確認','月終値':number(b.Close) if b is not None else None,'12か月線':number(b.MA12) if b is not None else None,'24か月線':number(b.MA24) if b is not None else None,'252日高値から%':number(100*(p/high-1)),'対市場RS126%':relative(d,ref,sessions,126),'対市場RS252%':relative(d,ref,sessions,252)}
    closed_months=[g.index[-1] for _,g in pd.Series(index=sessions,data=0).groupby(sessions.to_period('M')) if g.index[-1]<=d.index[-1]]
    month_current=bool(len(m) and closed_months and m.index[-1]==closed_months[-1])
    if out['基本ステージ']==UNKNOWN or out['12か月線'] is None or not month_current: lab='価格資料不足・移行期：確認'
    elif out['基本ステージ']==S4 and out['月終値']<out['12か月線']: lab='週・月とも弱い：保有根拠を再確認'
    elif out['基本ステージ']==S2 and out['月終値']>out['12か月線']: lab='週・月の方向良好：業績と割高感を別途確認'
    else: lab='週・月の方向が混在：経過確認'
    out['独自価格補助']=lab
    return out,w,m
