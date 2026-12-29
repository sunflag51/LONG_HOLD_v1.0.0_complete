"""Beginner-facing return lesson, no signals."""
import pandas as pd
import plotly.graph_objects as go
from return_study import NOTE,PRICE,INCOME,TOTAL,REINV
from copy_ui import consultation


def show_returns(st,annual,periods,ticker,name,market,stamp,price_date,currency,version,warning):
    st.subheader('36 トータルリターン学習｜株価＋配当')
    st.write('株価でいくら増減し、配当でいくら受け取り、合わせていくら増減したかを確認します。')
    st.caption('過去実績であり、将来予想ではありません。配当は現金で保有した場合を標準表示。RS（市場に対する強さ）とは別です。')
    if warning: st.warning('配当・価格履歴の取得注意：'+warning)
    complete=annual.iloc[:-1]
    available=annual.index[annual[PRICE].notna()].tolist()
    if available:
        opts=list(reversed(available)); default=next((i for i,x in enumerate(opts) if '途中' not in x),0)
        year=st.selectbox('まず1年を選んで勉強する',opts,index=default,key='lh106_year')
        row=annual.loc[year]
        for label,col in [('① 株価の値上がり・値下がり',PRICE),('② 配当等から得た収益',INCOME),('③ 合計の収益率',TOTAL)]:
            v=row[col]; st.metric(label,f'{v:+.2f}%' if pd.notna(v) else '未確認')
        st.caption(f'基準：{row["期首日"]} → {row["期末日"]}。すべて期首株価を分母に計算。現在の配当利回りとは異なります。')
        amount=st.number_input(f'学習用の当初投資金額（{currency}・端株を仮定）',min_value=1.0,value=100000.0 if market=='日本株' else 1000.0,step=1000.0 if market=='日本株' else 100.0,key='lh106_amount')
        if pd.notna(row[TOTAL]):
            price_gain=amount*row[PRICE]/100; cash=amount*row[INCOME]/100
            st.write(f'株価の損益：{price_gain:+,.2f} ／ 配当等：{cash:+,.2f} ／ 合計損益：{price_gain+cash:+,.2f} {currency}')
            st.metric('期末株価評価額＋受取配当等',f'{amount+price_gain+cash:,.2f} {currency}')
        else: st.info('配当込みの損益は未確認です。欠損をゼロとして計算しません。')
        if pd.notna(row[REINV]): st.caption(f'配当再投資の配信元参考：{row[REINV]:+.2f}%（調整終値の比率。配当は二重加算しない）')
    else: st.info('年初・年末と期間中の価格履歴が不足しています。')
    view=st.radio('過去10完了暦年のグラフ',['合計','株価と配当の内訳','再投資参考'],horizontal=True,key='lh106_view')
    cols={'合計':[TOTAL],'株価と配当の内訳':[PRICE,INCOME],'再投資参考':[REINV]}[view]
    if complete[cols].notna().any().any():
        fig=go.Figure()
        for c in cols:
            vals=complete[c]; colors=('#2563eb' if c==PRICE else '#d97706') if len(cols)>1 else ['#b91c1c' if pd.notna(x) and x>=0 else '#15803d' for x in vals]
            fig.add_bar(x=complete.index.tolist(),y=vals.tolist(),name=c,marker_color=colors,hovertemplate='%{x}年<br>%{y:+.2f}%<extra></extra>')
        fig.update_layout(template='plotly_white',height=360,margin=dict(l=8,r=8,t=12,b=30),barmode='group',legend=dict(orientation='h',y=-.2),xaxis=dict(type='category',tickangle=-45),yaxis=dict(ticksuffix='%',zeroline=True,zerolinecolor='#666'),showlegend=len(cols)>1)
        st.plotly_chart(fig,use_container_width=True,config={'displayModeBar':False},key='lh106_returns_chart')
    else: st.info('選択したグラフの有効な履歴がありません。')
    st.caption('空欄は未確認。赤＝プラス、緑＝マイナス（合計・再投資）、内訳は青＝株価、オレンジ＝配当等。棒をタップすると値を確認できます。')
    st.dataframe(annual[[PRICE,INCOME,TOTAL,REINV,'取得状況']].sort_index(ascending=False),use_container_width=True)
    st.write('**1・3・5・10年の長期成績（前年末まで）**')
    st.dataframe(periods[[TOTAL,'年平均収益率%（再投資なし）',REINV,'年平均収益率%（再投資参考）','取得状況']],use_container_width=True)
    st.caption('年平均は最終資産を毎年一定の率で増減したと仮定した複利換算。各年の単純平均ではありません。再投資なしは配当を現金で保有。')
    with st.expander('計算元の株価・配当・日付を確認'):
        st.dataframe(annual,use_container_width=True); st.dataframe(periods,use_container_width=True)
    st.caption(NOTE)
    lesson=(f'【LONG HOLD v{version} トータルリターン学習】{market}｜{ticker}｜{name}\n取得JST={stamp}／価格日={price_date}／価格通貨={currency}\n{NOTE}\n'
            '【完了10暦年＋今年途中】\n'+annual.to_csv()+'\n【長期1・3・5・10年（前年末まで）】\n'+periods.to_csv()+'\n【取得注意】'+(warning or '公式未照合')+
            '\n初心者向けに株価騰落率、配当等収益率、合計、再投資参考、年平均を順に解説。プラス・マイナス年を比較し、配当が株価下落を補えたかを説明。RS・現在利回り・将来予想と区別。欠損は推測しない。通貨・税・手数料を区別し売買断定なし。最後に理解確認を1問。')
    consultation(st,'37 トータルリターン相談用コピー',lesson,'ChatGPTへ貼り付け、株価と配当の合計を初心者向けに学習')
    return lesson
