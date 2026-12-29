import unittest
import numpy as np
import pandas as pd
from long_core import *
from market_detail import basic_weekly_regime

class TestLong(unittest.TestCase):
    def setUp(self):
        self.sessions=pd.bdate_range('2020-01-01','2026-01-30'); idx=self.sessions[self.sessions<='2025-12-17']; p=np.arange(len(idx))+100.
        self.d=pd.DataFrame({'Open':p,'High':p+1,'Low':p-1,'Close':p,'Volume':1000},index=idx)
        self.today=pd.Timestamp('2025-03-01')
        cols=pd.to_datetime(['2021-03-31','2022-03-31','2023-03-31','2024-03-31'])
        inc=pd.DataFrame([[100,110,120,140],[10,12,14,20],[1,1.2,1.4,2]],index=['Total Revenue','Net Income','Diluted EPS'],columns=cols)
        bal=pd.DataFrame([[50,55,60,70],[20,22,24,26]],index=['Stockholders Equity','Total Debt'],columns=cols)
        cf=pd.DataFrame([[20,21,22,24],[-5,-5,-5,-5]],index=['Operating Cash Flow','Capital Expenditure'],columns=cols)
        self.f=annual_table(inc,bal,cf,self.today)
    def test_stage_same(self):
        a,w,m=technical(self.d,self.d,self.sessions); self.assertEqual(a['基本ステージ'],S2); self.assertEqual(a['基本ステージ'],basic_weekly_regime(self.d,self.sessions).iloc[-1].Stage)
    def test_incomplete_month(self):
        a,w,m=technical(self.d,self.d,self.sessions); self.assertEqual(a['月足日'],'2025-11-28')
    def test_missing_month(self):
        d=self.d.drop(pd.Timestamp('2025-11-12')); a,w,m=technical(d,d,self.sessions); self.assertEqual(a['月足日'],'2025-10-31'); self.assertIn('不足',a['独自価格補助'])
    def test_rs(self):
        self.assertEqual(relative(self.d,self.d,self.sessions,252),0); self.assertIsNone(relative(self.d.drop(self.d.index[-2]),self.d,self.sessions,252))
    def test_financial_missing(self):
        f=annual_table(None,None,None,self.today); q=fundamentals(f,{},'一般事業会社',self.today); self.assertIn('保留',q['財務確認']); self.assertIsNone(q['実績PER（配信元）'])
    def test_financial(self):
        q=fundamentals(self.f,{'trailingPE':20},'一般事業会社',self.today); self.assertEqual(q['簡易FCF'],19); self.assertGreater(q['EPS3年CAGR%'],25); self.assertIs(q['直近3期FCFプラス'],True); self.assertIn('利益とFCFが正',q['財務確認'])
    def test_financial_special(self):
        for kind in ['金融・REIT等（専用確認）','ETF・投資信託']:
            self.assertIn('対象外',fundamentals(self.f,{},kind,self.today)['財務確認'])
    def test_negative(self):
        self.f.iloc[-1,self.f.columns.get_loc('純利益')]=-10; self.assertIn('再確認',fundamentals(self.f,{},'一般事業会社',self.today)['財務確認'])
    def test_stale(self):
        self.assertIn('保留',fundamentals(self.f,{},'一般事業会社','2026-12-29')['財務確認'])
    def test_growth_missing(self):
        self.assertIsNone(cagr3(self.f.drop(self.f.index[1]),'希薄化EPS'))
if __name__=='__main__': unittest.main()
