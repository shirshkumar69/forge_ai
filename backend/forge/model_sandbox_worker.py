"""Trusted entrypoint for the model sandbox image; not a host command."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from harbor_verifier import execute
from intake import manifest


def main():
    mode=sys.argv[1]
    if mode not in ('baseline','nop','oracle','mutant'): raise ValueError('Invalid mode')
    source=Path('/input'); draft=Path('/draft'); base=manifest(source); results={}; integrity=True
    # Separate fresh repository for regression and feature runs.
    for phase in (('regression',) if mode=='baseline' else ('feature',) if mode=='mutant' else ('regression','feature')):
        work=Path('/work')/phase; work.mkdir(); repo=work/'repo'; shutil.copytree(source,repo)
        if mode in ('oracle','mutant'):
            subprocess.run(['git','apply','--check',str(draft/'solution.patch')],cwd=repo,check=True,capture_output=True)
            subprocess.run(['git','apply',str(draft/'solution.patch')],cwd=repo,check=True,capture_output=True)
        patched=manifest(repo)
        changes={p for p in set(base)|set(patched) if base.get(p)!=patched.get(p)}
        if mode in ('baseline','nop') and changes or mode in ('oracle','mutant') and (not changes or any(not p.startswith('src/click/') or p not in base or p not in patched for p in changes)):
            raise ValueError('Unexpected changed files')
        target=repo/'tests' if phase=='regression' else draft/'test_feature.py'
        results[phase]=execute(repo,target,work/'evidence',phase=='feature')
        integrity=integrity and manifest(repo)==patched
        log=work/'evidence'/f'{phase}.log'
        results[phase+'_log']=log.read_text(errors='replace')[-40000:]
    results['integrity']=integrity and manifest(source)==base
    print(json.dumps(results))
if __name__=='__main__': main()
