import unittest, json, re
import numpy as np
import pandas as pd
from long_chart import rs_history
from mobile_long import long_html
class TestRS104(unittest.TestCase):
    def setUp(self):
        self.idx=pd.bdate_range('2025-01-01',periods=90)
        self.d=pd.DataFrame({'Close':np.arange(100.,190.),'Open':100,'High':200,'Low':90,'Volume':1000},index=self.idx)
        self.ref=pd.DataFrame({'Close':100.},index=self.idx)
    def payload(self,frame):
        return json.loads(re.search(r'const data=(.*?), bars=data.rows',long_html(frame,'テスト','日足','JPY')).group(1))
    def test_20_sessions(self):
        rs=rs_history(self.d,self.ref,self.idx)
        self.assertTrue(rs.RSMA20Ratio.iloc[:19].isna().all()); self.assertAlmostEqual(rs.RSMA20Ratio.iloc[19],1.095)
    def test_missing_no_fill(self):
        rs=rs_history(self.d,self.ref.drop(self.idx[40]),self.idx)
        self.assertTrue(pd.isna(rs.RSRatio.iloc[40])); self.assertTrue(rs.RSMA20Ratio.iloc[40:60].isna().all()); self.assertTrue(pd.notna(rs.RSMA20Ratio.iloc[60]))
    def test_base_and_warmup(self):
        f=self.d.join(rs_history(self.d,self.ref,self.idx)).iloc[30:]
        p=self.payload(f); self.assertEqual(p['rs_base'],str(self.idx[30].date())); self.assertAlmostEqual(p['rows'][0]['RSIndex'],100); self.assertAlmostEqual(p['rows'][0]['RSMA20'],120.5/130*100); self.assertAlmostEqual(p['rows'][-1]['RSIndex'],189/130*100)
    def test_missing_benchmark(self):
        p=self.payload(self.d.join(rs_history(self.d,None,self.idx))); self.assertIsNone(p['rs_base']); self.assertTrue(all(b['RSIndex'] is None for b in p['rows']))
    def test_sample_week_month(self):
        f=self.d.join(rs_history(self.d,self.ref,self.idx));
        for step in (5,20):
            p=self.payload(f.iloc[19::step]); self.assertAlmostEqual(p['rows'][0]['RSIndex'],100); self.assertAlmostEqual(p['rows'][0]['RSMA20'],109.5/119*100)
    def test_no_future(self):
        rs=rs_history(self.d,self.ref,self.idx); shorter=rs_history(self.d.iloc[:50],self.ref,self.idx); pd.testing.assert_frame_equal(rs.iloc[:50],shorter)
if __name__=='__main__': unittest.main()
