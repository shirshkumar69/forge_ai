import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from forge.discovery import index, rule_proposals, screen, select, discover, model_proposals

class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.repo=self.root/'repo'; src=self.repo/'src/click'; src.mkdir(parents=True)
        (src/'__init__.py').write_text('')
        (src/'types.py').write_text('class Choice:\n    def convert(self, value):\n        return value\nclass DateTime:\n    def convert(self, value):\n        return value\n')
        (self.repo/'docs').mkdir(); (self.repo/'tests').mkdir()
        self.symbols=index(self.repo); self.proposals=list(rule_proposals(self.symbols))
    def test_grounded_rules(self):
        self.assertEqual(len(self.proposals),2)
        self.assertEqual(len(self.symbols),2)
        self.assertEqual(self.symbols[self.proposals[0]['anchor']]['line'],2)
    def test_existing_identifier_rejected(self):
        (self.repo/'docs/guide.md').write_text('aliases are documented')
        accepted,rejected=screen(self.repo,self.symbols,self.proposals)
        self.assertEqual(len(accepted),1); self.assertEqual(len(rejected),1)
        self.assertEqual(rejected[0]['hits'][0]['path'],'docs/guide.md')
    def test_invalid_and_duplicate(self):
        a,r=screen(self.repo,self.symbols,[None,{},dict(self.proposals[0],anchor='absent'),self.proposals[0],self.proposals[0]])
        self.assertEqual(len(a),1); self.assertEqual(len(r),4)
    def test_deterministic_rank(self):
        a,_=screen(self.repo,self.symbols,self.proposals)
        self.assertEqual(select(a,2),select(list(reversed(a)),2))
    def test_diversity_penalty(self):
        a,_=screen(self.repo,self.symbols,self.proposals)
        a[0]['score']=100; a[1]['score']=90
        dup=dict(a[0],id='different',score=99)
        self.assertEqual(len({c['family'] for c in select(a+[dup],2)}),2)
    def test_draft_gate_and_evidence(self):
        out=self.root/'out'
        report=discover(self.repo,out,None,count=5)
        self.assertFalse(report['generation_ready']); self.assertFalse(report['baseline_gate_passed'])
        self.assertTrue(report['source_and_tests_unchanged']); self.assertEqual(report['selected_count'],2)
        self.assertEqual(len(json.loads((out/'selected.json').read_text())),2)
    def test_refuse_nonempty_output(self):
        out=self.root/'out'; out.mkdir(); (out/'existing').touch()
        with self.assertRaises(ValueError): discover(self.repo,out,None)
    def test_refuse_source_output(self):
        with self.assertRaises(ValueError): discover(self.repo,self.repo/'out',None)
    def test_model_missing_credentials(self):
        with patch.dict('os.environ',{},clear=True):
            with self.assertRaises(ValueError): model_proposals(self.symbols)
    def test_model_response_mock(self):
        from unittest.mock import MagicMock
        response=MagicMock(); response.__enter__.return_value.read.return_value=json.dumps({'choices':[{'message':{'content':json.dumps({'candidates':[self.proposals[0]]})}}]}).encode()
        with patch.dict('os.environ',{'FORGE_MODEL':'mock-model','FORGE_API_KEY':'not-real'},clear=True),patch('urllib.request.urlopen',return_value=response) as call:
            proposals,meta=model_proposals(self.symbols)
        self.assertEqual(len(proposals),1); self.assertEqual(meta['model'],'mock-model'); self.assertTrue(call.called)

if __name__=='__main__': unittest.main()
