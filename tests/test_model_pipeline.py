import difflib, json, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from forge.model_pipeline import run, append_only, mutant_patches, finalize
from forge.dashboard import Controller

class ProductionTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory(); self.addCleanup(self.t.cleanup); self.root=Path(self.t.name); self.repo=self.root/'repo'; s=self.repo/'src/click'; s.mkdir(parents=True); (self.repo/'tests').mkdir(); (self.repo/'docs').mkdir(); (s/'__init__.py').touch(); (self.repo/'pyproject.toml').write_text('[project]\nname="click"\n'); self.path='src/click/other.py'; old='def greet(name):\n    return name\n'; new='def greet(name, new_label=False):\n    return "label" if new_label else name\n'; (self.repo/self.path).write_text(old)
        self.diff=f'diff --git a/{self.path} b/{self.path}\n'+''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='a/'+self.path,tofile='b/'+self.path)); self.tests='def test_one():\n    assert True\n\ndef test_two():\n    assert True\n\ndef test_three():\n    assert True\n'; self.responses={'feature_discovery':{'candidates':[{'anchor':self.path+':greet','family':'metadata','identifier':'new_label','title':'New label','behavior':'Opt-in label with backward-compatible default and explicit false.'}]},'architect':{'instruction':'Add optional label with explicit false behavior.'},'test_engineer':{'tests':self.tests},'developer':{'patch':self.diff},'reviewer':{'findings':['Mock only']},'independent_acceptance_review':{'accept':True,'reason':'Mock only'},'test_repair':{'extra_tests':'def test_extra():\n    assert True\n'}}
        self.calls=[]
    def provider(self,role,directive,data): self.calls.append(role); return self.responses[role],{'model':'TEST_DOUBLE','role':role}
    def record(self,names,fail):
        outcomes={n:'failed' if fail else 'passed' for n in names}; return {'nodes':names,'outcomes':outcomes,'exit_code':int(fail),'collection_errors':[],'phases':{n:{'setup':'passed','call':v,'teardown':'passed'} for n,v in outcomes.items()}}
    def runner(self,repo,folder,mode):
        # Deliberately synthetic runner. Never executes generated Python.
        extra='test_extra' in (folder/'test_feature.py').read_text(); names=['test_feature.py::test_'+n for n in ['one','two','three']+(['extra'] if extra else [])]; f=self.record(names,mode=='nop' or (mode=='mutant' and (extra or folder.name=='m001')))
        return {'regression':self.record(['test_base.py::test_r'],False),'feature':f,'integrity':True}
    def test_quarantine(self):
        r=run(self.repo,self.root/'out','a'*40,call=self.provider,target=1,mode='MOCK'); self.assertEqual(r['reviewed_count'],1); self.assertEqual(r['draft_count'],0); self.assertIsNone(r['tasks'][0]['rank']); self.assertEqual(r['submission_count'],0)
    def test_full_mock_repair(self):
        r=run(self.repo,self.root/'out','a'*40,call=self.provider,runner=self.runner,target=1,mode='MOCK',mutations=6); self.assertEqual(r['draft_count'],1); x=r['tasks'][0]; self.assertTrue(x['repair_accepted']); self.assertEqual(x['feature_tests'],4); self.assertEqual(x['mutation_score'],1); self.assertEqual(r['model_calls'],7); self.assertFalse(r['submission_ready']); self.assertEqual(r['official_harbor'],'NOT_RUN'); self.assertIn('test_extra',(self.root/'out/packages/tasks'/x['id']/'tests/test_feature.py').read_text()); self.assertEqual((self.repo/self.path).read_text(),'def greet(name):\n    return name\n')
    def test_budget_no_repair(self):
        r=run(self.repo,self.root/'out','a'*40,call=self.provider,runner=self.runner,target=1,mode='MOCK',limit=6); self.assertFalse(r['tasks'][0]['repair_accepted']); self.assertEqual(r['model_calls'],6)
    def test_rollback(self):
        self.responses['test_repair']={'extra_tests':'def test_one():\n    assert True'}; r=run(self.repo,self.root/'out','a'*40,call=self.provider,runner=self.runner,target=1,mode='MOCK'); self.assertFalse(r['tasks'][0]['repair_accepted']); self.assertEqual(r['tasks'][0]['feature_tests'],3)
    def test_append_only(self):
        for x in ('import os','def test_one(): pass','@foo\ndef test_new(): pass','x = 1'):
            with self.assertRaises(ValueError): append_only(self.tests,x)
    def test_mutants_are_data(self):
        f=self.root/'draft'; f.mkdir(); (f/'solution.patch').write_text(self.diff); (f/'test_feature.py').write_text(self.tests); m=list(mutant_patches(self.repo,f,6)); self.assertGreater(len(m),1); self.assertTrue(all(x['patch'].startswith('diff --git') for x in m)); self.assertEqual((self.repo/self.path).read_text(),'def greet(name):\n    return name\n')
    def test_model_launcher(self):
        archive=self.root/'a.zip'; archive.touch(); c=Controller(self.root/'runs',archive,'trusted:1.3');
        with patch.dict(os.environ,{'FORGE_API_KEY':'not-a-real-key','FORGE_MODEL':'test'}),patch('forge.dashboard.subprocess.Popen') as launch:
            ident=c.start_model(); argv=launch.call_args.args[0]; self.assertTrue(ident.startswith('model-')); self.assertIn('forge.model_pipeline',argv); self.assertIn('trusted:1.3',argv); self.assertNotIn('not-a-real-key',argv)
    def test_model_no_credentials(self):
        archive=self.root/'a.zip'; archive.touch(); c=Controller(self.root/'runs',archive)
        with patch.dict(os.environ,{},clear=True):
            with self.assertRaises(ValueError): c.start_model()
    def test_model_inspector(self):
        archive=self.root/'a.zip'; archive.touch(); c=Controller(self.root/'runs',archive); ident='model-123456abcdef'; path=c.root/ident; r=run(self.repo,path,'a'*40,call=self.provider,target=1,mode='MOCK'); task=r['tasks'][0]['id']; self.assertIn('optional label',c.detail(ident,task,'instruction')); self.assertIn(ident,[x['id'] for x in c.list_runs()]); self.assertRaises(ValueError,c.detail,ident,'a'*16,'instruction')
