"""Dividend study only; no buy/sell signals. Calendar and fiscal periods kept separate."""
import numpy as np
import pandas as pd

NOTE = ('Yahoo Financeの支払記録（権利落ち日基準・暦年）を集計。配信元の株式分割調整を前提とし、'
        '二重調整しない。分割・特別配当・記録の完全性は公式IRで要照合。配当なしの年と未取得は区別できないため空欄。'
        '年間配当予想ではなく実績参考。')

def study(history, sessions, today, asof):
    today, asof = pd.Timestamp(today).normalize(), pd.Timestamp(asof).normalize()
    years = range(today.year-10, today.year)
    a = pd.DataFrame(index=pd.Index(years,name='暦年'), columns=['年間配当（1株）','前年差','増減率%','比較','分割記録','取得状況'])
    a['取得状況']='未取得'; a['比較']='不明'
    s = dict.fromkeys(['有効年数','比較可能回数','増配回数','減配回数','据置回数','直近連続増配回数（確認範囲）','10年窓CAGR%（9年間隔）','直近年増減率%','直近12か月配当（1株）','配当調整なし終値','実績参考利回り%'])
    if isinstance(history,pd.DataFrame) and not history.empty and {'Close','Dividends'}.issubset(history.columns):
        h=history.copy(); h.index=pd.to_datetime(h.index).tz_localize(None).normalize(); h=h.sort_index()
        h=h.loc[~h.index.duplicated(keep=False) & (h.index<=asof)]
        sessions=pd.DatetimeIndex(sessions).tz_localize(None).normalize().unique().sort_values()
        close=pd.to_numeric(h.Close,errors='coerce'); div=pd.to_numeric(h.Dividends,errors='coerce')
        def covered(start,end):
            need=sessions[(sessions>=start)&(sessions<=end)]
            if len(need)==0 or len(need.difference(h.index)): return False
            c=close.reindex(need); v=div.reindex(need)
            return bool(np.isfinite(c).all() and (c>0).all() and np.isfinite(v).all() and (v>=0).all())
        for y in years:
            start,end=pd.Timestamp(y,1,1),pd.Timestamp(y,12,31)
            mask=(h.index>=start)&(h.index<=end)
            if 'Stock Splits' in h:
                sp=pd.to_numeric(h.loc[mask,'Stock Splits'],errors='coerce'); a.loc[y,'分割記録']=int((sp>0).sum()) if len(sp) and sp.notna().all() else None
            if not covered(start,end): a.loc[y,'取得状況']='履歴不足'; continue
            x=div.loc[mask]
            if x.sum()<=0: a.loc[y,'取得状況']='支払記録なし・要照合'; continue
            a.loc[y,'年間配当（1株）']=float(x.sum()); a.loc[y,'取得状況']='配信元記録あり・未照合'
        begin=asof-pd.DateOffset(years=1)
        if covered(begin+pd.Timedelta(days=1),asof) and asof in close.index:
            v=div.loc[(div.index>begin)&(div.index<=asof)].sum(); c=close.loc[asof]
            if v>0 and c>0 and np.isfinite(c):
                s.update({'直近12か月配当（1株）':float(v),'配当調整なし終値':float(c),'実績参考利回り%':float(100*v/c)})
    v=pd.to_numeric(a['年間配当（1株）'],errors='coerce'); prev=v.shift(); valid=v.notna() & prev.notna() & (prev>0)
    delta=(v-prev).where(valid); same=np.isclose(v,prev,rtol=1e-8,atol=1e-8)&valid
    delta=delta.mask(same,0); a['年間配当（1株）']=v; a['前年差']=delta; a['増減率%']=100*delta/prev
    a.loc[valid & (delta>0),'比較']='増配'; a.loc[valid & (delta<0),'比較']='減配'; a.loc[same,'比較']='据置'
    n=int(valid.sum()); s['有効年数']=int(v.notna().sum()); s['比較可能回数']=n
    if n:
        for label in ['増配','減配','据置']: s[label+'回数']=int((a['比較']==label).sum())
    if valid.iloc[-1]:
        s['直近年増減率%']=float(a['増減率%'].iloc[-1]); count=0
        for label in reversed(a['比較'].tolist()):
            if label!='増配': break
            count+=1
        s['直近連続増配回数（確認範囲）']=count
    if v.notna().all() and (v>0).all(): s['10年窓CAGR%（9年間隔）']=float(100*((v.iloc[-1]/v.iloc[0])**(1/9)-1))
    return a,s


def fiscal_dividends(finance,cash,kind):
    from long_core import series_from
    result=pd.DataFrame(index=finance.index,columns=['普通株配当支払額','配当支払総額','現金支払ベース配当性向%（参考）','簡易FCF配当負担%','負担計算の配当種別'])
    if kind!='一般事業会社' or finance.empty: return result
    for label,field in [('普通株配当支払額','Common Stock Dividend Paid'),('配当支払総額','Cash Dividends Paid')]:
        vals=series_from(cash,[field]).reindex(finance.index)
        # Cash flow statements may use negative outflow signs.
        result[label]=vals.abs()
    common=result['普通株配当支払額']; total=result['配当支払総額']; net=finance['純利益']; fcf=finance['簡易FCF']
    result['現金支払ベース配当性向%（参考）']=100*common/net.where(net>0)
    paid=total.combine_first(common); result['簡易FCF配当負担%']=100*paid/fcf.where(fcf>0)
    result.loc[total.notna(),'負担計算の配当種別']='総額'; result.loc[total.isna() & common.notna(),'負担計算の配当種別']='普通株のみ'
    return result.replace([np.inf,-np.inf],np.nan)

FISCAL_NOTE='財務決算期ごとの現金支払額による参考比率。会社公表の配当性向（当期配当÷EPS）とは異なる。利益・FCFが非正の場合は比率を表示せず原数値を確認。金融・ETF・分類未確認は対象外。'
