import json
from pathlib import Path
import unittest
from forge.harbor_verifier import score
from forge.packaging import check
ROOT=Path(__file__).resolve().parents[1]
def record(outcomes, code=0):
    return {'nodes':list(outcomes),'outcomes':outcomes,'exit_code':code,'collection_errors':[]}
class TestVerifier(unittest.TestCase):
    def setUp(self): self.reg=record({'r':'passed','s':'skipped'}); self.f=['f1','f2']
    def grade(self,f,r=None): return score(r or self.reg,f,['r','s'],['r'],self.f)[0]
    def test_oracle(self): self.assertEqual(self.grade(record({'f1':'passed','f2':'passed'})),1)
    def test_nop(self): self.assertEqual(self.grade(record({'f1':'failed','f2':'failed'},1)),0)
    def test_partial(self): self.assertEqual(self.grade(record({'f1':'passed','f2':'failed'},1)),.5)
    def test_regression_failure(self): self.assertEqual(self.grade(record({'f1':'passed','f2':'passed'}),record({'r':'failed','s':'skipped'},1)),0)
    def test_regression_skip_bypass(self): self.assertEqual(self.grade(record({'f1':'passed','f2':'passed'}),record({'r':'skipped','s':'skipped'})),0)
    def test_missing_feature(self): self.assertEqual(self.grade(record({'f1':'passed'})),0)
    def test_feature_skip(self): self.assertEqual(self.grade(record({'f1':'passed','f2':'skipped'})),0)
    def test_crash(self): self.assertIsNone(self.grade(record({},3)))
    def test_missing_regression(self): self.assertEqual(self.grade(record({'f1':'passed','f2':'passed'}),record({'r':'passed'})),0)
    def test_bundled_packages(self):
        d=ROOT/'evidence/harbor_drafts'; report=json.loads((d/'package_report.json').read_text()); self.assertEqual(len(report['tasks']),5)
        for task in report['tasks']: self.assertEqual(check(d/'tasks'/task['id']),task['files'])
