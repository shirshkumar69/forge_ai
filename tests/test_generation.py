import unittest
from forge.specifications import architect, instruction, CONTRACTS
from forge.test_engineer import engineer
from forge.developer import Edits, patch
from forge.reviewer import review
from forge.model_agents import draft
import ast

class GenerationTests(unittest.TestCase):
    def spec(self,ident):
        symbol,path,_=CONTRACTS[ident]
        return architect({'id':'sample','title':'Example','identifier':ident,'family':'sample','anchor':path+':'+symbol,'evidence':{'path':path,'symbol':symbol}})
    def test_all_contracts_have_tests(self):
        for ident in CONTRACTS:
            spec=self.spec(ident); ast.parse(engineer(spec)); self.assertIn('Requirements',instruction(spec)); self.assertIn(ident,engineer(spec))
    def test_wrong_anchor(self):
        with self.assertRaises(ValueError): architect({'identifier':'completion_limit','evidence':{'path':'wrong','symbol':'ShellComplete'}})
    def test_edit_rejects_ambiguous(self):
        with self.assertRaises(ValueError): Edits('aa').replace('a','b')
    def test_edit_rejects_missing(self):
        with self.assertRaises(ValueError): Edits('a').replace('b','c')
    def test_method_scope(self):
        e=Edits('class A:\n    def f(self):\n        return 1\nclass B:\n    def f(self):\n        return 1\n'); e.method('A','f',[('return 1','return 2')]); self.assertEqual(e.text.count('return 1'),1)
    def test_reviewer_rejects_other_path(self):
        spec=self.spec('completion_limit'); old='x=1\n'; new='completion_limit=2\n'; self.assertFalse(review(spec,engineer(spec),old,new,patch('tests/foo.py',old,new))['structural_pass'])
    def test_reviewer_rejects_skip(self):
        spec=self.spec('completion_limit'); old='x=1\n'; new='completion_limit=2\n'; self.assertFalse(review(spec,engineer(spec)+'\n@pytest.mark.skip\ndef test_skip(): pass\n',old,new,patch(spec['path'],old,new))['structural_pass'])
    def test_model_role_separation(self):
        calls=[]; vals={'architect':{'instruction':'spec'},'test_engineer':{'tests':'tests'},'developer':{'patch':'diff'},'reviewer':{'findings':['risk']}}
        def mock(role,directive,data): calls.append((role,data.copy())); return vals[role],{'role':role}
        result=draft({'id':'a'},'source',mock)
        self.assertEqual([x[0] for x in calls],list(vals)); self.assertNotIn('patch',calls[1][1]); self.assertNotIn('tests',calls[2][1]); self.assertEqual(calls[3][1]['tests'],'tests'); self.assertFalse(result['harbor_validated'])
    def test_model_schema_failure(self):
        with self.assertRaises(ValueError): draft({},'',lambda *a: ({'instruction':[]},{}))
