import unittest
from forge.mutation import candidates, classify

class MutationTests(unittest.TestCase):
    def test_changed_line_only(self):
        before='def f(x):\n    if x == 2: return True\n    return x == 4\n'
        after=before.replace('x == 4','x >= 4')
        found=candidates(before,after,20)
        self.assertTrue(found)
        self.assertTrue(all(m['line']==3 for m in found))
        self.assertTrue(any(m['operator']=='comparison' for m in found))
    def test_determinism_and_limit(self):
        a='def f(x):\n    return x > 0 and x < 4\n'
        self.assertEqual(candidates('',a,2),candidates('',a,2))
        self.assertEqual(len(candidates('',a,2)),2)
        self.assertEqual(len({m['operator'] for m in candidates('',a,2)}),2)
    def test_unicode_offsets(self):
        a='def f():\n    return "é" == "x"\n'
        ms=candidates('',a,10)
        self.assertTrue(ms)
        for m in ms: compile(m['source'],'test','exec')
    def test_no_changes(self): self.assertEqual(candidates('x=1\n','x=1\n',12),[])
    def record(self,call='passed',code=0,setup='passed',teardown='passed'):
        return {'exit_code':code,'nodes':['a'],'collection_errors':[],'phases':{'a':{'setup':setup,'call':call,'teardown':teardown}}}
    def test_killed(self): self.assertEqual(classify(self.record('failed',1),['a']),'killed')
    def test_survived(self): self.assertEqual(classify(self.record(),['a']),'survived')
    def test_setup_failure(self): self.assertEqual(classify(self.record('failed',1,setup='failed'),['a']),'invalid')
    def test_skip(self): self.assertEqual(classify(self.record('skipped'),['a']),'invalid')
    def test_collection_error(self):
        r=self.record(); r['collection_errors']=['x']; self.assertEqual(classify(r,['a']),'invalid')
    def test_missing_test(self): self.assertEqual(classify(self.record(),['a','b']),'invalid')
    def test_crash(self): self.assertEqual(classify(None,['a']),'invalid')
    def test_exit_inconsistent(self): self.assertEqual(classify(self.record('failed',0),['a']),'invalid')
