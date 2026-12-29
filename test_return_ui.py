import unittest
from unittest.mock import patch
import test_return_study as fixtures
from return_ui import show_returns

class FakeUI:
    def __init__(self,view): self.view=view; self.metrics=[]; self.figures=[]
    def __getattr__(self,name): return lambda *a,**k: None
    def selectbox(self,label,opts,index=0,**kwargs): return opts[index]
    def number_input(self,*args,**kwargs): return kwargs['value']
    def radio(self,*args,**kwargs): return self.view
    def metric(self,*args): self.metrics.append(args)
    def plotly_chart(self,fig,**kwargs): self.figures.append(fig)
    def expander(self,*args): return self
    def __enter__(self): return self
    def __exit__(self,*args): return False

class TestReturnUI(unittest.TestCase):
    def test_three_modes(self):
        f=fixtures.TestReturns(); f.setUp(); f.h.loc['2025-06-02','Dividends']=3.; a,p=f.run_study()
        with patch('return_ui.consultation') as copy:
            for view in ['合計','株価と配当の内訳','再投資参考']:
                st=FakeUI(view); lesson=show_returns(st,a,p,'8058.T','三菱商事','日本株','test','2026-06-15','JPY','1.0.6','')
                self.assertEqual(len(st.figures),1); self.assertEqual(len(st.figures[0].data),2 if view=='株価と配当の内訳' else 1)
                self.assertIn(('③ 合計の収益率','+3.00%'),st.metrics); self.assertIn('8058.T',lesson); self.assertIn('37 トータルリターン',copy.call_args.args[1])
    def test_empty_ui(self):
        f=fixtures.TestReturns(); f.setUp(); f.h=None; a,p=f.run_study()
        with patch('return_ui.consultation'):
            st=FakeUI('合計'); show_returns(st,a,p,'X','X','米国株','test','2026-06-15','USD','1.0.6','未取得'); self.assertFalse(st.figures); self.assertFalse(st.metrics)
