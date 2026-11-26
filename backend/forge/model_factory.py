"""Generalized model-driven candidate factory. Never execute generated code on host."""
import argparse
import ast
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import uuid
from collections import defaultdict
from .discovery import index, screen, select, local_hits, digest, FAMILIES
from .intake import extract_archive, manifest, git, write_json, sha256
from .model_agents import request, draft
from .harbor_verifier import score
from .model_packaging import assemble

class Budget:
    def __init__(self, call, limit): self.call=call; self.limit=limit; self.used=0; self.audit=[]
    def __call__(self, role, directive, data):
        if self.used>=self.limit: raise ValueError('Model call budget exhausted')
        self.used+=1
        result,record=self.call(role,directive,data)
        self.audit.append({'role':role,'provider_record':record,'input_digest':digest(data),'output_digest':digest(result)})
        return result,record

def catalog(symbols, max_per_module=18):
    modules=defaultdict(list)
    for key,s in symbols.items():
        if not s['symbol'].split('.')[-1].startswith('_'):
            modules[s['path']].append((key,s['signature'][:350],s['excerpt'][:420]))
    return {p:[{'anchor':k,'signature':sig,'excerpt':ex} for k,sig,ex in rows[:max_per_module]] for p,rows in sorted(modules.items())}

def context(repo,c,symbols):
    anchor=c['evidence']; path=anchor['path']; lines=(repo/path).read_text().splitlines()
    start=max(0,anchor['line']-101); end=min(len(lines),anchor['end_line']+100)
    siblings=[{'anchor':k,'signature':v['signature'][:300]} for k,v in symbols.items() if v['path']==path][:70]
    return {'path':path,'start_line':start+1,'text':'\n'.join(lines[start:end])[:58000], 'module_signatures':siblings,'public_test_files':sorted(p.name for p in (repo/'tests').glob('test_*.py'))}

def static_check(repo,outputs):
    tests=outputs['tests']; patch=outputs['patch']; astree=ast.parse(tests)
    if not any(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name.startswith('test_') for n in ast.walk(astree)): raise ValueError('No test functions')
    if not any(isinstance(n,ast.Assert) or isinstance(n,ast.Attribute) and n.attr=='raises' for n in ast.walk(astree)): raise ValueError('No obvious behavioral assertion')
    for n in ast.walk(astree):
        if isinstance(n,ast.Attribute) and n.attr in {'skip','skipif','xfail','importorskip','pytest_plugins'}: raise ValueError('Skip/xfail not allowed')
        if isinstance(n,ast.Name) and n.id=='pytest_plugins': raise ValueError('Plugin override not allowed')
    if any(x in patch for x in ('GIT binary patch','Binary files ','rename from ','rename to ','new file mode','deleted file mode','old mode','new mode','\\ No newline')): raise ValueError('Only regular existing-file modifications allowed')
    headers=re.findall(r'^diff --git a/([^\s]+) b/([^\s]+)$',patch,re.M)
    if not headers or len(headers)>8 or len({a for a,b in headers})!=len(headers): raise ValueError('Invalid patch headers')
    if len(re.findall(r'^diff --git ',patch,re.M))!=len(headers): raise ValueError('Unsupported patch header')
    for a,b in headers:
        if a!=b or not re.fullmatch(r'src/click/(?:[a-zA-Z0-9_]+/)*[a-zA-Z0-9_]+\.py',a) or not (repo/a).is_file(): raise ValueError('Patch outside existing Click Python sources')
    old=re.findall(r'^--- a/(\S+)$',patch,re.M); new=re.findall(r'^\+\+\+ b/(\S+)$',patch,re.M)
    if old!=[a for a,b in headers] or new!=old: raise ValueError('Patch path mismatch')
    return old

def docker_command(image,source,draftdir,mode,name):
    return ['docker','run','--rm','--name',name,'--network','none','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--pids-limit','128','--memory','1536m','--cpus','2','--user','10001:10001','--tmpfs','/work:rw,exec,nosuid,nodev,size=512m,mode=1777','--mount',f'type=bind,source={source},target=/input,readonly','--mount',f'type=bind,source={draftdir},target=/draft,readonly',image,mode]

def sandbox(image,repo,folder,mode):
    name='forge-model-'+uuid.uuid4().hex
    # Do not expose .git, user files, credentials, or the solution to the nop run.
    with tempfile.TemporaryDirectory(prefix='forge-isolated-') as td:
        stage=Path(td); source=stage/'source'; source.mkdir(); inputs=stage/'draft'; inputs.mkdir()
        for part in ('src','tests','docs'):
            if (repo/part).is_dir():
                if any(p.is_symlink() for p in (repo/part).rglob('*')): raise ValueError('Source symlinks not permitted')
                shutil.copytree(repo/part,source/part,ignore=shutil.ignore_patterns('__pycache__','.pytest_cache','.git','.env','*.pyc'))
        for part in ('pyproject.toml','LICENSE.txt','uv.lock'):
            if (repo/part).is_file():
                if (repo/part).is_symlink(): raise ValueError('Source symlink not permitted')
                shutil.copyfile(repo/part,source/part)
        if mode!='baseline': shutil.copyfile(folder/'test_feature.py',inputs/'test_feature.py')
        if mode in ('oracle','mutant'): shutil.copyfile(folder/'solution.patch',inputs/'solution.patch')
        try:
            with (folder/(mode+'.docker.log')).open('wb') as f:
                proc=subprocess.run(docker_command(image,source,inputs,mode,name),stdout=f,stderr=subprocess.STDOUT,timeout=1500)
            log=folder/(mode+'.docker.log')
            if proc.returncode or log.stat().st_size>8_000_000: raise ValueError('Sandbox execution failed or oversized evidence')
            return json.loads(log.read_text())
        finally:
            subprocess.run(['docker','rm','-f',name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30)

def gate(nop,oracle):
    try:
        r0,r1=nop['regression'],oracle['regression']; f0,f1=nop['feature'],oracle['feature']
        for r in (r0,r1,f0,f1):
            if not r['nodes'] or len(r['nodes'])!=len(set(r['nodes'])) or set(r['outcomes'])!=set(r['nodes']) or r['collection_errors']: return False
        for f in (f0,f1):
            if 'phases' in f and (set(f['phases'])!=set(f['nodes']) or any(p.get('setup')!='passed' or p.get('teardown')!='passed' or p.get('call')!=f['outcomes'][k] for k,p in f['phases'].items())): return False
        expected=r0['nodes']; passing=[n for n,s in r0['outcomes'].items() if s=='passed']; features=f0['nodes']
        return bool(passing and len(features)>=3 and nop['integrity'] and oracle['integrity'] and r0['outcomes']==r1['outcomes'] and f0['exit_code']==1 and f1['exit_code']==0 and all(x=='failed' for x in f0['outcomes'].values()) and all(x=='passed' for x in f1['outcomes'].values()) and score(r0,f0,expected,passing,features)[0]==0 and score(r1,f1,expected,passing,features)[0]==1)
    except (KeyError,TypeError,ValueError): return False

def run(repo,out,commit,call=request,runner=None,limit=45,target=5,upstream=None,mode='live_api',enhance=None):
    if out.is_relative_to(repo) or (upstream and out.is_relative_to(upstream)): raise ValueError('Output must be outside source')
    out.mkdir(parents=True,exist_ok=False); before=manifest(repo); symbols=index(repo); budget=Budget(call,limit)
    report={'mode':mode,'status':'INCOMPLETE','base_commit_candidate':commit,'source_manifest_sha256':digest(before),'tasks':[],'submission_count':0,'harbor_validated':False,'model_calls':0,'candidate_count':0}
    try:
        result,_=budget('feature_discovery','Propose 10-15 substantively distinct backward-compatible new features, not bug fixes. Return {"candidates":[{"anchor":"exact catalog key","family":"one allowed family","identifier":"new snake_case name","title":"title","behavior":"positive, negative and default behavior"}]}. Do not use fixed templates. No network, credentials or vulnerability tasks.',{'catalog':catalog(symbols),'families':sorted(FAMILIES)})
        proposals=result.get('candidates') if isinstance(result,dict) else None
        if not isinstance(proposals,list): raise ValueError('Invalid discovery response')
        allowed={r['anchor'] for rows in catalog(symbols).values() for r in rows}
        accepted,rejected=screen(repo,{k:v for k,v in symbols.items() if k in allowed},[dict(p,origin='model') if isinstance(p,dict) else p for p in proposals[:20]])
        report['candidate_count']=len(accepted); write_json(out/'model_factory_report.json',report); write_json(out/'screening.json',{'accepted':accepted,'rejected':rejected}); families=set(); modules=set(); chosen=[]
        for c in select(accepted,len(accepted)):
            if len(chosen)>=target or budget.used+5>limit: break
            if c['family'] in families or c['evidence']['path'] in modules: continue
            folder=out/c['id']; folder.mkdir(); row={'id':c['id'],'title':c['title'],'family':c['family'],'module':c['evidence']['path'],'status':'QUARANTINED'}; report['tasks'].append(row)
            write_json(folder/'candidate.json',c); write_json(out/'model_factory_report.json',report)
            try:
                # Snapshot identifier check is only a lexical proxy, not semantic novelty certification.
                if upstream and local_hits(upstream,c['identifier']): raise ValueError('Identifier already present in comparison snapshot')
                result=draft(c,context(repo,c,symbols),budget); outputs=result['outputs']; write_json(folder/'model_draft.json',result)
                paths=static_check(repo,outputs)
                verdict,_=budget('independent_acceptance_review','Check requirements vs tests and patch for ambiguity, test leakage, feature (not bug fix), backward compatibility, and potentially existing behavior. Return {"accept":true or false,"reason":"specific evidence"}. This is advisory only, not execution or proof of novelty.',{'candidate':c,'draft':outputs,'source':context(repo,c,symbols)})
                write_json(folder/'acceptance_review.json',verdict)
                if not isinstance(verdict,dict) or verdict.get('accept') is not True or not isinstance(verdict.get('reason'),str) or not verdict['reason'].strip(): raise ValueError('Independent model review rejected')
                for f,k in [('instruction.md','instruction'),('test_feature.py','tests'),('solution.patch','patch')]: (folder/f).write_text(outputs[k],encoding='utf-8')
                row['patch_paths']=paths; row['status']='REVIEWED_UNEXECUTED'
                if runner:
                    n=runner(repo,folder,'nop'); write_json(folder/'nop.json',n)
                    o=runner(repo,folder,'oracle'); write_json(folder/'oracle.json',o)
                    if not gate(n,o): raise ValueError('Isolated validation gates failed')
                    row['status']='SANDBOX_GATE_PASSED_NOT_HARBOR'
                    if enhance:
                        n,o,extra=enhance(repo,folder,c,n,o,budget)
                        if not gate(n,o): raise ValueError('Enhanced tests failed sandbox gates')
                        write_json(folder/'nop.json',n); write_json(folder/'oracle.json',o); row.update(extra)
                    if re.fullmatch('[0-9a-f]{40}',commit or ''):
                        pkg=folder/'HARBOR_DRAFT_NOT_FOR_SUBMISSION'
                        row['package_sha256']=assemble(repo,folder,pkg,commit,n)
                chosen.append(row['id']); families.add(c['family']); modules.add(row['module'])
            except (ValueError, OSError, SyntaxError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as e:
                row.update(status='REJECTED',reason=type(e).__name__+': '+str(e)[:500])
            report['model_calls']=budget.used; write_json(out/'model_factory_report.json',report)
        report.update(status='REVIEWED_DRAFTS' if not runner else 'SANDBOX_DRAFTS',selected=chosen,selected_count=len(chosen),target_met=len(chosen)==target)
    finally:
        report.update(model_calls=budget.used,source_unchanged=manifest(repo)==before,upstream_novelty_verified=False,comparison_snapshot_sha256=digest(manifest(upstream)) if upstream else None)
        write_json(out/'model_audit.json',budget.audit); write_json(out/'model_factory_report.json',report)
    if not report['source_unchanged']: raise RuntimeError('Source changed')
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__); g=p.add_mutually_exclusive_group(required=True); g.add_argument('--archive',type=Path); g.add_argument('--repo',type=Path); p.add_argument('--out',type=Path,required=True); p.add_argument('--comparison-repo',type=Path); p.add_argument('--sandbox-image',help='Locally built trusted FORGE sandbox image; omit to quarantine without executing'); p.add_argument('--call-budget',type=int,default=45); p.add_argument('--target',type=int,default=5); a=p.parse_args()
    if not 6<=a.call_budget<=101 or not 1<=a.target<=5: p.error('Invalid budget/target')
    if not os.getenv('FORGE_MODEL') or not os.getenv('FORGE_API_KEY'): p.error('Set FORGE_MODEL and FORGE_API_KEY in environment')
    runner=None
    if a.sandbox_image:
        subprocess.run(['docker','info'],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); subprocess.run(['docker','image','inspect',a.sandbox_image],check=True,stdout=subprocess.DEVNULL)
        runner=lambda repo,folder,mode:sandbox(a.sandbox_image,repo,folder,mode)
    kwargs=dict(runner=runner,limit=a.call_budget,target=a.target,upstream=a.comparison_repo.resolve() if a.comparison_repo else None)
    if a.repo:
        repo=a.repo.resolve()
        if git(repo,'remote','get-url','origin').rstrip('/') not in ('https://github.com/pallets/click.git','https://github.com/pallets/click','git@github.com:pallets/click.git'): p.error('Use official pallets/click origin')
        if git(repo,'status','--porcelain','--untracked-files=all'): p.error('Use clean source checkout')
        report=run(repo,a.out.resolve(),git(repo,'rev-parse','HEAD'),**kwargs)
    else:
        with tempfile.TemporaryDirectory() as td:
            repo,commit=extract_archive(a.archive,Path(td)); report=run(repo,a.out.resolve(),commit,**kwargs)
    print(json.dumps(report,indent=2)); return 0 if report.get('target_met') else 2
if __name__=='__main__': raise SystemExit(main())
