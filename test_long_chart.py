import unittest
import numpy as np
import pandas as pd
from long_core import technical, relative
from long_chart import *
from mobile_chart218 import chart_html

class TestChart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sessions=pd.bdate_range('2012-01-01','2025-01-31')
        dates=cls.sessions[cls.sessions<='2024-12-20']; i=np.arange(len(dates)); p=100+i*.03+5*np.sin(i/8)
        cls.d=pd.DataFrame({'Open':p+.15,'High':p+1,'Low':p-1,'Close':p,'Volume':1000+i},index=dates)
        cls.ref=cls.d.copy(); cls.ref.Close=100+i*.01
        cls.p,cls.w,cls.m=technical(cls.d,cls.ref,cls.sessions)
    def test_rs_matches_existing(self):
        rs=rs_history(self.d,self.ref,self.sessions)
        for n in [126,252]: self.assertAlmostEqual(rs[f'RS{n}'].iloc[-1],relative(self.d,self.ref,self.sessions,n))
    def test_rs_missing(self):
        ref=self.ref.drop(self.ref.index[-10]); rs=rs_history(self.d,ref,self.sessions)
        self.assertTrue(rs[['RS126','RS252']].iloc[-1].isna().all())
    def test_no_future_month(self):
        d=chart_frame(self.d,self.w,self.m,self.ref,self.sessions,'日足')
        m=self.m.iloc[-1]; self.assertAlmostEqual(d.MA12.iloc[-1],m.MA12)
        self.assertTrue(d.MA12.loc[:self.m.index[10]].isna().all())
    def test_chart_all_units(self):
        for unit in ['日足','週足','月足']:
            with self.subTest(unit=unit):
                frame=window(chart_frame(self.d,self.w,self.m,self.ref,self.sessions,unit),10,self.d.index[-1]); self.assertTrue(len(frame)>100)
                self.assertLessEqual(frame.index[-1],self.d.index[-1]); self.assertGreater(frame.index[0],self.d.index[-1]-pd.DateOffset(years=10))
                fig=price_figure(frame,'sample',unit,show_box=False)
                self.assertEqual(fig.data[0].type,'candlestick'); self.assertIn('RS (%)',fig.to_json())
                self.assertTrue(price_figure(frame,'sample',unit,show_box=False,show_vol=False,show_rs=False).data)
    def test_box_groups_and_chart(self):
        h,note=daily_boxes(self.d,self.sessions); self.assertFalse(note)
        self.assertGreater(len(box_groups(h)),0)
        for a,b,top,bottom in box_groups(h):
            self.assertEqual(a,h.loc[a,'darvas_confirmed']); self.assertGreaterEqual(b,a); self.assertGreater(top,bottom)
        frame=window(chart_frame(self.d,self.w,self.m,self.ref,self.sessions,'日足'),1,self.d.index[-1]); fig=price_figure(frame,'sample','日足',h)
        self.assertTrue(any(t.name=='BOX天井' for t in fig.data)); self.assertTrue(len(fig.layout.shapes)>1)
        html=chart_html(self.d.join(h),'JPY'); self.assertNotIn('__DATA__',html)
    def test_reference_box_chart_matches_original_input(self):
        end=self.d.index[-1]; start=end-pd.Timedelta(days=1050)
        scoped=self.d.loc[start:end]
        expected=scoped.join(checked_history(scoped,self.sessions,end,include_research=False),how='inner')
        actual=reference_box_chart(self.d,self.sessions)
        pd.testing.assert_frame_equal(actual,expected)
        self.assertGreaterEqual(actual.index[0],start)
        self.assertEqual(chart_html(actual,'JPY'),chart_html(expected,'JPY'))
    def test_reference_box_missing(self):
        with self.assertRaises(ValueError): reference_box_chart(self.d.tail(100),self.sessions)
    def test_box_missing(self):
        h,note=daily_boxes(self.d.tail(100),self.sessions); self.assertTrue(note); self.assertFalse(len(box_groups(h)))
    def test_finance_missing(self):
        fig=finance_figure(pd.Series([1,np.nan,-2],index=pd.date_range('2020-01-01',periods=3,freq='YS')),'EPS','JPY'); self.assertTrue(pd.isna(fig.data[0].y[1]))
    def test_dividend(self):
        s=pd.Series([1,2,4,99],index=pd.to_datetime(['2020-01-01','2020-06-01','2022-02-01','2024-02-01']))
        r=dividend_years(s,2020,2023); self.assertEqual(r[2020],3); self.assertTrue(pd.isna(r[2021])); self.assertEqual(r[2022],4); self.assertNotIn(2024,r.index)
    def test_base_slice_unchanged(self):
        start=self.d.index[-1]-pd.Timedelta(days=365*6+60)
        d=self.d.loc[start:]; ref=self.ref.loc[start:]; ses=self.sessions[self.sessions>=start]
        p,w,m=technical(d,ref,ses)
        self.assertEqual(p,technical(self.d.loc[start:],self.ref.loc[start:],self.sessions[self.sessions>=start])[0])
if __name__=='__main__': unittest.main()
