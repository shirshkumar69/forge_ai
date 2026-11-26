"""Build Harbor-format draft packages from generated, source-bound tasks."""
import argparse
import json
from pathlib import Path
import re
import shutil
import tempfile
import tomllib
from .intake import extract_archive, manifest, git, sha256, write_json
from .discovery import digest
from .harbor_verifier import execute, protected_manifest

REQUIRED={'instruction.md','task.toml','environment/Dockerfile','solution/solve.sh','solution/solution.patch','tests/test.sh','tests/test_feature.py','tests/verifier.py','tests/fail_to_pass.json','tests/pass_to_pass.json','tests/regression_nodes.json','tests/protected_files.json'}

def check(package):
    paths={p.relative_to(package).as_posix() for p in package.rglob('*') if p.is_file()}
    if paths!=REQUIRED: raise ValueError(f'Unexpected or missing files: {paths^REQUIRED}')
    meta=tomllib.loads((package/'task.toml').read_text())['metadata']
    if not re.fullmatch('[0-9a-f]{40}',meta['base_commit']): raise ValueError('Invalid commit')
    for f in ('fail_to_pass','pass_to_pass','regression_nodes'):
        nodes=json.loads((package/'tests'/f'{f}.json').read_text())
        if not nodes or len(nodes)!=len(set(nodes)) or not all(isinstance(n,str) and '::' in n for n in nodes): raise ValueError('Invalid test manifest')
    if not set(json.loads((package/'tests/pass_to_pass.json').read_text())) <= set(json.loads((package/'tests/regression_nodes.json').read_text())): raise ValueError('Regression manifest mismatch')
    if (package/'environment/Dockerfile').read_text().count(meta['base_commit'])!=1: raise ValueError('Commit mismatch')
    return {p:sha256(package/p) for p in sorted(paths)}

def build(repo, drafts, out, commit, allow_drafts=False):
    report=json.loads((drafts/'generation_report.json').read_text()); before=manifest(repo)
    if digest(before)!=report['source_manifest_sha256'] or commit!=report['base_commit_candidate'] or not re.fullmatch('[0-9a-f]{40}',commit or ''): raise ValueError('Source or commit mismatch')
    if out.is_relative_to(repo) or out.exists(): raise ValueError('Output must be new and outside source')
    out.mkdir(parents=True); evidence=out/'evidence'; evidence.mkdir(); packages=out/'tasks'; packages.mkdir()
    reg=execute(repo,repo/'tests',evidence/'base')
    passing=sorted(n for n,s in reg['outcomes'].items() if s=='passed')
    green=reg['exit_code']==0 and not reg['collection_errors'] and bool(passing) and all(s in ('passed','skipped') for s in reg['outcomes'].values())
    verified=(repo/'.git').exists() and git(repo,'rev-parse','HEAD')==commit and git(repo,'remote','get-url','origin').rstrip('/') in ('https://github.com/pallets/click.git','https://github.com/pallets/click','git@github.com:pallets/click.git') and not git(repo,'status','--porcelain','--untracked-files=all')
    if not (green and verified and report.get('baseline_gate_passed')) and not allow_drafts: raise ValueError('No green Git baseline; --allow-drafts only for inspection')
    items=[]
    for task in report['tasks']:
        if not task.get('local_feature_gate') or not task.get('structural_pass'): continue
        ident=task['id']; draft=drafts/ident
        if not re.fullmatch('[0-9a-f]{16}',ident): raise ValueError('Invalid task id')
        pkg=packages/ident; pkg.mkdir(); [(pkg/d).mkdir() for d in ('environment','solution','tests')]
        for src,dst in [('instruction.md','instruction.md'),('solution.patch','solution/solution.patch'),('test_feature.py','tests/test_feature.py')]: shutil.copyfile(draft/src,pkg/dst)
        shutil.copyfile(Path(__file__).with_name('harbor_verifier.py'),pkg/'tests/verifier.py')
        write_json(pkg/'tests/protected_files.json',protected_manifest(repo))
        feat=execute(repo,pkg/'tests/test_feature.py',evidence/ident,True)
        if feat['exit_code']!=1 or feat['collection_errors'] or not feat['nodes'] or any(s!='failed' for s in feat['outcomes'].values()): raise ValueError(f'Feature baseline not all failing: {ident}')
        write_json(pkg/'tests/fail_to_pass.json',sorted(feat['nodes'])); write_json(pkg/'tests/pass_to_pass.json',passing); write_json(pkg/'tests/regression_nodes.json',sorted(reg['nodes']))
        (pkg/'task.toml').write_text(f'''version = "1.0"\n[metadata]\nrepository = "https://github.com/pallets/click"\nbase_commit = "{commit}"\nlicense = "BSD-3-Clause"\nstatus = "draft_unvalidated"\ncategory = "software-engineering"\ntags = ["python", "click", "feature-development"]\n[verifier]\ntimeout_sec = 1200.0\n[agent]\ntimeout_sec = 1200.0\n[environment]\nbuild_timeout_sec = 900.0\ncpus = 2\nmemory_mb = 4096\nstorage_mb = 10240\n''')
        (pkg/'environment/Dockerfile').write_text(f'''FROM python:3.13.5-slim\nRUN apt-get update && apt-get install -y --no-install-recommends git less ca-certificates && rm -rf /var/lib/apt/lists/*\nRUN git clone https://github.com/pallets/click.git /app && git -C /app checkout --detach {commit}\nWORKDIR /app\nRUN python -m pip install --no-cache-dir pytest==9.0.2 flit_core==3.12.0 && python -m pip install --no-build-isolation --no-deps -e .\n''')
        for dest,body in [('solution/solve.sh','#!/bin/bash\nset -euo pipefail\ncd /app\ngit apply --check /solution/solution.patch\ngit apply /solution/solution.patch\n'),('tests/test.sh','#!/bin/bash\nset -euo pipefail\nexec python /tests/verifier.py --repo /app --tests /tests --out /logs/verifier\n')]:
            p=pkg/dest; p.write_text(body,encoding='utf-8',newline='\n'); p.chmod(0o755)
        items.append({'id':ident,'feature_tests':len(feat['nodes']),'files':check(pkg)})
    if manifest(repo)!=before: raise RuntimeError('Source changed')
    result={'status':'DRAFTS_NOT_HARBOR_VALIDATED','base_commit_candidate':commit,'git_checkout_verified_locally':bool(verified),'regression_green':green,'regression_nodes':len(reg['nodes']),'observed_passing_regression_nodes':len(passing),'regression_failed':sum(s=='failed' for s in reg['outcomes'].values()),'source_unchanged':True,'harbor_validated':False,'upstream_novelty_verified':False,'tasks':items}
    write_json(out/'package_report.json',result); return result

def main():
    p=argparse.ArgumentParser(description=__doc__); g=p.add_mutually_exclusive_group(required=True); g.add_argument('--repo',type=Path); g.add_argument('--archive',type=Path); p.add_argument('--drafts',type=Path,required=True); p.add_argument('--out',type=Path,required=True); p.add_argument('--allow-drafts',action='store_true'); a=p.parse_args()
    if a.repo: r=build(a.repo.resolve(),a.drafts.resolve(),a.out.resolve(),git(a.repo,'rev-parse','HEAD'),a.allow_drafts)
    else:
        with tempfile.TemporaryDirectory() as td:
            repo,commit=extract_archive(a.archive,Path(td)); r=build(repo,a.drafts.resolve(),a.out.resolve(),commit,a.allow_drafts)
    print(json.dumps({k:v for k,v in r.items() if k!='tasks'},indent=2))
if __name__=='__main__': main()
