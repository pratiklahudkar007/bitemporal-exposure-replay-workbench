import unittest,json
from pathlib import Path
from fastapi.testclient import TestClient
from replay import *
from app import app
def rev(id,e,k,seq,val,kind='EXPOSURE'):return Revision(id,'A',kind,e,k,seq,val,'DEMO')
class TestReplay(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.c=TestClient(app)
 def test_future_effective(self):
    c=connection([rev('a',0,0,1,1),rev('b',20,20,1,2)]);self.assertEqual(selected(c,10,25)[('A','EXPOSURE')]['id'],'a')
 def test_future_known(self):
    c=connection([rev('a',0,0,1,1),rev('b',0,20,2,2)]);self.assertEqual(selected(c,10,10)[('A','EXPOSURE')]['id'],'a')
 def test_restatement(self):
    c=connection([rev('a',0,0,1,1),rev('b',0,20,2,2)]);self.assertEqual(selected(c,10,25)[('A','EXPOSURE')]['id'],'b')
 def test_latest_effective_not_latest_recorded(self):
    c=connection([rev('a',0,30,2,1),rev('b',20,20,1,2)]);self.assertEqual(selected(c,20,30)[('A','EXPOSURE')]['id'],'b')
 def test_tie(self):
    c=connection([rev('a',0,0,1,1),rev('b',0,0,2,2)]);self.assertEqual(selected(c,0,0)[('A','EXPOSURE')]['id'],'b')
 def test_missing(self):self.assertEqual(decision(None,{'value':100}),'INCOMPLETE')
 def test_equal_valid(self):self.assertEqual(decision({'value':100},{'value':100}),'WITHIN_LIMIT')
 def test_breach(self):self.assertEqual(decision({'value':101},{'value':100}),'REVIEW_BREACH')
 def test_oracle(self):
    c=connection(REVISIONS)
    for e,k in [(0,0),(12,12),(40,45),(40,100),(85,85),(100,100)]:
     self.assertEqual(selected(c,e,k),python_oracle(REVISIONS,e,k))
 def test_future_invariant(self):
    for row in snapshot(45,45):
     for k in ('exposure','limit'):
      v=row['original'][k]
      if v:self.assertLessEqual(v['effective'],45);self.assertLessEqual(v['recorded'],45)
 def test_same_cutoff(self):
    r=snapshot(45,45,45);self.assertTrue(all(x['original']==x['restated_state'] for x in r))
 def test_early_incomplete(self):self.assertGreater(stats(snapshot(0,0))['as_known'].get('INCOMPLETE',0),0)
 def test_invalid(self):
    with self.assertRaises(ValueError):snapshot(60,45)
 def test_replay(self):self.assertEqual(json.loads(Path('benchmark_results.json').read_text()),benchmark())
 def test_transitions(self):
    s=stats(snapshot(45,45));self.assertEqual(sum(x['count'] for x in s['state_transitions']),180)
 def test_queue(self):
    r=self.c.get('/api/queue?filter=CHANGED&limit=5').json();self.assertEqual(len(r['rows']),5);self.assertTrue(all(x['state_changed'] for x in r['rows']))
 def test_detail_cutoff(self):
    r=self.c.get('/api/account/AC-001?day=20&known=25&restated=30').json();self.assertTrue(all(x['recorded']<=30 for x in r['history']));self.assertEqual(r['row']['id'],'AC-001')
 def test_bad_api(self):
    self.assertEqual(self.c.get('/api/summary?day=60&known=45').status_code,422);self.assertEqual(self.c.get('/api/account/none').status_code,404)
 def test_export(self):
    x=self.c.get('/api/export?filter=CHANGED');self.assertEqual(x.status_code,200);self.assertEqual(len(x.text.splitlines())-1,stats(snapshot(45,45))['restated_status_changes'])
 def test_assets(self):
    for p in ['/','/style.css','/ui.js','/api/benchmark']:self.assertEqual(self.c.get(p).status_code,200)
if __name__=='__main__':unittest.main()
