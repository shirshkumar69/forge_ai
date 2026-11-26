import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from forge.dashboard import Controller, snapshot, inside, PROJECT

class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name); self.c=Controller(self.root/'runs')
    def tearDown(self): self.tmp.cleanup()
    def test_archive_metrics(self):
        s=snapshot(self.c.run_path('archive')); self.assertEqual(len(s['stages']),9); self.assertEqual(s['reports']['repair']['after']['killed'],55); self.assertFalse(s['submission_ready'])
    def test_empty_snapshot(self): self.assertEqual(snapshot(self.root)['status'],'NOT_STARTED')
    def test_traversal(self):
        with self.assertRaises(ValueError): inside(self.root/'runs','../outside')
        with self.assertRaises(ValueError): self.c.run_path('../')
    def test_file_allowlist(self):
        with self.assertRaises(ValueError): self.c.detail('archive','41573c5230d649cf','../../etc/passwd')
    def test_real_file(self): self.assertIn('confirmation',self.c.detail('archive','41573c5230d649cf','instruction').lower())
    def test_no_source(self):
        with self.assertRaises(ValueError): self.c.start(True)
    def test_archive_resume(self):
        self.c.archive=self.root/'source.zip'; self.c.archive.touch(); self.c.host_trusted=True
        with self.assertRaises(ValueError): self.c.start(True,'archive')
    def test_launch_argv(self):
        self.c.archive=self.root/'source.zip'; self.c.archive.touch(); self.c.host_trusted=True
        with patch('forge.dashboard.subprocess.Popen') as p:
            self.c.start(True); args=p.call_args.args[0]; self.assertIn('--diagnostic',args); self.assertIn(str(self.c.archive),args); self.assertEqual(p.call_args.kwargs['cwd'],PROJECT)
