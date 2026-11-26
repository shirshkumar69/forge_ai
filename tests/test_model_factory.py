import json
import tempfile
import unittest
from pathlib import Path
from forge.model_factory import Budget,catalog,static_check,gate,run,docker_command
from forge.discovery import index

class ModelFactoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.root=Path(self.tmp.name)
        self.repo=self.root/'repo'; src=self.repo/'src/click'; src.mkdir(parents=True); (self.repo/'tests').mkdir(); (self.repo/'docs').mkdir()
        (src/'__init__.py').write_text(''); (src/'other.py').write_text('def greet(name):\n    return name\n')
        self.c={'anchor':'src/click/other.py:greet','family':'metadata','identifier':'new_label','title':'New label','behavior':'Opt-in label; reject invalid labels and preserve default behavior.'}
        self.diff='diff --git a/src/click/other.py b/src/click/other.py\n--- a/src/click/other.py\n+++ b/src/click/other.py\n@@ -1,2 +1,2 @@\n-def greet(name):\n+def greet(name, new_label=None):\n     return name\n'
        self.responses={'feature_discovery':{'candidates':[self.c]},'architect':{'instruction':'Add optional label.'},'test_engineer':{'tests':'def test_label():\n    assert True\n'},'developer':{'patch':self.diff},'reviewer':{'findings':['Check behavior']},'independent_acceptance_review':{'accept':True,'reason':'Mock review only'}}
    def mock(self,role,directive,data): return self.responses[role],{'role':role,'model':'TEST_DOUBLE'}
    def records(self):
        def rec(names,states,code): return {'nodes':names,'outcomes':dict(zip(names,states)),'exit_code':code,'collection_errors':[]}
        r=rec(['r'],['passed'],0); f=['a','b','c']; return {'regression':r,'feature':rec(f,['failed']*3,1),'integrity':True},{'regression':r,'feature':rec(f,['passed']*3,0),'integrity':True}
    def test_catalog_non_template(self): self.assertIn(self.c['anchor'],[r['anchor'] for rows in catalog(index(self.repo)).values() for r in rows])
    def test_budget(self):
        b=Budget(self.mock,1); b('architect','',{}); self.assertRaises(ValueError,b,'architect','',{}); self.assertEqual(b.used,1)
    def test_static_valid(self): self.assertEqual(static_check(self.repo,{'tests':self.responses['test_engineer']['tests'],'patch':self.diff}),['src/click/other.py'])
    def test_static_forbidden_path(self):
        with self.assertRaises(ValueError): static_check(self.repo,{'tests':self.responses['test_engineer']['tests'],'patch':self.diff.replace('src/click/other.py','tests/test_bad.py')})
    def test_static_skip(self):
        with self.assertRaises(ValueError): static_check(self.repo,{'tests':'@pytest.mark.skip\ndef test_x():\n    assert True','patch':self.diff})
    def test_static_no_assert(self):
        with self.assertRaises(ValueError): static_check(self.repo,{'tests':'def test_x(): pass','patch':self.diff})
    def test_gate_good(self): self.assertTrue(gate(*self.records()))
    def test_gate_missing_test(self):
        n,o=self.records(); o['feature']['nodes'].pop(); self.assertFalse(gate(n,o))
    def test_gate_regression_failure(self):
        n,o=self.records(); o['regression']={'nodes':['r'],'outcomes':{'r':'failed'},'exit_code':1,'collection_errors':[]}; self.assertFalse(gate(n,o))
    def test_gate_nop_passing(self):
        n,o=self.records(); n['feature']['outcomes']['a']='passed'; self.assertFalse(gate(n,o))
    def test_mock_quarantine(self):
        out=self.root/'out'; r=run(self.repo,out,None,self.mock,target=1,mode='mock_test')
        self.assertEqual(r['selected_count'],1); self.assertEqual(r['model_calls'],6); self.assertTrue(r['source_unchanged']); self.assertEqual(r['tasks'][0]['status'],'REVIEWED_UNEXECUTED'); self.assertEqual(r['submission_count'],0)
        self.assertEqual(json.loads((out/'model_audit.json').read_text())[0]['role'],'feature_discovery')
    def test_mock_review_reject(self):
        self.responses['independent_acceptance_review']={'accept':False,'reason':'bad'}; r=run(self.repo,self.root/'out',None,self.mock,target=1,mode='mock_test'); self.assertFalse(r['target_met']); self.assertEqual(r['tasks'][0]['status'],'REJECTED')
    def test_mock_sandbox_gate(self):
        n,o=self.records(); r=run(self.repo,self.root/'out',None,self.mock,runner=lambda repo,folder,mode:n if mode=='nop' else o,target=1,mode='mock_test'); self.assertEqual(r['tasks'][0]['status'],'SANDBOX_GATE_PASSED_NOT_HARBOR'); self.assertFalse(r['harbor_validated'])
    def test_mock_package_assembly(self):
        (self.repo/'pyproject.toml').write_text('[project]\nname="click"\n')
        n,o=self.records()
        for record in (n,o):
            for key in ('regression','feature'):
                r=record[key]; r['nodes']=['test_sample.py::'+x for x in r['nodes']]; r['outcomes']={'test_sample.py::'+k:v for k,v in r['outcomes'].items()}
        r=run(self.repo,self.root/'out','a'*40,self.mock,runner=lambda repo,folder,mode:n if mode=='nop' else o,target=1,mode='mock_test')
        self.assertEqual(r['selected_count'],1); self.assertEqual(len(r['tasks'][0]['package_sha256']),12); self.assertEqual(r['submission_count'],0)
    def test_snapshot_reject(self):
        up=self.root/'up'; (up/'src/click').mkdir(parents=True); (up/'src/click/x.py').write_text('new_label = 1'); r=run(self.repo,self.root/'out',None,self.mock,target=1,upstream=up,mode='mock_test'); self.assertEqual(r['selected_count'],0); self.assertFalse(r['upstream_novelty_verified'])
    def test_docker_command_security(self):
        c=docker_command('image','/safe/src','/safe/draft','nop','name'); self.assertIn('--read-only',c); self.assertIn('none',c); self.assertIn('ALL',c); self.assertNotIn('--privileged',c); self.assertNotIn('-e',c); self.assertIn('10001:10001',c)
