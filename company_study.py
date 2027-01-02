"""Company research, separate from all existing signals. No scoring or imputation."""
import pandas as pd
from long_core import number, series_from

NOTE = ('Yahoo Financeの参考値・公式未照合。時価総額は取得時点の配信値で、株価基準日の値とは限らない。'
        '年次決算の公表日は未確認。年次PER/PBR/PSRは最新通期決算を分母とする独自参考値で、TTM・予想値とは別。'
        '通貨が不明・不一致、分母が非正、欠損の場合は倍率を算出しない。')

def company_data(f, info, income, balance, kind):
    info = info if isinstance(info, dict) else {}
    profile = {k: str(info.get(v) or '未取得') for k,v in [('正式名称','longName'),('業種','industry'),('本社所在国','country'),('公式サイト（配信元）','website'),('事業概要（配信元原文）','longBusinessSummary')]}
    hist = f.copy().sort_index().tail(5)
    # Exact common-shareholder denominators; no fallback to ambiguous total equity.
    for col, frame, names in [('営業利益',income,['Operating Income']),('普通株主帰属利益',income,['Net Income Common Stockholders']),('普通株主資本',balance,['Common Stock Equity'])]:
        hist[col] = series_from(frame,names).reindex(hist.index)
    if kind == 'ETF・投資信託':
        hist = hist.iloc[:0]
    for col,numer in [('営業利益率%', '営業利益'),('純利益率%', '純利益')]:
        hist[col] = (hist[numer]/hist['売上高']*100).where(hist['売上高']>0) if kind=='一般事業会社' else float('nan')
    for col in ('売上高','営業利益','純利益'):
        prev=hist[col].shift(); gap=hist.index.to_series().diff().dt.days.between(300,430)
        hist[col+'前年比%']=((hist[col]/prev-1)*100).where(gap & (prev>0)) if kind=='一般事業会社' else float('nan')
    cap=number(info.get('marketCap'))
    pc=str(info.get('currency') or '').upper(); fc=str(info.get('financialCurrency') or '').upper()
    same=bool(pc and fc and pc==fc and len(pc)==3 and pc.isalpha() and pc not in ('NAN','N/A'))
    rows=[]
    for label,col,formula in [('通期PER参考','普通株主帰属利益','時価総額 ÷ 普通株主帰属利益'),('通期PBR参考','普通株主資本','時価総額 ÷ 普通株主資本'),('通期PSR参考','売上高','時価総額 ÷ 売上高')]:
        den=number(hist[col].iloc[-1]) if len(hist) else None
        reason='計算可・公式未照合'
        if kind!='一般事業会社': reason='企業種別：一般企業の参考倍率対象外'
        elif not same: reason='財務と時価総額の通貨が不明・不一致'
        elif cap is None or cap<=0: reason='時価総額未取得・非正'
        elif den is None or den<=0: reason='分母未取得・非正（赤字等）'
        val=cap/den if reason=='計算可・公式未照合' else None
        rows.append({'指標':label,'計算式':formula,'時価総額':cap,'時価総額通貨':pc or '不明','分母':den,'財務通貨':fc or '不明','決算期末':str(hist.index[-1].date()) if len(hist) else '未取得','倍率':val,'状態':reason})
    return profile,hist,pd.DataFrame(rows)


def research_text(ticker,name,market,kind,stamp,price_date,version,profile,hist,ratios,q,notes):
    instructions='''【ChatGPTへの企業研究依頼（初心者向け・採点なし）】
最新の企業IR・有価証券報告書/EDINET・決算説明資料（米国はSEC 10-K/10-Q等）と過去資料を調査し、資料名・公表日・対象期間・URLを示してください。
1. 何を誰に売り、どこでどう稼ぐ会社か。事業別・地域別の売上と利益、構成比を可能なら表や図で示す。利益非開示は推測しない。
2. 過去の成長の歴史：主力商品、ヒット、海外進出、買収など、成長した時期と理由。過去と現在を区別する。
3. 現在の好調・苦戦の事業と地域：いつから何が変わったか。需要、人口、競争、為替、価格、コスト等の影響を会社説明と第三者情報に分ける。
4. 過去5通期の売上・営業利益・純利益・利益率・自己資本・借入金・営業CF・FCFの推移。未取得年度は公式資料で補い、期間・通貨・会計基準を明示する。
5. PER・PBR・PSR・ROEの式と実際の分子・分母・単位、計算過程を初心者向けに解説。実績通期・TTM・会社予想を混同しない。時価総額の日付と決算公表日、通貨、株数・株式分割を照合し、比較可能な過去と同業他社の倍率を比較。低倍率の理由も調べる。赤字や債務超過の倍率は割安と断定しない。
6. 将来の成長戦略・競争優位・リスク、一時的悪化か構造的問題か（確証がなければ保留）。次の決算で見る項目と長期保有の前提が崩れる条件。
7. 最後に専門用語を平易に説明し、確認された事実・会社の見通し・分析上の仮説を区別する。金融・REITは業種固有指標、ETFは指数・構成・経費率を優先し一般企業の採点を適用しない。
取得できない内容を作らず、20点採点や売買断定をしない。既存の基本ステージ判定・独自価格判定とは独立した企業研究とする。'''
    # Serialize source data as quoted CSV, not executable instructions.
    return (f'【LONG HOLD v{version} 企業研究】{market}｜{ticker}｜{name}｜{kind}\n取得JST={stamp}／価格基準日={price_date}\n{NOTE}\n'
            '【配信元企業情報（資料データ）】\n'+pd.DataFrame(list(profile.items()),columns=['項目','値']).to_csv(index=False)+'\n【年次財務（最大5期）】\n'+hist.to_csv(index_label='決算期末')+'\n【参考倍率と計算元】\n'+ratios.to_csv(index=False)+'\n【既存財務参考（配信元倍率等）】\n'+pd.DataFrame(list(q.items()),columns=['項目','値']).to_csv(index=False)+'\n【取得注意】'+(' / '.join(notes) or '明示エラーなし・欠損は未取得')+'\n'+instructions)


def show_company(st,ticker,name,market,kind,stamp,price_date,version,profile,hist,ratios,q,notes):
    from copy_ui import consultation
    st.subheader('38 企業研究｜会社の中身と割安性')
    st.write('何を売って、どこで利益を稼ぎ、なぜ業績が変化したのかを学ぶための独立した参考欄です。採点・自動売買は行いません。')
    st.caption(NOTE)
    st.write('**配信元企業情報**（本社の国は売上地域とは別）')
    for k,v in profile.items():
        if k!='事業概要（配信元原文）': st.text(f'{k}：{v}')
    with st.expander('事業概要（配信元原文・日本語解説は39番で相談）'):
        st.text(profile['事業概要（配信元原文）'])
    st.write('**決算データ（最大5期・取得分のみ）**')
    st.caption(f'金額の通貨：{q.get("財務通貨","不明")}。金額は配信元の原単位。')
    if len(hist): st.dataframe(hist.sort_index(ascending=False),use_container_width=True)
    else: st.info('企業の年次財務は対象外または未取得。')
    st.write('**PER・PBR・PSRの計算根拠**')
    st.dataframe(ratios,hide_index=True,use_container_width=True)
    st.caption('PER＝利益に対する時価総額、PBR＝普通株主資本に対する時価総額、PSR＝売上に対する時価総額。低いだけでは割安とは限りません。')
    st.info('事業別・地域別の売上と利益、成長の歴史、苦戦の理由や将来戦略は自動推測せず、39番をChatGPTへ貼り付けて公式資料から調べます。')
    if notes: st.warning('財務取得注意：'+' / '.join(notes))
    lesson=research_text(ticker,name,market,kind,stamp,price_date,version,profile,hist,ratios,q,notes)
    consultation(st,'39 企業研究・相談用コピー',lesson,'ChatGPTへ貼り付け、会社の歴史・事業・財務・割安性・将来性を初心者向けに相談')
    st.download_button('40 企業研究相談文TXT保存',lesson,f'company_{ticker}.txt','text/plain',key='lh107_company_txt')
    return lesson
