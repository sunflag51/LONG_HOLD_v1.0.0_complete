import unittest
import numpy as np
import pandas as pd
from return_study import study_returns, PRICE, INCOME, TOTAL, REINV

class TestReturns(unittest.TestCase):
    def setUp(self):
        self.today=pd.Timestamp('2026-06-15'); self.asof=self.today
        self.sessions=pd.bdate_range('2015-01-01','2026-12-31')
        idx=self.sessions[self.sessions<=self.asof]
        self.h=pd.DataFrame({'Close':100.,'Adj Close':100.,'Dividends':0.,'Stock Splits':0.},index=idx)
    def run_study(self): return study_returns(self.h,self.sessions,self.today,self.asof)
    def test_gain_and_dividend(self):
        self.h.loc['2025-01-01':,'Close']=110.; self.h.loc['2025-01-01':,'Adj Close']=112.; self.h.loc['2025-06-02','Dividends']=2.
        a,_=self.run_study(); r=a.loc['2025']; self.assertAlmostEqual(r[PRICE],10); self.assertAlmostEqual(r[INCOME],2); self.assertAlmostEqual(r[TOTAL],12); self.assertAlmostEqual(r[REINV],12)
    def test_loss_not_offset(self):
        self.h.loc['2025-01-01':,'Close']=90.; self.h.loc['2025-06-02','Dividends']=2.
        a,_=self.run_study(); self.assertAlmostEqual(a.loc['2025',TOTAL],-8)
    def test_ten_years_no_reinvestment(self):
        for y in range(2016,2026): self.h.loc[self.h.loc[str(y)].index[30],'Dividends']=2
        a,p=self.run_study(); self.assertEqual(len(a),11); self.assertAlmostEqual(p.loc['10年',TOTAL],20); self.assertAlmostEqual(p.loc['10年','年平均収益率%（再投資なし）'],100*(1.2**.1-1))
    def test_prior_year_end_required(self):
        self.h=self.h.loc['2016-01-01':]; a,p=self.run_study(); self.assertTrue(pd.isna(a.loc['2016',PRICE])); self.assertTrue(pd.isna(p.loc['10年',TOTAL])); self.assertEqual(a.loc['2017',TOTAL],0)
    def test_gap(self):
        self.h=self.h.drop(pd.Timestamp('2025-06-02')); a,p=self.run_study(); self.assertTrue(pd.isna(a.loc['2025',TOTAL])); self.assertTrue(pd.isna(p.loc['3年',TOTAL]))
    def test_no_dividend_record(self):
        self.h.loc['2025-01-01':,'Adj Close']=110.; a,_=self.run_study(); self.assertTrue(pd.isna(a.loc['2025',TOTAL])); self.assertAlmostEqual(a.loc['2025',REINV],10)
    def test_zero_consistent(self):
        a,_=self.run_study(); self.assertEqual(a.loc['2025',TOTAL],0); self.assertIn('無配未確定',a.loc['2025','取得状況'])
    def test_missing_dividend_column(self):
        self.h=self.h.drop(columns='Dividends'); a,_=self.run_study(); self.assertEqual(a.loc['2025',PRICE],0); self.assertTrue(pd.isna(a.loc['2025',TOTAL]))
    def test_split_no_double_adjust(self):
        self.h.loc['2023-06-01','Stock Splits']=3.; self.h.loc['2023-06-01','Dividends']=5.; a,_=self.run_study(); self.assertEqual(a.loc['2023',TOTAL],5)
    def test_current_year_no_future(self):
        self.h.loc[pd.Timestamp('2026-06-16')]=[120.,120.,100.,0.]; self.h.loc['2026-06-15','Dividends']=2.; a,p=self.run_study(); self.assertEqual(a.loc['2026年途中',TOTAL],2); self.assertEqual(p.loc['1年',TOTAL],0)
    def test_new_year_before_first_session(self):
        self.today=pd.Timestamp('2026-01-01'); self.asof=pd.Timestamp('2025-12-31'); a,p=self.run_study(); self.assertEqual(a.loc['2025',TOTAL],0); self.assertTrue(pd.isna(a.loc['2026年途中',TOTAL]))
    def test_capital_gains(self):
        self.h['Capital Gains']=0.; self.h.loc['2025-05-01','Capital Gains']=4.; a,_=self.run_study(); self.assertEqual(a.loc['2025',TOTAL],4)
    def test_large_price_jump(self):
        self.h.loc['2025-01-01':,'Close']=50.; a,_=self.run_study(); self.assertTrue(pd.isna(a.loc['2025',PRICE])); self.assertIn('40%',a.loc['2025','取得状況'])
    def test_no_adjusted(self):
        self.h=self.h.drop(columns='Adj Close'); self.h.loc['2025-06-02','Dividends']=3.; a,_=self.run_study(); self.assertEqual(a.loc['2025',TOTAL],3); self.assertTrue(pd.isna(a.loc['2025',REINV]))
    def test_empty(self):
        self.h=None; a,p=self.run_study(); self.assertTrue(a[TOTAL].isna().all()); self.assertTrue(p[TOTAL].isna().all())
if __name__=='__main__': unittest.main()
