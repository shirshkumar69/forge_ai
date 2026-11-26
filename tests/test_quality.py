import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from forge.quality import WEIGHTS, score, select, mutation_evidence, official_matrix, unique_index
from forge.intake import sha256


def row(ident, family='a', path='src/a.py', good=True, gates=True, strength=1):
    return {'id':ident,'title':ident,'family':family,'path':path,'local_gate':good,'mandatory_gates':{'matrix':gates},'components':{k:strength for k in WEIGHTS}}

class QualityTests(unittest.TestCase):
    def test_weights(self): self.assertEqual(sum(WEIGHTS.values()),100)
    def test_score_full(self): self.assertEqual(score({k:1 for k in WEIGHTS}),100)
    def test_invalid_score(self):
        for bad in (float('nan'),-1,1.1,True):
            with self.assertRaises(ValueError): score({**{k:1 for k in WEIGHTS},'diversity':bad})
    def test_unknown_dimension(self):
        with self.assertRaises(ValueError): score({'fake':1})
    def test_hard_gate(self): self.assertEqual(select([row('a',gates=False)],eligible=True),[])
    def test_local_rejection(self): self.assertEqual(select([row('a',good=False)]),[])
    def test_no_filler(self): self.assertEqual(len(select([row('a'),row('b',gates=False)],eligible=True)),1)
    def test_diversity(self):
        a=row('a'); b=row('b'); c=row('c','b','src/b.py',strength=.95)
        self.assertEqual([r['id'] for r in select([a,b,c])],['a','c','b'])
    def test_deterministic(self):
        a,b=row('a'),row('b'); self.assertEqual(select([a,b]),select([b,a]))
    def test_limit(self): self.assertEqual(len(select([row(str(i)) for i in range(9)])),5)
    def test_duplicate_identity(self):
        with self.assertRaises(ValueError): unique_index([{'id':'a'},{'id':'a'}],'id')
    def test_missing_harbor(self): self.assertFalse(official_matrix(None,Path('pkg'),{}))
    def test_preflight_only(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td); (p/'validation_report.json').write_text(json.dumps({'tasks':[{'id':'pkg','status':'BLOCKED_PREFLIGHT'}]}))
            self.assertFalse(official_matrix(p,Path('pkg'),{}))
    def test_mutation_record(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); folder=root/'task'; control=folder/'control'; control.mkdir(parents=True); dest=folder/'m001'; dest.mkdir()
            node='test_feature.py::test_one'; expected=[node]
            def result(s): return {'exit_code':int(s=='failed'),'collection_errors':[],'nodes':expected,'phases':{node:{'setup':'passed','teardown':'passed','call':s}}}
            (control/'result.json').write_text(json.dumps(result('passed')))
            (dest/'result.json').write_text(json.dumps(result('failed'))); (dest/'mutation.patch').write_text('patch'); (dest/'pytest.log').write_text('log')
            m={'id':'m001','status':'killed','patch_sha256':sha256(dest/'mutation.patch'),'log_sha256':sha256(dest/'pytest.log'),'result_sha256':sha256(dest/'result.json')}
            r={'task':'task','control':'survived','mutants':[m],'generated':1,'killed':1,'survived':0,'invalid':0,'mutation_score':1.0}
            self.assertEqual(mutation_evidence(root,r,expected)['killed'],1)
            r['killed']=0
            with self.assertRaises(ValueError): mutation_evidence(root,r,expected)
            r['killed']=1; m['status']='survived'
            with self.assertRaises(ValueError): mutation_evidence(root,r,expected)
            m['status']='killed'; (dest/'pytest.log').write_text('modified')
            with self.assertRaises(ValueError): mutation_evidence(root,r,expected)
