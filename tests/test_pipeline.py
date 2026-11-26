import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from forge import pipeline as p

class PipelineTests(unittest.TestCase):
    def test_strict_intake_blocks(self):
        r={'gate':'BLOCKED','source_and_tests_unchanged':True,'results':{'passed':10,'errors':0},'exit_code':1}
        self.assertEqual(p.gate('intake',r,2,False),'BLOCKED')
        self.assertEqual(p.gate('intake',r,2,True),'DIAGNOSTIC')
        r['source_and_tests_unchanged']=False
        self.assertEqual(p.gate('intake',r,2,True),'BLOCKED')
    def test_validation_not_pass(self):
        r={'status':'BLOCKED_PREFLIGHT'}
        self.assertEqual(p.gate('validation',r,2,True),'DIAGNOSTIC')
        self.assertEqual(p.gate('validation',r,2,False),'BLOCKED')
    def test_incomplete_generation(self):
        self.assertEqual(p.gate('generation',{'generated':5,'local_feature_gates_passed':4},0,True),'FAILED')
    def test_repair_regression(self):
        self.assertEqual(p.gate('repair',{'status':'LOCAL_REPAIR_EVIDENCE_ONLY','same_mutant_set':True,'no_previous_kills_lost':False},0,True),'FAILED')
    def test_atomic_state(self):
        with tempfile.TemporaryDirectory() as t:
            f=Path(t)/'state.json'; p.save(f,{'n':1}); p.save(f,{'n':2}); self.assertEqual(p.load(f),{'n':2}); self.assertFalse(f.with_suffix('.tmp').exists())
    def test_strict_export(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t); q=d/'quality'; q.mkdir(); p.save(q/'quality_report.json',{'tasks':[],'local_shortlist':[],'submission_ready':True}); r=p.export(d/'output',{'quality':q},False); self.assertEqual(r['submission_count'],0); self.assertFalse(r['submission_ready'])
    def test_retry_resume_tamper(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t); source=d/'source.zip'; source.write_bytes(b'fixture'); root=d/'run'; count=0
            def fake(cmd,**kwargs):
                nonlocal count
                count+=1; out=Path(cmd[cmd.index('--out')+1]); out.mkdir(); p.save(out/'baseline_report.json',{'gate':'PASS_LOCAL_BASELINE'}); return type('Result',(),{'returncode':1 if count==1 else 0})()
            with patch.object(p,'STAGES',['intake']),patch.object(p.subprocess,'run',side_effect=fake),patch.object(p,'load',wraps=p.load) as loader:
                # A single-stage fixture intentionally cannot reach real export.
                with self.assertRaises(KeyError): p.run('archive',source,root,retries=1)
                self.assertEqual(count,2)
                self.assertEqual(p.load(root/'pipeline_state.json')['stages']['intake']['status'],'PASS')
                with self.assertRaises(KeyError): p.run('archive',source,root,resume=True)
                self.assertEqual(count,2)
                out=root/p.load(root/'pipeline_state.json')['stages']['intake']['path']; (out/'baseline_report.json').write_text('{}')
                with self.assertRaisesRegex(ValueError,'Checkpoint changed'): p.run('archive',source,root,resume=True)
    def test_source_change(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t); s=d/'a.zip'; s.write_bytes(b'a'); a=p.identity('archive',s); s.write_bytes(b'b'); self.assertNotEqual(a,p.identity('archive',s))
