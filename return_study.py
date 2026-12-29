"""Calendar-year returns from one unadjusted-history request; independent of signals."""
import numpy as np
import pandas as pd

NOTE = ('Yahoo FinanceのClose（配当未調整・分割調整済みを前提）と権利落ち日ベースの配当・分配金を使用。'
        '株価騰落率＝(期末Close÷期首Close−1)×100、配当等収益率＝期間配当等÷期首Close×100。'
        '合計＝両者の和（配当を現金で保持、税・手数料・為替なし）。期首は前年最終取引日。'
        '再投資参考はAdj Closeの比率のみを使用し、配当を再加算しない。配信元単独・公式未照合。'
        'その他分配列（Capital Gains）がない場合は記録なしとして扱う。分割・特別配当・分配金・記録欠損は公式資料で要確認。ゼロ記録は無配確定ではない。'
        '完了10暦年と今年途中を分離。過去実績は将来予想ではない。')
PRICE='株価騰落率%'; INCOME='配当等収益率%'; TOTAL='合計収益率%（再投資なし）'; REINV='再投資参考収益率%'
COLS=['期首日','期末日','期首株価','期末株価','配当（1株）','その他分配（1株）',PRICE,INCOME,TOTAL,REINV,'取得状況']

def study_returns(history,sessions,today,asof):
    today=pd.Timestamp(today).normalize(); asof=pd.Timestamp(asof).normalize()
    years=list(range(today.year-10,today.year+1))
    annual=pd.DataFrame(index=pd.Index([str(y) if y<today.year else f'{y}年途中' for y in years],name='暦年'),columns=COLS)
    long=pd.DataFrame(index=pd.Index([f'{n}年' for n in (1,3,5,10)],name='期間（前年末まで）'),columns=COLS+['年平均収益率%（再投資なし）','年平均収益率%（再投資参考）'])
    annual['取得状況']='未取得'; long['取得状況']='未取得'
    if not isinstance(history,pd.DataFrame) or history.empty or 'Close' not in history: return annual,long
    h=history.copy(); h.index=pd.to_datetime(h.index).tz_localize(None).normalize(); h=h.sort_index(); h=h.loc[~h.index.duplicated(keep=False)&(h.index<=asof)]
    s=pd.DatetimeIndex(sessions).tz_localize(None).normalize().unique().sort_values()
    def col(name): return pd.to_numeric(h[name],errors='coerce') if name in h else pd.Series(np.nan,index=h.index)
    close=col('Close'); adj=col('Adj Close'); div=col('Dividends'); gains=col('Capital Gains') if 'Capital Gains' in h else pd.Series(0.,index=h.index)
    def valid(x,positive=False): return bool(np.isfinite(x).all() and ((x>0) if positive else (x>=0)).all())
    def period(start_year,end_year,partial=False):
        out={'取得状況':'履歴不足・未計算'}
        before=s[s<pd.Timestamp(start_year,1,1)]; end=min(pd.Timestamp(end_year,12,31),asof) if partial else pd.Timestamp(end_year,12,31)
        inside=s[(s>=pd.Timestamp(start_year,1,1))&(s<=end)]
        if not len(before) or not len(inside) or before[-1].year!=start_year-1 or (not partial and (asof<inside[-1] or inside[-1].year!=end_year)) or (partial and inside[-1]!=asof): return out
        if not partial and (not (s>end).any()): return out
        a,b=before[-1],inside[-1]; out.update({'期首日':str(a.date()),'期末日':str(b.date())})
        need=inside.insert(0,a); c=close.reindex(need)
        if not valid(c,True): return out
        # Yahoo Close is split-adjusted. Extremely large one-day moves warrant review, not auto-rescaling.
        if (c.pct_change(fill_method=None).abs()>0.4).any(): out['取得状況']='40%超の日次価格変動・分割等要確認'; return out
        p0,p1=float(c.iloc[0]),float(c.iloc[-1]); pr=100*(p1/p0-1)
        out.update({'期首株価':p0,'期末株価':p1,PRICE:pr,'取得状況':'株価のみ・配当記録不足'})
        v,g=div.reindex(inside),gains.reindex(inside); ac=adj.reindex(need)
        if valid(ac,True): out[REINV]=100*(float(ac.iloc[-1])/float(ac.iloc[0])-1)
        if not valid(v) or not valid(g): return out
        # Do not silently discard off-calendar positive distributions.
        extra=h.index[(h.index>a)&(h.index<=b)].difference(inside)
        if len(extra) and ((div.reindex(extra).fillna(0)>0).any() or (gains.reindex(extra).fillna(0)>0).any()):
            out['取得状況']='取引日外の配当記録・要照合'; return out
        dv,gv=float(v.sum()),float(g.sum()); income=100*(dv+gv)/p0
        out.update({'配当（1株）':dv,'その他分配（1株）':gv})
        if dv+gv==0:
            # A zero event history by itself cannot establish no dividend.
            if REINV not in out or not np.isclose(out[REINV],pr,atol=.05,rtol=0):
                out['取得状況']='配当記録ゼロ・調整価格と未一致または未取得'; return out
            out['取得状況']='配当記録ゼロ・無配未確定（同一配信元参考）'
        else: out['取得状況']='配信元記録あり・公式未照合'
        out.update({INCOME:income,TOTAL:pr+income})
        return out
    for y,label in zip(years,annual.index):
        for k,v in period(y,y,y==today.year).items(): annual.loc[label,k]=v
    for n,label in zip((1,3,5,10),long.index):
        out=period(today.year-n,today.year-1)
        for k,v in out.items(): long.loc[label,k]=v
        for k,target in [(TOTAL,'年平均収益率%（再投資なし）'),(REINV,'年平均収益率%（再投資参考）')]:
            if k in out and out[k]>-100: long.loc[label,target]=100*((1+out[k]/100)**(1/n)-1)
    for frame in (annual,long):
        for c in frame.columns.difference(['期首日','期末日','取得状況']): frame[c]=pd.to_numeric(frame[c],errors='coerce')
    return annual,long
