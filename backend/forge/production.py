"""Strict workstation setup and live-generation launch. No credentials in evidence."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from . import model_factory as mf, model_pipeline as mp
from .discovery import digest
from .intake import git, manifest, write_json, sha256
from .model_agents import request
from .validation import preflight

ORIGIN='https://github.com/pallets/click.git'
DEFAULT_TAG='8.5.1'
IMAGE='forge-model-sandbox:1.5'
ROOT=Path(__file__).resolve().parents[2]
HEX=re.compile(r'[0-9a-f]{40}')

def external(args, timeout=120):
    # Provider credentials never needed by setup subprocesses.
    env={k:v for k,v in os.environ.items() if k not in ('FORGE_API_KEY','OPENAI_API_KEY','ANTHROPIC_API_KEY')}
    env['GIT_TERMINAL_PROMPT']='0'
    return subprocess.run(args,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=timeout,check=True).stdout.strip()

def remote_tag(tag, run=external):
    if not re.fullmatch(r'\d+\.\d+\.\d+',tag): raise ValueError('Choose a stable numeric release tag')
    ref='refs/tags/'+tag
    rows={}
    for line in run(['git','ls-remote','--tags',ORIGIN,ref,ref+'^{}']).splitlines():
        parts=line.split()
        if len(parts)==2 and HEX.fullmatch(parts[0]) and parts[1] in (ref,ref+'^{}'): rows[parts[1]]=parts[0]
    if ref not in rows: raise ValueError('Release tag not found on official remote')
    return rows.get(ref+'^{}',rows[ref])

def checkout(work,tag,run=external):
    commit=remote_tag(tag,run)
    repo=work/'click'
    if not repo.exists(): run(['git','clone','--depth','1','--single-branch','--branch',tag,ORIGIN,str(repo)],timeout=300)
    verify_checkout(repo,commit)
    return repo,commit

def verify_checkout(repo,commit):
    if not HEX.fullmatch(commit) or git(repo,'remote','get-url','origin')!=ORIGIN or git(repo,'rev-parse','HEAD')!=commit or git(repo,'status','--porcelain','--untracked-files=all'):
        raise ValueError('Checkout must be clean and match the official release commit')
    if not (repo/'src/click/__init__.py').is_file() or not (repo/'tests').is_dir(): raise ValueError('Unexpected Click layout')

def image_id(run=external):
    value=run(['docker','image','inspect','--format','{{.Id}}',IMAGE])
    if not re.fullmatch(r'sha256:[0-9a-f]{64}',value): raise ValueError('Invalid sandbox image ID')
    return value

def baseline_green(result):
    try:
        r=result['regression']; nodes=r['nodes']; outcomes=r['outcomes']; phases=r['phases']
        return bool(result['integrity'] is True and type(r['exit_code']) is int and r['exit_code']==0 and not r['collection_errors'] and nodes and len(set(nodes))==len(nodes) and set(nodes)==set(outcomes)==set(phases) and 'passed' in outcomes.values() and all(v in ('passed','skipped') for v in outcomes.values()) and all((p.get('setup')=='passed' and p.get('call')=='passed' and p.get('teardown')=='passed') if outcomes[n]=='passed' else ('skipped' in p.values() and 'failed' not in p.values()) for n,p in phases.items()))
    except (KeyError,TypeError,AttributeError): return False

def diagnostics(out):
    out.mkdir(parents=True,exist_ok=True)
    checks=preflight(out/'tools')
    report={'python':sys.version.split()[0],'python_ok':sys.version_info[:2]>=(3,12),'tools':checks,'model_configured':bool(os.getenv('FORGE_MODEL') and os.getenv('FORGE_API_KEY')),'host_less_available':bool(shutil.which('less')),'live_model_checked':False,'official_harbor_checked':False}
    report['ready_for_prepare']=report['python_ok'] and checks['ready']
    write_json(out/'diagnostics.json',report); return report

def prepare(work,tag):
    work.mkdir(parents=True,exist_ok=True)
    receipt=work/'readiness.json'; receipt.unlink(missing_ok=True)
    report={'status':'BLOCKED','tag':tag,'official_origin':ORIGIN,'official_harbor_validated':False,'model_api_called':False}
    try:
        if not diagnostics(work/'diagnostics')['ready_for_prepare']: raise ValueError('Python, Git, Docker or Harbor preflight failed')
        repo,commit=checkout(work,tag); report['base_commit']=commit; before=manifest(repo)
        # Build from the exact current toolkit; never reuse the previous worker image.
        external(['docker','build','-f',str(ROOT/'Dockerfile.model-sandbox'),'-t',IMAGE,str(ROOT)],timeout=1200)
        iid=image_id(); report['sandbox_image_id']=iid
        out=work/'baseline'; out.mkdir(exist_ok=True); (out/'result.json').unlink(missing_ok=True)
        result=mf.sandbox(iid,repo,out,'baseline'); write_json(out/'result.json',result)
        verify_checkout(repo,commit)
        if before!=manifest(repo) or not baseline_green(result): raise ValueError('Unmodified default regression suite is not green or source integrity changed')
        report.update(status='READY_FOR_LIVE_SMOKE',source_manifest_sha256=digest(before),baseline_sha256=sha256(out/'result.json'),baseline_counts={s:list(result['regression']['outcomes'].values()).count(s) for s in ('passed','skipped','failed')})
    except (ValueError,OSError,RuntimeError,subprocess.SubprocessError,KeyError,TypeError) as e:
        # No subprocess output or arbitrary exception message (could contain secrets).
        report['blocker']=str(e) if type(e) is ValueError and str(e) in ('Python, Git, Docker or Harbor preflight failed','Unmodified default regression suite is not green or source integrity changed','Release tag not found on official remote','Checkout must be clean and match the official release commit','Choose a stable numeric release tag') else type(e).__name__
    write_json(receipt,report); return report

def verify_ready(work):
    r=json.loads((work/'readiness.json').read_text()); repo=work/'click'
    if r.get('status')!='READY_FOR_LIVE_SMOKE': raise ValueError('Run prepare and resolve its blockers first')
    commit=remote_tag(r['tag']); verify_checkout(repo,commit)
    if r.get('base_commit')!=commit or r.get('source_manifest_sha256')!=digest(manifest(repo)) or r.get('sandbox_image_id')!=image_id(): raise ValueError('Prepared source or sandbox image changed')
    result=work/'baseline/result.json'
    if sha256(result)!=r.get('baseline_sha256') or not baseline_green(json.loads(result.read_text())): raise ValueError('Baseline evidence missing, modified or non-green')
    if not diagnostics(work/'launch-diagnostics')['ready_for_prepare']: raise ValueError('Current tool preflight failed')
    return repo,commit,r['sandbox_image_id']

def model_smoke(call=request):
    result,record=call('connectivity_check','Return exactly {"ok":true}.',{'purpose':'FORGE connectivity check; no repository data'})
    if result!={'ok':True} or result.get('ok') is not True: raise ValueError('Unexpected model connectivity response')
    return {'status':'LIVE_RESPONSE_RECEIVED','record':record,'repository_sent':False,'calls':1}

def launch(work,out,target,limit,mutations):
    repo,commit,iid=verify_ready(work)
    if out.exists() or out.is_relative_to(repo): raise ValueError('Choose a fresh output directory outside Click')
    if not os.getenv('FORGE_MODEL') or not os.getenv('FORGE_API_KEY'): raise ValueError('Set FORGE_MODEL and FORGE_API_KEY locally')
    smoke=model_smoke()
    report=mp.run(repo,out,commit,runner=lambda repo,folder,mode:mf.sandbox(iid,repo,folder,mode),target=target,limit=limit,mutations=mutations)
    write_json(out/'provider_smoke.json',smoke)
    write_json(out/'workstation_launch.json',{'base_commit':commit,'sandbox_image_id':iid,'readiness_sha256':sha256(work/'readiness.json'),'provider_smoke_sha256':sha256(out/'provider_smoke.json'),'production_report_sha256':sha256(out/'production_report.json'),'model_audit_sha256':sha256(out/'model_audit.json'),'model_factory_report_sha256':sha256(out/'model_factory_report.json'),'target':target,'connectivity_calls':1,'factory_call_budget':limit,'official_harbor_validated':False})
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='command',required=True)
    d=sub.add_parser('doctor'); d.add_argument('--out',type=Path,required=True)
    a=sub.add_parser('prepare'); a.add_argument('--work',type=Path,required=True); a.add_argument('--tag',default=DEFAULT_TAG)
    b=sub.add_parser('launch'); b.add_argument('--work',type=Path,required=True); b.add_argument('--out',type=Path,required=True); b.add_argument('--target',type=int,default=1,choices=range(1,6)); b.add_argument('--call-budget',type=int,default=15,choices=range(6,102)); b.add_argument('--mutations',type=int,default=3,choices=range(1,13))
    x=p.parse_args()
    try:
        if x.command=='doctor': report=diagnostics(x.out.resolve()); ok=report['ready_for_prepare']
        elif x.command=='prepare': report=prepare(x.work.resolve(),x.tag); ok=report['status']=='READY_FOR_LIVE_SMOKE'
        else: report=launch(x.work.resolve(),x.out.resolve(),x.target,x.call_budget,x.mutations); ok=report['draft_count']==x.target
        print(json.dumps(report,indent=2)); return 0 if ok else 2
    except (ValueError,OSError,RuntimeError,subprocess.SubprocessError,KeyError,TypeError) as e:
        print('Production launch blocked: '+type(e).__name__,file=sys.stderr); return 2
if __name__=='__main__': raise SystemExit(main())
