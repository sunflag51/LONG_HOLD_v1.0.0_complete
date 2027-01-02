import unittest
import pandas as pd
from long_core import annual_table
from company_study import company_data, research_text

class TestCompany(unittest.TestCase):
    def setUp(self):
        dates=pd.to_datetime(['2023-12-31','2024-12-31','2025-12-31'])
        self.inc=pd.DataFrame([[100,120,150],[20,24,30],[10,12,15]],index=['Total Revenue','Operating Income','Net Income Common Stockholders'],columns=dates)
        self.bal=pd.DataFrame([[60,70,75]],index=['Common Stock Equity'],columns=dates)
        self.f=annual_table(self.inc,self.bal,None,pd.Timestamp('2026-01-01'))
        self.info={'marketCap':300,'currency':'JPY','financialCurrency':'JPY','longName':'Example'}
    def get(self,kind='一般事業会社'):
        return company_data(self.f,self.info,self.inc,self.bal,kind)
    def test_calculations(self):
        p,h,r=self.get(); self.assertEqual(r['倍率'].tolist(),[20,4,2]); self.assertAlmostEqual(h['営業利益率%'].iloc[-1],20); self.assertAlmostEqual(h['売上高前年比%'].iloc[-1],25); self.assertEqual(p['正式名称'],'Example')
    def test_currency(self):
        self.info['financialCurrency']='USD'; self.assertTrue(self.get()[2]['倍率'].isna().all())
    def test_missing_currency(self):
        del self.info['currency']; self.assertTrue(self.get()[2]['倍率'].isna().all())
    def test_loss(self):
        self.inc.iloc[2,-1]=-10; self.assertTrue(pd.isna(self.get()[2]['倍率'].iloc[0]))
    def test_missing_common(self):
        self.bal.index=['Stockholders Equity']; self.assertTrue(pd.isna(self.get()[2]['倍率'].iloc[1]))
    def test_special_kind(self):
        for kind in ('金融・REIT等（専用確認）','ETF・投資信託','分類未確認（専用確認）'):
            self.assertTrue(self.get(kind)[2]['倍率'].isna().all())
        self.assertTrue(self.get('ETF・投資信託')[1].empty)
    def test_missing(self):
        p,h,r=company_data(annual_table(None,None,None,pd.Timestamp('2026-01-01')),{},None,None,'一般事業会社'); self.assertTrue(h.empty); self.assertTrue(r['倍率'].isna().all())
    def test_no_change_and_prompt(self):
        old=self.f.copy(deep=True); p,h,r=self.get(); pd.testing.assert_frame_equal(old,self.f)
        t=research_text('TEST','Example','日本株','一般事業会社','stamp','date','1.0.7',p,h,r,{},[])
        for term in ('地域別','成長の歴史','苦戦','20点採点','公式未照合','普通株主帰属利益','URL'):
            self.assertIn(term,t)
