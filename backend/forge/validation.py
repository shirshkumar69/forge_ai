"""Execute the official Harbor matrix; never equate a zero reward with a valid nop."""
import argparse
import json
import math
import re
import shutil
import subprocess
import time
from pathlib import Path
from datetime import datetime, timezone
from .packaging import check
from .intake import sha256, write_json


def command(args, log, timeout):
    start = time.monotonic()
    try:
        with log.open('w', encoding='utf-8') as f:
            p = subprocess.run(args, stdout=f, stderr=subprocess.STDOUT, timeout=timeout)
        code, error = p.returncode, None
    except (OSError, subprocess.TimeoutExpired) as e:
        code, error = None, type(e).__name__
    return {'command': args, 'exit_code': code, 'error': error, 'seconds': round(time.monotonic()-start,3), 'log': log.name}


def preflight(out):
    out.mkdir(parents=True, exist_ok=True)
    checks = []
    for name, args in [('git',['git','--version']),('docker',['docker','info','--format','{{.ServerVersion}}']),('harbor',['harbor','--version']),('cli',['harbor','run','--help'])]:
        log = out/f'{name}.log'
        if not shutil.which(args[0]):
            checks.append({'name':name,'ok':False,'reason':'executable not found'}); continue
        result = command(args,log,30)
        output = log.read_text(errors='replace') if log.exists() else ''
        ok = result['exit_code']==0
        if name=='harbor': ok = ok and bool(re.search(r'(?<![\d.])0\.25\.\d+(?![\d.])',output))
        if name=='cli': ok = ok and all(x in output for x in ('--no-delete','--path','--agent'))
        checks.append({'name':name,'ok':ok,**result})
    report={'ready':all(c['ok'] for c in checks),'checks':checks}
    write_json(out/'preflight.json',report); return report


def load(p):
    return json.loads(p.read_text(encoding='utf-8'))


def finite_reward(v):
    return type(v) in (int,float) and math.isfinite(v) and 0<=v<=1


def inspect_trial(root, task, agent):
    """Read trial-level result, not job averages or arbitrary reward files."""
    try:
        trials=[]
        for path in root.rglob('result.json'):
            obj=load(path)
            if isinstance(obj,dict) and 'trial_name' in obj and 'task_name' in obj:
                trials.append((path,obj))
        if len(trials)!=1: raise ValueError(f'expected one trial, found {len(trials)}')
        path,obj=trials[0]
        if obj['task_name']!=task.name or (obj.get('agent_info') or {}).get('name')!=agent: raise ValueError('trial identity mismatch')
        if obj.get('exception_info') is not None or not obj.get('finished_at'): raise ValueError('trial incomplete or exception recorded')
        rewards=(obj.get('verifier_result') or {}).get('rewards') or {}
        reward=rewards.get('reward')
        if not finite_reward(reward): raise ValueError('null or invalid Harbor reward')
        # Harbor copies /logs/verifier into the trial verifier directory.
        v=path.parent/'verifier'
        verdict=load(v/'verdict.json'); reg=load(v/'regression.json'); feat=load(v/'feature.json')
        if not finite_reward(verdict.get('reward')) or verdict['reward']!=reward or verdict.get('reason')!='feature fraction': raise ValueError('verifier rejected regression/integrity or reward mismatch')
        expected_reg=load(task/'tests/regression_nodes.json'); expected_pass=load(task/'tests/pass_to_pass.json'); expected_feat=load(task/'tests/fail_to_pass.json')
        def matches(record, expected):
            return (len(record['nodes'])==len(expected) and set(record['nodes'])==set(expected) and set(record['outcomes'])==set(expected) and not record['collection_errors'])
        if not matches(reg,expected_reg) or reg['exit_code']!=0 or any(s not in ('passed','skipped') for s in reg['outcomes'].values()) or any(reg['outcomes'].get(n)!='passed' for n in expected_pass): raise ValueError('regression evidence not green')
        expected_status='failed' if agent=='nop' else 'passed'
        expected_reward=0.0 if agent=='nop' else 1.0
        if not matches(feat,expected_feat) or feat['exit_code']!=(1 if agent=='nop' else 0) or any(s!=expected_status for s in feat['outcomes'].values()) or reward!=expected_reward:
            return {'status':'REJECTED','reward':reward,'reason':'feature matrix mismatch','result':str(path.relative_to(root))}
        evidence={str(p.relative_to(root)):sha256(p) for p in (path,v/'verdict.json',v/'regression.json',v/'feature.json')}
        return {'status':'PASS','reward':reward,'reason':'matrix and node evidence verified','result':str(path.relative_to(root)),'evidence_sha256':evidence}
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as e:
        return {'status':'UNVERIFIED','reward':None,'reason':str(e)}


def run(packages, out, timeout=4000):
    packages=packages.resolve(); out=out.resolve()
    if out.is_relative_to(packages) or packages.is_relative_to(out) or out.exists(): raise ValueError('output must be new and separate')
    out.mkdir(parents=True)
    pre=preflight(out/'preflight')
    report={'schema':1,'created_at':datetime.now(timezone.utc).isoformat(),'evidence_type':'official_harbor_controller','preflight':pre,'tasks':[],'official_runs':0,'matrix_passed':0,'submission_ready':False}
    # A matrix pass alone is not sufficient for a submission. Bind the prior
    # packaging evidence to the current files and retain its baseline status.
    try:
        prior=load(packages.parent/'package_report.json')
        prior_tasks={t['id']:t['files'] for t in prior['tasks']}
        report['prior_baseline_gate']=bool(prior.get('git_checkout_verified_locally') and prior.get('regression_green') and prior.get('source_unchanged') and prior.get('regression_failed')==0)
    except (OSError,ValueError,KeyError,TypeError):
        prior_tasks={}; report['prior_baseline_gate']=False
    report_file=out/'validation_report.json'
    def save(): write_json(report_file,report)
    for task in sorted(packages.iterdir()):
        if not task.is_dir(): continue
        item={'id':task.name,'status':'PENDING','runs':{}}
        report['tasks'].append(item)
        try:
            if not re.fullmatch('[0-9a-f]{16}',task.name) or any(p.is_symlink() for p in task.rglob('*')): raise ValueError('invalid task directory or symlink')
            item['package_sha256']=check(task)
            item['matches_packaging_report']=prior_tasks.get(task.name)==item['package_sha256']
        except Exception as e:
            item.update(status='INVALID_PACKAGE',reason=str(e)); save(); continue
        if not pre['ready']:
            item['status']='BLOCKED_PREFLIGHT'; save(); continue
        task_out=out/task.name; task_out.mkdir()
        for agent in ('nop','oracle'):
            dest=task_out/agent
            args=['harbor','run','-p',str(task),'-a',agent,'-k','1','-o',str(dest),'--no-delete','-y']
            execution=command(args,task_out/f'{agent}.log',timeout)
            report['official_runs']+=1
            result=inspect_trial(dest,task,agent) if execution['exit_code']==0 else {'status':'EXECUTION_FAILED','reward':None,'reason':execution['error'] or f"exit {execution['exit_code']}"}
            item['runs'][agent]={**result,'execution':execution}; save()
        try: unchanged=check(task)==item['package_sha256']
        except Exception: unchanged=False
        item['package_unchanged']=unchanged
        item['status']='MATRIX_PASS' if unchanged and all(r['status']=='PASS' for r in item['runs'].values()) else 'MATRIX_NOT_VERIFIED'
        report['matrix_passed']+=int(item['status']=='MATRIX_PASS'); save()
    report['status']='BLOCKED_PREFLIGHT' if not pre['ready'] else 'MATRIX_COMPLETE' if len(report['tasks'])==5 and report['matrix_passed']==5 else 'MATRIX_INCOMPLETE'
    # Other gates (provenance, novelty, live generation) are not proven by this controller.
    save(); return report


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--packages',type=Path,required=True); p.add_argument('--out',type=Path,required=True); p.add_argument('--timeout',type=int,default=4000); a=p.parse_args()
    if a.timeout<=0: p.error('timeout must be positive')
    r=run(a.packages,a.out,a.timeout); print(json.dumps({k:r[k] for k in ('status','official_runs','matrix_passed','submission_ready')},indent=2)); return 0 if r['status']=='MATRIX_COMPLETE' else 2

if __name__=='__main__': raise SystemExit(main())
