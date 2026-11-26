import unittest
from forge.repair import propose, all_fail

class RepairTests(unittest.TestCase):
    def test_confirmation(self):
        p = propose('uppercase the default token', {'status':'survived','operator':'discard_transform','original':'yes[0].upper()'})
        self.assertEqual(p[0], 'test_repair_affirmative_hint')
        compile(p[1], 'test', 'exec')
    def test_aliases(self):
        p = propose('Do not change groups without aliases', {'status':'survived','operator':'drop_boolean_operand','original':'command_aliases or {}'})
        self.assertEqual(p[0], 'test_repair_no_aliases')
        compile(p[1], 'test', 'exec')
    def test_contract_required(self):
        self.assertIsNone(propose('', {'status':'survived','operator':'discard_transform','original':'yes[0].upper()'}))
    def test_no_repair_killed(self):
        self.assertIsNone(propose('uppercase the default token', {'status':'killed','operator':'discard_transform','original':'yes[0].upper()'}))
    def test_unknown_not_forced(self):
        self.assertIsNone(propose('None means unlimited', {'status':'survived','operator':'force_branch','original':'items if limit is None else items[:limit]'}))
    def record(self, calls):
        return {'exit_code':int('failed' in calls),'nodes':['a','b'],'collection_errors':[], 'phases':{n:{'setup':'passed','call':c,'teardown':'passed'} for n,c in zip(['a','b'],calls)}}
    def test_all_fail(self): self.assertTrue(all_fail(self.record(['failed','failed']),['a','b']))
    def test_partial_failure_rejected(self): self.assertFalse(all_fail(self.record(['failed','passed']),['a','b']))
    def test_missing_rejected(self): self.assertFalse(all_fail(None,['a','b']))
    def test_setup_error_rejected(self):
        r=self.record(['failed','failed']); r['phases']['a']['setup']='failed'; self.assertFalse(all_fail(r,['a','b']))
