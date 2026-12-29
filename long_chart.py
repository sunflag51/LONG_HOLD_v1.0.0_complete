"""Display-only charts. Does not change the existing LONG HOLD decisions."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from darvas_study import checked_history

UP,DOWN='#c62e37','#087e55'
COLORS={'MA30':'#2563eb','MA12':'#d97706','MA24':'#9333ea'}
LABELS={'MA30':'30週線','MA12':'12か月線','MA24':'24か月線'}
CONFIG={'displaylogo':False,'responsive':True,'scrollZoom':False,'modeBarButtonsToRemove':['lasso2d','select2d']}

def rs_history(d,ref,sessions):
    dates=sessions[(sessions>=d.index[0])&(sessions<=d.index[-1])]
    result=pd.DataFrame(index=dates)
    a=d.Close.reindex(dates)
    b=ref.Close.reindex(dates) if ref is not None else pd.Series(np.nan,index=dates)
    ratio=(a/b).where((a>0)&(b>0))
    result['RSRatio']=ratio
    result['RSMA20Ratio']=ratio.rolling(20,min_periods=20).mean()
    for n in (126,252):
        result[f'RS{n}']=(100*(ratio/ratio.shift(n)-1)).where(ratio.rolling(n+1).count()==n+1)
    return result

def daily_boxes(d,sessions):
    try:
        return checked_history(d,sessions,d.index[-1],include_research=False),''
    except Exception as e:
        return pd.DataFrame(index=d.index),str(e)

def reference_box_chart(d,sessions):
    """BOX & RS v2.1.9 default as-of date and 1050 calendar day input.

    Reuse acquired prices without an extra network request. Matching input
    prices and session calendar are required for identical BOX results.
    """
    if d is None or d.empty:
        raise ValueError('描画用の株価なし')
    end=pd.Timestamp(d.index[-1])
    start=end-pd.Timedelta(days=1050)
    scoped=d.loc[start:end]
    h=checked_history(scoped,sessions,end,include_research=False)
    return scoped.join(h,how='inner')


def chart_frame(d,w,m,ref,sessions,unit):
    weekly=w.set_index('Actual') if len(w) else pd.DataFrame(index=pd.DatetimeIndex([]))
    # Display averages only once the corresponding period is complete. Do not backfill.
    if 'MA30' in weekly and 'Quality' in weekly:
        weekly=weekly.copy(); weekly['MA30']=weekly.MA30.where(weekly.Quality)
    if unit=='日足':
        frame=d.copy()
        for src,keys in [(weekly,['MA30']),(m,['MA12','MA24'])]:
            for k in keys:
                if k in src: frame[k]=src[k].reindex(frame.index,method='ffill')
    elif unit=='週足': frame=weekly.copy()
    else: frame=m.copy()
    if frame.empty: return frame
    frame=frame.join(rs_history(d,ref,sessions).reindex(frame.index))
    return frame

def window(frame,years,end):
    return frame.loc[(frame.index>pd.Timestamp(end)-pd.DateOffset(years=int(years)))&(frame.index<=pd.Timestamp(end))]

def box_groups(history):
    if 'darvas_box_id' not in history: return []
    groups=[]
    for _,g in history.dropna(subset=['darvas_box_id','darvas_top','darvas_bottom']).groupby('darvas_box_id',sort=False):
        groups.append((g.index[0],g.index[-1],float(g.darvas_top.iloc[0]),float(g.darvas_bottom.iloc[0])))
    return groups

def price_figure(frame,title,unit,history=None,show_box=True,show_vol=True,show_rs=True,mas=None):
    if frame.empty: raise ValueError('表示期間の確定足なし')
    mas=list(COLORS) if mas is None else mas
    panels=['price']+(['vol'] if show_vol else [])+(['rs'] if show_rs else [])
    heights=[.62]+[.19]*(len(panels)-1)
    fig=make_subplots(rows=len(panels),cols=1,shared_xaxes=True,vertical_spacing=.055,row_heights=heights)
    x=frame.index.strftime('%Y-%m-%d').tolist()
    fig.add_trace(go.Candlestick(x=x,open=frame.Open,high=frame.High,low=frame.Low,close=frame.Close,increasing_line_color=UP,decreasing_line_color=DOWN,name=unit),row=1,col=1)
    if show_box and history is not None:
        h=history.reindex(frame.index)
        # Fixed levels are active from confirmation through the breach, inclusive.
        for a,b,top,floor in box_groups(h):
            fig.add_shape(type='rect',x0=a.strftime('%Y-%m-%d'),x1=b.strftime('%Y-%m-%d'),y0=floor,y1=top,fillcolor='rgba(76,176,213,.19)',line=dict(color='#287897',width=1),layer='below',row=1,col=1)
        if 'darvas_top' in h:
            for key,label in [('darvas_top','BOX天井'),('darvas_bottom','BOX床')]:
                # Markers also make a one-day confirmed box visible; never connect different boxes.
                fig.add_trace(go.Scatter(x=x,y=h[key],mode='markers',marker=dict(color='#287897',size=3,symbol='line-ew'),name=label,connectgaps=False),row=1,col=1)
            fig.add_trace(go.Scatter(x=x,y=h.darvas_protective_floor,mode='lines',line=dict(color='#9333ea',dash='dash',width=1.5),name='参考床',connectgaps=False),row=1,col=1)
    for k in mas:
        if k in frame:
            fig.add_trace(go.Scatter(x=x,y=frame[k],mode='lines',name=LABELS[k],line=dict(color=COLORS[k],width=1.6),connectgaps=False),row=1,col=1)
    colors=[UP if c>=o else DOWN for o,c in zip(frame.Open,frame.Close)]
    if show_vol:
        r=panels.index('vol')+1; fig.add_trace(go.Bar(x=x,y=frame.Volume,marker_color=colors,opacity=.65,name='出来高'),row=r,col=1); fig.update_yaxes(title_text='出来高',row=r,col=1)
    if show_rs:
        r=panels.index('rs')+1
        for k,label,color in [('RS126','半年RS','#2563eb'),('RS252','1年RS','#d97706')]:
            fig.add_trace(go.Scatter(x=x,y=frame[k],mode='lines',line=dict(color=color,width=1.6),name=label,connectgaps=False),row=r,col=1)
        fig.add_hline(y=0,line_dash='dot',line_color='#777',row=r,col=1); fig.update_yaxes(title_text='RS (%)',row=r,col=1)
    tickidx=np.unique(np.linspace(0,len(x)-1,min(5,len(x)),dtype=int)); ticks=[x[i] for i in tickidx]
    fig.update_xaxes(type='category',categoryorder='array',categoryarray=x,tickmode='array',tickvals=ticks,ticktext=[v[:7] if unit!='日足' or len(x)>250 else v[2:] for v in ticks],rangeslider_visible=False,showgrid=False)
    fig.update_yaxes(side='right',gridcolor='#e2e5e9',zeroline=False,automargin=True)
    fig.update_layout(template='plotly_white',title=dict(text=title,font=dict(size=15),x=.02),height=650 if len(panels)>1 else 460,margin=dict(l=10,r=12,t=48,b=30),font=dict(color='#161616',size=11),legend=dict(orientation='h',y=-.12,x=0,font=dict(size=10)),hovermode='x',dragmode='pan',paper_bgcolor='white',plot_bgcolor='white')
    return fig

def finance_figure(s,title,unit):
    s=pd.to_numeric(s,errors='coerce').sort_index()
    x=[str(t.date()) if hasattr(t,'date') else str(t) for t in s.index]
    fig=go.Figure(go.Bar(x=x,y=s,marker_color=['#c62e37' if v>=0 else '#087e55' for v in s],hovertemplate='%{x}<br>%{y:,.2f}<extra></extra>'))
    fig.update_layout(template='plotly_white',height=300,title=dict(text=title,font=dict(size=15)),margin=dict(l=10,r=10,t=42,b=25),yaxis_title=unit,xaxis_type='category',font=dict(color='#161616'),showlegend=False)
    return fig

def dividend_years(s,first_year,last_year):
    if not isinstance(s,pd.Series) or s.empty: return pd.Series(dtype=float)
    x=pd.to_numeric(s,errors='coerce'); x.index=pd.to_datetime(x.index).tz_localize(None)
    x=x[(x.index.year>=first_year)&(x.index.year<=last_year)]
    # No event is not proof of zero dividends: missing years remain unknown.
    return x.groupby(x.index.year).sum(min_count=1).reindex(range(first_year,last_year+1))
