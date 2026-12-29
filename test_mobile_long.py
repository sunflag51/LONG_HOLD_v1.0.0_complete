import json,re,unittest
import numpy as np
import pandas as pd
from mobile_long import long_html

class TestMobileLong(unittest.TestCase):
    def setUp(self):
        self.d=pd.DataFrame({'Open':[100,101], 'High':[105,106], 'Low':[98,99], 'Close':[102,100], 'Volume':[500,600], 'MA30':[np.nan,99], 'RS126':[np.nan,4]},index=pd.date_range('2025-01-01',periods=2))
    def payload(self,html):
        return json.loads(re.search(r'const data=(.*?), bars=data.rows',html).group(1))
    def test_weekly(self):
        x=self.payload(long_html(self.d,'sample','週足','JPY',mas=['MA30']))
        self.assertEqual(x['mas'],['MA30']);self.assertIsNone(x['rows'][0]['MA30']);self.assertFalse(x['rs']);self.assertFalse(x['vol'])
    def test_monthly_no_box(self):
        x=self.payload(long_html(self.d,'sample','月足','JPY',self.d,show_box=True));self.assertFalse(x['box'])
    def test_daily_box(self):
        h=pd.DataFrame({'darvas_box_id':[np.nan,1],'darvas_top':[np.nan,106],'darvas_bottom':[np.nan,98]},index=self.d.index)
        x=self.payload(long_html(self.d,'sample','日足','JPY',h,show_box=True));self.assertTrue(x['box']);self.assertIsNone(x['rows'][0]['top']);self.assertEqual(x['rows'][1]['bottom'],98)
    def test_safe_title(self):
        html=long_html(self.d,'</script><script>','週足','JPY');self.assertNotIn('</script><script>',html);self.assertEqual(self.payload(html)['title'],'</script><script>')
    def test_empty(self):
        with self.assertRaises(ValueError):long_html(self.d.iloc[:0],'x','週足','JPY')
