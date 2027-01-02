import unittest
import numpy as np
import pandas as pd
from capital_value import add_capital, value_history, value_summary, official_input, FIELDS
from company_study import company_data, research_text
from long_core import annual_table

class TestCapitalValue(unittest.TestCase):
    def setUp(self):
        self.dates=pd.to_datetime(['2022-12-31','2023-12-31','2024-12-31','2025-12-31'])
        self.inc=pd.DataFrame([[100,120,150,160],[20,24,30,32],[12,14,18,20],[20,25,30,32],[5,5,6,8],[1.2,1.4,1.8,2]],index=['Total Revenue','Operating Income','Net Income Common Stockholders','Pretax Income','Tax Provision','Diluted EPS'],columns=self.dates)
        self.bal=pd.DataFrame([[60,70,75,80],[10,10,10,10],[5,5,5,5],[10,10,10,10]],index=['Common Stock Equity','Total Debt','Cash And Cash Equivalents','Ordinary Shares Number'],columns=self.dates)
        self.asof=pd.Timestamp('2026-12-31'); self.sessions=pd.bdate_range('2015-01-01',self.asof)
        self.prices=pd.DataFrame({'Close':30.,'Dividends':0.,'Stock Splits':0.},index=self.sessions)
        self.prices.loc[self.sessions[-1],'Close']=40.
        self.info={'marketCap':400,'currency':'JPY','financialCurrency':'JPY'}
    def hist(self,kind='一般事業会社'):
        return company_data(annual_table(self.inc,self.bal,None,self.asof),self.info,self.inc,self.bal,kind)[1]
    def values(self,kind='一般事業会社',pc='JPY',fc='JPY',official=None):
        return value_history(self.prices,self.sessions,self.asof,self.hist(kind),kind,pc,fc,official)
    def test_roic(self):
        h=self.hist(); self.assertTrue(pd.isna(h['ROIC参考%'].iloc[0])); self.assertAlmostEqual(h['ROIC参考%'].iloc[-1],100*24/82.5); self.assertAlmostEqual(h['BPS参考'].iloc[-1],8)
    def test_missing_tax(self):
        self.inc.loc['Tax Provision',self.dates[-1]]=np.nan; self.assertTrue(pd.isna(self.hist()['ROIC参考%'].iloc[-1]))
    def test_invalid_tax(self):
        self.inc.loc['Tax Provision',self.dates[-1]]=100; self.assertTrue(pd.isna(self.hist()['ROIC参考%'].iloc[-1]))
    def test_no_pre_lag(self):
        v=self.values(); first=v[v['PER参考'].notna()].iloc[0]; self.assertGreaterEqual((first['株価基準日']-self.dates[0]).days,180); self.assertEqual(v.iloc[-1]['PER参考'],20); self.assertEqual(v.iloc[-1]['PBR参考'],5)
    def test_split(self):
        self.prices.loc['2026-08-03','Stock Splits']=2.; self.assertTrue(self.values()['PER参考'].isna().all())
    def test_missing_split(self):
        del self.prices['Stock Splits']; self.assertTrue(self.values()['PBR参考'].isna().all())
    def test_wrong_currency_and_kind(self):
        self.assertTrue(self.values(pc='USD')['PER参考'].isna().all()); self.assertTrue(self.values(kind='金融・REIT等（専用確認）')['PBR参考'].isna().all()); self.assertTrue(self.hist('金融・REIT等（専用確認）')['ROIC参考%'].isna().all())
    def test_summary(self):
        v=self.values(); s=value_summary(v,self.asof); row=s[(s['指標']=='PER参考')&(s['期間']=='10年')].iloc[0]; self.assertIn('期間不足',row['状態']); self.assertIn('仮計算',row['状態']); self.assertGreater(row['有効月数'],12); self.assertAlmostEqual(row['中央値PERによる参考株価'],row['中央値']*2)
    def test_official(self):
        a=official_input(pd.DataFrame([['2025-12-31','2026-04-30',2,8,'JPY','https://example.com/ir']],columns=FIELDS),'JPY',self.asof); v=self.values(official=a); self.assertTrue(v.loc[v['株価基準日']<=pd.Timestamp('2026-04-30'),'PER参考'].isna().all()); self.assertEqual(v.iloc[-1]['PER参考'],20); self.assertIn('公式資料入力',v.iloc[-1]['根拠'])
    def test_invalid_official(self):
        with self.assertRaises(ValueError): official_input(pd.DataFrame([['2025-12-31','2025-01-01',2,8,'JPY','https://example.com/ir']],columns=FIELDS),'JPY',self.asof)
    def test_dividends(self):
        self.prices.loc['2026-06-01','Dividends']=2.; v=self.values(); self.assertAlmostEqual(v.iloc[-1]['配当利回り%'],5); self.prices.loc['2026-06-02','Dividends']=np.nan; self.assertTrue(pd.isna(self.values().iloc[-1]['配当利回り%']))
    def test_copy(self):
        p,h,r=company_data(annual_table(self.inc,self.bal,None,self.asof),self.info,self.inc,self.bal,'一般事業会社'); v=self.values(); text=research_text('TEST','Example','日本株','一般事業会社','stamp','2026-12-31','1.0.8',p,h,r,{},[],v,value_summary(v,self.asof));
        for term in ('ROIC','WACC','180日','公表日','中央値PER','有効月数','5年・10年','20点採点'): self.assertIn(term,text)
