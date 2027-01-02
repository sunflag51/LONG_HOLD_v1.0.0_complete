"""Supplementary research only; no changes to price/finance signals."""
import numpy as np
import pandas as pd
from long_core import series_from, number

CAP_NOTE = ('簡易ROIC＝営業利益×(1−実効税率)÷期首期末平均投下資本×100。投下資本＝普通株主資本＋有利子負債−現金同等物。'
            '実効税率＝法人税費用÷税引前利益（0〜100%のみ）。非支配持分・余剰現金などの扱いは企業公表ROICと異なり得る。'
            'WACCは根拠のない自動推定をしない。欠損は未計算。')
VALUE_NOTE = ('月末の配当未調整・分割調整済みCloseを使用。PER/PBRの自動参考は年次決算期末の180日後から550日後までを'
              '仮の利用期間とする（公表日は未確認、実際の当時の倍率ではない）。分割記録がある期間は1株値の基準が未確認のため計算しない。'
              '公式入力CSVがある場合は、公開日より後の取引日から使用し、分割調整済みのEPS/BPSを使用する。'
              '過去に公表された値の改訂・会計基準・通貨・株式分割等は要照合。配当利回りは過去365日実績、ゼロ記録は無配の確証ではない。低倍率だけでは割安と断定しない。')
FIELDS=['決算期末','公表日','EPS','BPS','通貨','資料URL']
METRICS=['PER参考','PBR参考','配当利回り%']

def add_capital(hist, income, balance, kind):
    h=hist.copy()
    for c,fr,names in [('税引前利益',income,['Pretax Income']),('法人税費用',income,['Tax Provision']),('期末普通株式数',balance,['Ordinary Shares Number'])]:
        h[c]=series_from(fr,names).reindex(h.index)
    h['実効税率%']=(100*h['法人税費用']/h['税引前利益']).where((h['税引前利益']>0)&(h['法人税費用']>=0)&(h['法人税費用']<=h['税引前利益']))
    eq=h['普通株主資本']; debt=h['総負債（有利子等）']; cash=h['現金等']
    cap=(eq+debt-cash).where((eq>0)&(debt>=0)&(cash>=0))
    h['期末投下資本']=cap.where(cap>0)
    gap=h.index.to_series().diff().dt.days.between(300,430)
    h['平均投下資本']=((h['期末投下資本']+h['期末投下資本'].shift())/2).where(gap)
    h['NOPAT参考']=h['営業利益']*(1-h['実効税率%']/100)
    h['ROIC参考%']=(100*h['NOPAT参考']/h['平均投下資本']).where(h['平均投下資本']>0)
    h['BPS参考']=(eq/h['期末普通株式数']).where((eq>0)&(h['期末普通株式数']>0))
    if kind!='一般事業会社': h[['実効税率%','期末投下資本','平均投下資本','NOPAT参考','ROIC参考%','BPS参考']]=np.nan
    return h.replace([np.inf,-np.inf],np.nan)

def official_input(raw,currency,asof):
    if raw is None: return None
    if not all(c in raw for c in FIELDS): raise ValueError('CSV列名が不足：'+','.join(FIELDS))
    a=raw[FIELDS].copy()
    for c in ['決算期末','公表日']: a[c]=pd.to_datetime(a[c],format='%Y-%m-%d',errors='coerce')
    for c in ['EPS','BPS']: a[c]=pd.to_numeric(a[c],errors='coerce')
    valid=(a['決算期末'].notna() & a['公表日'].notna() & (a['公表日']>=a['決算期末']) & (a['公表日']<=asof) & (a['通貨'].astype(str).str.upper()==currency) & a['資料URL'].astype(str).str.match(r'https?://') & (np.isfinite(a['EPS']) | np.isfinite(a['BPS'])))
    if not valid.all() or a['決算期末'].duplicated().any(): raise ValueError('日付・通貨・資料URL・数値・重複を確認してください。')
    return a.sort_values('決算期末')

def value_history(history,sessions,asof,hist,kind,price_currency,finance_currency,official=None):
    cols=['株価基準日','Close','決算期末','公表日（入力）','EPS','BPS','過去365日配当',*METRICS,'根拠','資料URL']
    empty=pd.DataFrame(columns=cols)
    asof=pd.Timestamp(asof).normalize()
    if not isinstance(history,pd.DataFrame) or history.empty or 'Close' not in history: return empty
    h=history.copy(); h.index=pd.to_datetime(h.index).tz_localize(None).normalize(); h=h.sort_index(); h=h.loc[~h.index.duplicated(keep=False)&(h.index<=asof)]
    s=pd.DatetimeIndex(sessions).tz_localize(None).normalize().unique().sort_values(); s=s[s<=asof]
    close=pd.to_numeric(h['Close'],errors='coerce'); div=pd.to_numeric(h['Dividends'],errors='coerce') if 'Dividends' in h else pd.Series(np.nan,index=h.index)
    splits=pd.to_numeric(h['Stock Splits'],errors='coerce') if 'Stock Splits' in h else pd.Series(np.nan,index=h.index)
    same=kind=='一般事業会社' and isinstance(price_currency,str) and price_currency==finance_currency and len(price_currency)==3 and price_currency.isalpha() and price_currency not in ('NAN','NIL')
    rows=[]
    dates=s[s>asof-pd.DateOffset(years=10)].to_series().groupby(s[s>asof-pd.DateOffset(years=10)].to_period('M')).last()
    for dt in dates:
        p=number(close.get(dt)); row={'株価基準日':dt,'Close':p,'根拠':'財務・価格不足／対象外'}
        if p is None or p<=0: rows.append(row); continue
        need=s[(s>dt-pd.Timedelta(days=365))&(s<=dt)]; dv=div.reindex(need)
        if len(need)>=180 and len(s) and s[0]<=dt-pd.Timedelta(days=365) and np.isfinite(dv).all() and (dv>=0).all():
            total=float(dv.sum()); row['過去365日配当']=total; row['配当利回り%']=100*total/p
        if same:
            if official is not None:
                a=official[(official['公表日']<dt)&(official['決算期末']>=dt-pd.Timedelta(days=550))]
                if len(a):
                    r=a.iloc[-1]; row.update({'決算期末':r['決算期末'],'公表日（入力）':r['公表日'],'EPS':r['EPS'],'BPS':r['BPS'],'根拠':'公式資料入力（利用者照合）','資料URL':r['資料URL']})
            else:
                a=hist[(hist.index<=dt-pd.Timedelta(days=180))&(hist.index>=dt-pd.Timedelta(days=550))]
                if len(a):
                    fiscal=a.index[-1]; r=a.iloc[-1]; split_need=s[(s>=fiscal)&(s<=asof)]; sp=splits.reindex(split_need)
                    if len(split_need) and s[0]<=fiscal and np.isfinite(sp).all() and (sp==0).all():
                        row.update({'決算期末':fiscal,'EPS':r.get('希薄化EPS'),'BPS':r.get('BPS参考'),'根拠':'180日仮ラグ・公表日未確認'})
                    else: row['根拠']='分割・履歴不足：1株値の基準未確認'
            for col,den in [('PER参考','EPS'),('PBR参考','BPS')]:
                v=number(row.get(den)); row[col]=p/v if v is not None and v>0 else np.nan
        rows.append(row)
    return pd.DataFrame(rows).reindex(columns=cols)

def value_summary(history,asof):
    out=[]; asof=pd.Timestamp(asof)
    for m in METRICS:
        for years in (5,10):
            rec={'指標':m,'期間':f'{years}年','有効月数':0,'目安月数':years*12,'状態':'比較保留'}
            if not history.empty:
                last=history.iloc[-1]; cur=number(last[m]); rec['現在']=cur if last['株価基準日']==asof else None
                past=history[(history['株価基準日']<asof)&(history['株価基準日']>asof-pd.DateOffset(years=years))]
                if m!='配当利回り%': past=past[past['根拠']==last['根拠']]
                vals=pd.to_numeric(past[m],errors='coerce').dropna(); vals=vals[np.isfinite(vals)]
                rec['有効月数']=len(vals)
                if len(vals): rec.update({'最小':vals.min(),'中央値':vals.median(),'平均':vals.mean(),'最大':vals.max()})
                if cur is not None and last['株価基準日']==asof and len(vals)>=12:
                    pct=100*((vals<cur).sum()+0.5*(vals==cur).sum())/len(vals); rec['現在の百分位%']=pct
                    low=pct<=25; high=pct>=75; label=('過去より低い水準' if low else '過去より高い水準' if high else '過去の中間水準')
                    if m=='配当利回り%': label+='（利回り）'
                    if len(vals)<years*12*.8: label='期間不足・取得分のみ：'+label
                    if m!='配当利回り%' and last['根拠']!='公式資料入力（利用者照合）': label='仮計算：'+label
                    rec['状態']=label
                    if m=='PER参考' and number(last['EPS']) is not None and last['EPS']>0: rec['中央値PERによる参考株価']=vals.median()*last['EPS']
            out.append(rec)
    return pd.DataFrame(out)
