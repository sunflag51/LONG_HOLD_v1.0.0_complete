import unittest
import numpy as np
import pandas as pd
from dividend_study import study, fiscal_dividends

class TestDividend(unittest.TestCase):
    def setUp(self):
        self.sessions=pd.bdate_range('2016-01-01','2026-12-29'); self.asof=self.sessions[-1]
        self.h=pd.DataFrame({'Close':100.,'Dividends':0.,'Stock Splits':0.},index=self.sessions)
        for y in range(2016,2027):
            self.h.loc[self.sessions[self.sessions.year==y][30],'Dividends']=y-2015.
    def run_study(self,h): return study(h,self.sessions,self.asof,self.asof)
    def test_ten_years(self):
        a,s=self.run_study(self.h); self.assertEqual(list(a.index),list(range(2016,2026))); self.assertEqual(s['増配回数'],9); self.assertEqual(s['減配回数'],0); self.assertEqual(s['直近連続増配回数（確認範囲）'],9); self.assertAlmostEqual(s['10年窓CAGR%（9年間隔）'],100*(10**(1/9)-1)); self.assertAlmostEqual(s['実績参考利回り%'],11)
    def test_gap(self):
        h=self.h.drop(self.sessions[self.sessions.year==2020][0]); a,s=self.run_study(h); self.assertTrue(pd.isna(a.loc[2020,'年間配当（1株）'])); self.assertEqual(a.loc[2021,'比較'],'不明'); self.assertEqual(s['比較可能回数'],7); self.assertIsNone(s['10年窓CAGR%（9年間隔）'])
    def test_cut_and_flat(self):
        h=self.h.copy(); h.loc[self.sessions[self.sessions.year==2025][30],'Dividends']=8; h.loc[self.sessions[self.sessions.year==2024][30],'Dividends']=8; a,s=self.run_study(h); self.assertEqual(s['据置回数'],2); self.assertEqual(s['直近連続増配回数（確認範囲）'],0)
        h.loc[self.sessions[self.sessions.year==2025][30],'Dividends']=6; a,s=self.run_study(h); self.assertEqual(s['減配回数'],1); self.assertEqual(s['直近年増減率%'],-25)
    def test_no_event(self):
        h=self.h.copy(); h.loc[h.index.year==2025,'Dividends']=0; a,s=self.run_study(h); self.assertTrue(pd.isna(a.loc[2025,'年間配当（1株）'])); self.assertIsNone(s['直近年増減率%']); self.assertEqual(s['減配回数'],0)
    def test_split_no_double_adjust(self):
        h=self.h.copy(); h.loc[self.sessions[self.sessions.year==2024][30],'Stock Splits']=3; a,s=self.run_study(h); self.assertEqual(a.loc[2024,'分割記録'],1); self.assertEqual(a.loc[2024,'年間配当（1株）'],9)
    def test_empty(self):
        a,s=self.run_study(None); self.assertEqual(s['有効年数'],0); self.assertIsNone(s['増配回数']); self.assertIsNone(s['実績参考利回り%'])
    def test_no_future_yield(self):
        h=self.h.copy(); h.loc[pd.Timestamp('2026-12-30')]=[1,1000,0]; a,s=self.run_study(h); self.assertAlmostEqual(s['実績参考利回り%'],11)
    def test_fiscal(self):
        i=pd.to_datetime(['2024-03-31','2025-03-31']); f=pd.DataFrame({'純利益':[100,-1],'簡易FCF':[50,0]},index=i); c=pd.DataFrame([[-30,-5],[-40,-7]],index=['Common Stock Dividend Paid','Cash Dividends Paid'],columns=i)
        x=fiscal_dividends(f,c,'一般事業会社'); self.assertEqual(x.iloc[0]['現金支払ベース配当性向%（参考）'],30); self.assertEqual(x.iloc[0]['簡易FCF配当負担%'],80); self.assertTrue(pd.isna(x.iloc[1]['簡易FCF配当負担%'])); self.assertTrue(pd.isna(x.iloc[1]['現金支払ベース配当性向%（参考）'])); self.assertTrue(fiscal_dividends(f,c,'ETF・投資信託').isna().all().all())
    def test_fiscal_no_common(self):
        i=pd.to_datetime(['2024-03-31']); f=pd.DataFrame({'純利益':[100],'簡易FCF':[50]},index=i); c=pd.DataFrame([[-40]],index=['Cash Dividends Paid'],columns=i); x=fiscal_dividends(f,c,'一般事業会社'); self.assertTrue(pd.isna(x.iloc[0]['現金支払ベース配当性向%（参考）'])); self.assertEqual(x.iloc[0]['簡易FCF配当負担%'],80)
if __name__=='__main__': unittest.main()
