import unittest,json,tempfile
from pathlib import Path
import pandas as pd
from pipeline import demo,run,inference
from streamlit.testing.v1 import AppTest
class Tests(unittest.TestCase):
 def test_ordered_funnel(self):
  cols=['user_id','ts','event','device','source','session_id']
  base=pd.Timestamp('2024-01-01',tz='UTC')
  rows=[('u',base+pd.Timedelta(minutes=i),e,'mobile','direct','1') for i,e in enumerate(['purchase','view','cart','checkout'])]
  d=pd.DataFrame(rows,columns=cols);r=run(d,'ga4','test');self.assertEqual(r['funnel']['purchase'],0);self.assertEqual(r['funnel']['checkout'],1)
 def test_session_reset(self):
  d=demo().iloc[:1].copy();d['session_id']='';later=d.copy();later['ts']+=pd.Timedelta(hours=1);later['event']='cart'
  self.assertEqual(run(pd.concat([d,later]),'retailrocket','test')['funnel']['cart'],0)
 def test_cohort_reconciliation(self):
  r=run(demo(),'ga4','test');self.assertTrue(r['cohorts']);self.assertTrue(all(0<=x['retention']<=1 for x in r['cohorts']));self.assertTrue(all(x['retention']==1 for x in r['cohorts'] if x['age']==0))
  self.assertEqual(sum(x['sessions'] for x in r['device']),r['funnel']['sessions'])
 def test_inference(self):
  r=inference((25,100),(15,100));self.assertAlmostEqual(r['difference'],.1);self.assertTrue(r['ci_low']<.1<r['ci_high']);self.assertEqual(inference((0,10),(0,10))['p_value'],1)
 def test_ui(self):
  a=AppTest.from_file('app.py',default_timeout=30).run();self.assertFalse(a.exception,a.exception);self.assertGreaterEqual(len(a.metric),4);a.selectbox[0].select('Device').run();self.assertFalse(a.exception,a.exception)
