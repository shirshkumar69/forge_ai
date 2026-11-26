"""Standalone verifier copied into each generated Harbor package."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

class Recorder:
    def __init__(self):
        self.nodes = []
        self.reports = {}
        self.collection_errors = []
    def pytest_collection_finish(self, session):
        self.nodes = [i.nodeid for i in session.items]
    def pytest_collectreport(self, report):
        if report.failed:
            self.collection_errors.append(report.nodeid)
    def pytest_runtest_logreport(self, report):
        self.reports.setdefault(report.nodeid, {})[report.when] = report.outcome
    def results(self, code):
        outcomes = {}
        for n in self.nodes:
            phases = self.reports.get(n, {})
            if 'failed' in phases.values(): outcomes[n] = 'failed'
            elif 'skipped' in phases.values(): outcomes[n] = 'skipped'
            elif phases.get('call') == 'passed' and phases.get('teardown') == 'passed': outcomes[n] = 'passed'
            else: outcomes[n] = 'missing'
        return {'exit_code': int(code), 'nodes': self.nodes, 'outcomes': outcomes, 'collection_errors': self.collection_errors}

def worker(args):
    import pytest
    rec = Recorder()
    code = pytest.main(args.pytest_args, plugins=[rec])
    data=rec.results(code); data['phases']=rec.reports
    Path(args.record).write_text(json.dumps(data, sort_keys=True))
    return 0

def execute(repo, target, output, feature=False):
    output.mkdir(parents=True, exist_ok=True)
    record = output / ('feature.json' if feature else 'regression.json')
    record.unlink(missing_ok=True)
    env = os.environ.copy()
    for k in ('PYTEST_ADDOPTS','PYTEST_PLUGINS','PYTHONHOME'): env.pop(k,None)
    env.update(PYTHONPATH=str(repo/'src'), PYTEST_DISABLE_PLUGIN_AUTOLOAD='1', PYTHONDONTWRITEBYTECODE='1')
    opts = ['-q','--tb=short','-p','no:cacheprovider']
    if feature: opts += ['-o','addopts=','--rootdir',str(target.parent)]
    cmd = [sys.executable,str(Path(__file__).resolve()),'record',str(record),*opts,str(target)]
    with (output/('feature.log' if feature else 'regression.log')).open('w') as log:
        proc = subprocess.run(cmd,cwd=repo,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=600)
    if proc.returncode or not record.is_file(): raise RuntimeError('pytest worker crashed')
    return json.loads(record.read_text())

def protected_manifest(repo):
    files = [p for p in (repo/'tests').rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc']
    files += [repo/'pyproject.toml']
    return {p.relative_to(repo).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)}

def score(reg, feat, expected_reg, expected_pass, expected_feature):
    for record in (reg,feat):
        if record['exit_code'] not in (0,1,2,5): return None,'pytest infrastructure failure'
    if set(reg['nodes']) != set(expected_reg) or len(reg['nodes']) != len(expected_reg) or reg['collection_errors'] or reg['exit_code'] != 0 or any(s not in ('passed','skipped') for s in reg['outcomes'].values()) or any(reg['outcomes'].get(n) != 'passed' for n in expected_pass):
        return 0.0,'regression gate failed'
    if set(feat['nodes']) != set(expected_feature) or len(feat['nodes']) != len(expected_feature) or feat['collection_errors'] or not expected_feature or any(s not in ('passed','failed') for s in feat['outcomes'].values()):
        return 0.0,'feature collection or execution incomplete'
    return sum(feat['outcomes'].get(n)=='passed' for n in expected_feature)/len(expected_feature),'feature fraction'

def verify(repo, tests, output):
    output.mkdir(parents=True,exist_ok=True)
    reward_file=output/'reward.txt'; reward_file.unlink(missing_ok=True)
    load=lambda n: json.loads((tests/n).read_text())
    try:
        if protected_manifest(repo) != load('protected_files.json'):
            reward,reason=0.0,'protected upstream tests/config changed'
        else:
            reg=execute(repo,repo/'tests',output)
            feat=execute(repo,tests/'test_feature.py',output,True)
            reward,reason=score(reg,feat,load('regression_nodes.json'),load('pass_to_pass.json'),load('fail_to_pass.json'))
    except Exception as e:
        reward,reason=None,f'{type(e).__name__}: {e}'
    (output/'verdict.json').write_text(json.dumps({'reward':reward,'reason':reason},indent=2)+'\n')
    if reward is not None: reward_file.write_text(f'{reward}\n')
    return 0 if reward is not None else 2

def main():
    if len(sys.argv)>1 and sys.argv[1]=='record':
        return worker(argparse.Namespace(record=sys.argv[2],pytest_args=sys.argv[3:]))
    p=argparse.ArgumentParser(); p.add_argument('--repo',type=Path,required=True); p.add_argument('--tests',type=Path,required=True); p.add_argument('--out',type=Path,required=True); a=p.parse_args()
    return verify(a.repo.resolve(),a.tests.resolve(),a.out.resolve())
if __name__=='__main__': raise SystemExit(main())
