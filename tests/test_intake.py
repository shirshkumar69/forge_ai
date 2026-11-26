import tempfile
from pathlib import Path
import zipfile
import unittest
from forge.intake import extract_archive, parse_junit, manifest, inventory

class IntakeTests(unittest.TestCase):
    def test_archive_commit(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            with zipfile.ZipFile(p/'a.zip','w') as z:
                z.comment = b'a'*40
                z.writestr('click-main/example.txt','hello')
            dest=p/'out'; dest.mkdir()
            root, commit=extract_archive(p/'a.zip',dest)
            self.assertEqual(commit,'a'*40)
            self.assertEqual((root/'example.txt').read_text(),'hello')
    def test_archive_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            with zipfile.ZipFile(p/'a.zip','w') as z: z.writestr('../escape','bad')
            with self.assertRaises(ValueError): extract_archive(p/'a.zip',p/'out')
    def test_junit(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x.xml'
            p.write_text('<testsuites><testsuite><testcase name="a"/><testcase name="b"><failure message="bad"/></testcase><testcase name="c"><skipped/></testcase></testsuite></testsuites>')
            report=parse_junit(p)
            self.assertEqual((report['passed'],report['failed'],report['skipped_or_xfailed']),(1,1,1))
    def test_inventory_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'src/click').mkdir(parents=True); (p/'tests').mkdir()
            f=p/'src/click/a.py'; f.write_text('import os\ndef demo(): pass\n')
            self.assertEqual(inventory(p)['modules'][0]['symbols'][0]['name'],'demo')
            before=manifest(p); f.write_text('x=1\n'); self.assertNotEqual(before,manifest(p))

if __name__ == '__main__': unittest.main()
