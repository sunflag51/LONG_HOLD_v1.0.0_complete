"""Display-only mobile long-term chart; existing analysis is untouched."""
import json
from pathlib import Path
import pandas as pd
from mobile_chart218 import number

LABELS={'MA30':'30週線','MA12':'12か月線','MA24':'24か月線'}

def long_html(frame, title, unit, currency, history=None, mas=None, show_box=False, show_vol=False, show_rs=False):
    mas=[k for k in (mas if mas is not None else LABELS) if k in LABELS and k in frame]
    if frame.empty: raise ValueError('表示期間の確定足なし')
    h=history.reindex(frame.index) if show_box and unit=='日足' and history is not None else None
    ratios=pd.to_numeric(frame.get('RSRatio',pd.Series(index=frame.index,dtype=float)),errors='coerce')
    valid=ratios[(ratios>0)&(ratios.map(lambda v: number(v) is not None))]
    base=float(valid.iloc[0]) if len(valid) else None
    base_date=pd.Timestamp(valid.index[0]).strftime('%Y-%m-%d') if len(valid) else None
    rows=[]
    for dt,r in frame.iterrows():
        b={'date':pd.Timestamp(dt).strftime('%Y-%m-%d'), **{k:number(r.get(k)) for k in ('Open','High','Low','Close','Volume','RS126','RS252',*mas)}}
        b.update(RSIndex=number(r.get('RSRatio',float('nan'))/base*100) if base else None, RSMA20=number(r.get('RSMA20Ratio',float('nan'))/base*100) if base else None)
        if any(b[k] is None for k in ('Open','High','Low','Close')): raise ValueError('描画用株価に欠損')
        if h is not None:
            v=h.loc[dt]; b.update(box_id=number(v.get('darvas_box_id')),top=number(v.get('darvas_top')),bottom=number(v.get('darvas_bottom')),floor=number(v.get('darvas_protective_floor')),status=str(v.get('darvas_status','')))
        rows.append(b)
    payload=dict(rows=rows,title=title,unit=unit,currency=currency,mas=mas,box=h is not None and 'darvas_box_id' in h,vol=bool(show_vol),rs=bool(show_rs),rs_base=base_date)
    data=json.dumps(payload,ensure_ascii=False,allow_nan=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    return Path(__file__).with_name('mobile_long.html').read_text(encoding='utf-8').replace('__DATA__',data)
