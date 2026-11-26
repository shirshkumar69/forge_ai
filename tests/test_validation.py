import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from forge.validation import inspect_trial, run, finite_reward, preflight

SAMPLES=Path(__file__).resolve().parents[1]/'evidence/harbor_drafts/tasks'

class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.task=next(iter(sorted(SAMPLES.iterdir())))
    def write(self,p,data):
        p.parent.mkdir(parents=True,exist_ok=True); p.write_text(json.dumps(data))
    def fixture(self,agent='nop',bad_reg=False,reward=None,exception=None,missing=False):
        dest=self.root/'job'/'trial'; v=dest/'verifier'
        read=lambda n:json.loads((self.task/'tests'/n).read_text())
        reg=read('regression_nodes.json'); passing=set(read('pass_to_pass.json')); feat=read('fail_to_pass.json')
        r=0.0 if agent=='nop' else 1.0
        if reward is not None:r=reward
        self.write(dest/'result.json',{'trial_name':'synthetic','task_name':self.task.name,'agent_info':{'name':agent},'finished_at':'2026-01-01T00:00:00Z','exception_info':exception,'verifier_result':{'rewards':{'reward':r}}})
        outcomes={n:'passed' if n in passing else 'skipped' for n in reg}
        if bad_reg: outcomes[reg[0]]='failed'
        self.write(v/'regression.json',{'nodes':reg,'outcomes':outcomes,'exit_code':1 if bad_reg else 0,'collection_errors':[]})
        self.write(v/'feature.json',{'nodes':feat,'outcomes':{n:'failed' if agent=='nop' else 'passed' for n in feat},'exit_code':1 if agent=='nop' else 0,'collection_errors':[]})
        if not missing:self.write(v/'verdict.json',{'reward':r,'reason':'regression gate failed' if bad_reg else 'feature fraction'})
        return dest
    def test_valid_nop(self):
        self.fixture(); self.assertEqual(inspect_trial(self.root,self.task,'nop')['status'],'PASS')
    def test_valid_oracle(self):
        self.fixture('oracle'); self.assertEqual(inspect_trial(self.root,self.task,'oracle')['status'],'PASS')
    def test_false_zero(self):
        self.fixture(bad_reg=True); self.assertNotEqual(inspect_trial(self.root,self.task,'nop')['status'],'PASS')
    def test_missing_verdict(self):
        self.fixture(missing=True); self.assertEqual(inspect_trial(self.root,self.task,'nop')['status'],'UNVERIFIED')
    def test_exception(self):
        self.fixture(exception={'exception_type':'Timeout'}); self.assertEqual(inspect_trial(self.root,self.task,'nop')['status'],'UNVERIFIED')
    def test_wrong_reward(self):
        self.fixture('oracle',reward=.5); self.assertEqual(inspect_trial(self.root,self.task,'oracle')['status'],'REJECTED')
    def test_wrong_agent(self):
        self.fixture(); self.assertEqual(inspect_trial(self.root,self.task,'oracle')['status'],'UNVERIFIED')
    def test_job_average_not_trial(self):
        self.write(self.root/'result.json',{'mean':1.0}); self.assertEqual(inspect_trial(self.root,self.task,'oracle')['status'],'UNVERIFIED')
    def test_missing_feature(self):
        d=self.fixture(); p=d/'verifier/feature.json'; data=json.loads(p.read_text()); data['outcomes'].pop(data['nodes'][0]); self.write(p,data); self.assertEqual(inspect_trial(self.root,self.task,'nop')['status'],'REJECTED')
    def test_rewards(self):
        for val in (None,True,'0',float('nan'),float('inf'),-1,2): self.assertFalse(finite_reward(val))
    def test_blocked_preflight(self):
        with patch('forge.validation.preflight',return_value={'ready':False,'checks':[]}):
            r=run(SAMPLES,self.root/'out')
        self.assertEqual(r['official_runs'],0); self.assertEqual(len(r['tasks']),5); self.assertFalse(r['submission_ready'])
    def test_duplicate_trials(self):
        d=self.fixture(); self.write(self.root/'other/result.json',json.loads((d/'result.json').read_text())); self.assertEqual(inspect_trial(self.root,self.task,'nop')['status'],'UNVERIFIED')
    def test_preflight_missing(self):
        with patch('forge.validation.shutil.which',return_value=None):r=preflight(self.root/'preflight')
        self.assertFalse(r['ready']); self.assertEqual(len(r['checks']),4)
    def test_controller_sequence(self):
        with patch('forge.validation.preflight',return_value={'ready':True,'checks':[]}), patch('forge.validation.command',return_value={'exit_code':0,'error':None}), patch('forge.validation.inspect_trial',return_value={'status':'PASS','reward':0.0}):
            r=run(SAMPLES,self.root/'out')
        self.assertEqual(r['official_runs'],10); self.assertEqual(r['matrix_passed'],5); self.assertFalse(r['submission_ready'])
