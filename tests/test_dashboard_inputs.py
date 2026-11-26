import io, json, os, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
from forge.dashboard import Controller, BUNDLED, archive_info, setup_checks, snapshot

class UserInputTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name); self.c=Controller(self.root/'runs',BUNDLED)
    def test_bundled(self):
        a=self.c.source(); self.assertTrue(a['host_trusted']); self.assertEqual(a['modules'],17); self.assertEqual(len(a['commit']),40)
    def test_upload_and_reset(self):
        self.assertTrue(self.c.select_archive(BUNDLED.read_bytes())['host_trusted']); self.assertNotEqual(self.c.archive,BUNDLED); self.assertTrue(self.c.reset_archive()['host_trusted']); self.assertEqual(self.c.archive,BUNDLED)
    def test_other_snapshot_is_inspection_only(self):
        data=io.BytesIO(BUNDLED.read_bytes())
        with zipfile.ZipFile(data,'a') as z: z.comment=b'a'*40
        self.assertFalse(self.c.select_archive(data.getvalue())['host_trusted'])
        with self.assertRaisesRegex(ValueError,'inspection/model-only'): self.c.start(True)
    def test_invalid_zip(self):
        for raw in (b'not zip',b''):
            with self.assertRaises(ValueError): archive_info(raw)
    def test_unsafe_zip(self):
        for name in ('../evil','C:/evil','root/.git/config','root/CON.txt','root/evil\\bad'):
            data=io.BytesIO()
            with zipfile.ZipFile(data,'w') as z: z.writestr(name,'x')
            with self.assertRaisesRegex(ValueError,'Unsafe'): archive_info(data.getvalue())
    def test_model_params_ephemeral(self):
        with patch('forge.dashboard.subprocess.Popen') as launch:
            self.c.start_model({'provider':'openrouter','model':'provider/test','key':'fake-test-token','target':2,'budget':16,'mutations':4})
            argv=launch.call_args.args[0]; env=launch.call_args.kwargs['env']; self.assertIn('2',argv); self.assertIn('16',argv); self.assertNotIn('fake-test-token',argv); self.assertEqual(env['FORGE_API_BASE'],'https://openrouter.ai/api/v1'); self.assertEqual(env['FORGE_API_KEY'],'fake-test-token'); self.assertNotEqual(os.getenv('FORGE_API_KEY'),'fake-test-token')
    def test_invalid_provider(self):
        with self.assertRaises(ValueError): self.c.start_model({'provider':'other','model':'test','key':'fake'})
    def test_failed_early_launch_is_visible(self):
        run='run-123456abcdef'; (self.c.root/(run+'.log')).write_text('error')
        self.assertIn(run,[x['id'] for x in self.c.list_runs()]); self.assertEqual(snapshot(self.c.run_path(run))['status'],'NOT_STARTED')
    def test_stage_log_present(self):
        run=self.root/'run'; run.mkdir(); (run/'exec.log').write_text('actual failure'); (run/'pipeline_state.json').write_text(json.dumps({'stages':{'intake':{'status':'FAILED','log':'exec.log'}}})); self.assertEqual(snapshot(run)['stage_logs'][0]['text'],'actual failure')
    def test_checks(self):
        self.assertIn('docker_cli',setup_checks()); self.assertIn('pytest',setup_checks())
