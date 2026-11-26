"""Generate and locally exercise draft tasks. Never claim Harbor rewards."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from .intake import extract_archive, git, manifest, sha256, write_json, parse_junit
from .discovery import digest, index, screen
from .specifications import architect, instruction, CONTRACTS
from .test_engineer import engineer
from .developer import develop, patch
from .reviewer import review

def run_tests(repo, testfile, out, label, regression=False):
    xml=out/(label+'.xml'); log=out/(label+'.log')
    env=os.environ.copy(); env['PYTHONPATH']=str(repo/'src'); env['PYTEST_DISABLE_PLUGIN_AUTOLOAD']='1'; env.pop('PYTEST_ADDOPTS',None)
    cmd=[sys.executable,'-m','pytest','-q','--tb=short','-p','no:cacheprovider']+([] if regression else ['-o','addopts='])+[str(testfile),'--junitxml',str(xml)]
    try:
        result=subprocess.run(cmd,cwd=repo,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=90)
        log.write_text(result.stdout,encoding='utf-8')
        report=parse_junit(xml) if xml.exists() else {}; report['exit_code']=result.returncode
        return report
    except subprocess.TimeoutExpired:
        log.write_text('Timed out after 90 seconds\n'); return {'exit_code':None,'timeout':True}

def generate(repo, discovery, out, execute=False):
    if out.is_relative_to(repo): raise ValueError('Output must be outside repository')
    if out.exists() and any(out.iterdir()): raise ValueError('Output must be empty')
    source=manifest(repo); discovery_report=json.loads((discovery/'discovery_report.json').read_text())
    if discovery_report['source_manifest_sha256']!=digest(source): raise ValueError('Discovery source fingerprint mismatch')
    candidates=json.loads((discovery/'selected.json').read_text()); symbols=index(repo)
    accepted,rejected=screen(repo,symbols,candidates)
    if rejected or [c['id'] for c in accepted]!=[c['id'] for c in candidates]: raise ValueError('Stale or invalid candidate list')
    out.mkdir(parents=True,exist_ok=True); results=[]
    for c in accepted:
        if c['identifier'] not in CONTRACTS:
            results.append({'id':c['id'],'status':'UNSUPPORTED_OFFLINE_OPERATOR'}); continue
        task=out/c['id']; task.mkdir(); spec=architect(c); tests=engineer(spec); original=(repo/spec['path']).read_text(encoding='utf-8'); updated=develop(spec,original); diff=patch(spec['path'],original,updated)
        verdict=review(spec,tests,original,updated,diff)
        (task/'instruction.md').write_text(instruction(spec),encoding='utf-8'); write_json(task/'spec.json',spec)
        (task/'test_feature.py').write_text(tests,encoding='utf-8'); (task/'solution.patch').write_text(diff,encoding='utf-8',newline='\n'); write_json(task/'review.json',verdict)
        result={'id':c['id'],'identifier':c['identifier'],'status':'DRAFT_ONLY','structural_pass':verdict['structural_pass']}
        if execute and verdict['structural_pass']:
            with tempfile.TemporaryDirectory(prefix='forge-v03-') as td:
                work=Path(td)/'repo'; shutil.copytree(repo,work,ignore=shutil.ignore_patterns('.git','__pycache__','.pytest_cache','.venv'))
                if manifest(work)!=source: raise ValueError('Isolated copy differs from base')
                testfile=work/'test_forge_feature.py'; shutil.copyfile(task/'test_feature.py',testfile)
                result['local_nop']=run_tests(work,testfile,task,'local_nop')
                subprocess.run(['git','apply','--check',str(task/'solution.patch')],cwd=work,check=True,capture_output=True)
                subprocess.run(['git','apply',str(task/'solution.patch')],cwd=work,check=True,capture_output=True)
                after=manifest(work); changed=[p for p in sorted(set(source)|set(after)) if source.get(p)!=after.get(p)]
                if changed!=[spec['path']]: raise RuntimeError('Unexpected patch paths')
                result['changed_paths']=changed; result['local_oracle']=run_tests(work,testfile,task,'local_oracle')
                n=result['local_nop']; o=result['local_oracle']; result['local_feature_gate']=bool(n.get('exit_code')==1 and n.get('failed',0)==n.get('total',0)>0 and not n.get('errors') and o.get('exit_code')==0 and o.get('passed',0)==o.get('total',0)==n.get('total',0))
        write_json(task/'result.json',result); results.append(result)
    if manifest(repo)!=source: raise RuntimeError('Original repository changed')
    report={'status':'DRAFTS_NOT_HARBOR_VALIDATED','mode':'deterministic_offline_templates','base_commit_candidate':discovery_report['base_commit_candidate'],'source_manifest_sha256':digest(source),'source_and_existing_tests_unchanged':True,'baseline_gate_passed':discovery_report['baseline_gate_passed'],'upstream_novelty_verified':False,'harbor_validated':False,'tasks':results,'generated':sum(r['status']=='DRAFT_ONLY' for r in results),'local_feature_gates_passed':sum(r.get('local_feature_gate',False) for r in results),'blockers':['No official Git baseline or upstream novelty verification established in bundled evidence.','No full regression run per oracle, Docker isolation or Harbor rewards in this milestone.','Offline operators are authored templates, not independent LLM agents.']}
    write_json(out/'generation_report.json',report); print(json.dumps({k:v for k,v in report.items() if k!='tasks'},indent=2)); return report

def main():
    p=argparse.ArgumentParser(description=__doc__); group=p.add_mutually_exclusive_group(required=True); group.add_argument('--archive',type=Path); group.add_argument('--repo',type=Path); p.add_argument('--discovery',type=Path,required=True); p.add_argument('--out',type=Path,required=True); p.add_argument('--execute-local',action='store_true'); a=p.parse_args()
    if a.repo: generate(a.repo.resolve(),a.discovery.resolve(),a.out.resolve(),a.execute_local)
    else:
        with tempfile.TemporaryDirectory(prefix='forge-source-') as td:
            repo,_=extract_archive(a.archive,Path(td)); generate(repo,a.discovery.resolve(),a.out.resolve(),a.execute_local)
if __name__=='__main__': main()
