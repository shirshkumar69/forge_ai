"""Compare all default upstream tests before and after each generated patch."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from .intake import extract_archive, manifest, write_json
from .discovery import digest
from .generation import run_tests

def compare(repo, tasks, out, jobs=2):
    source=manifest(repo); report=json.loads((tasks/'generation_report.json').read_text())
    if digest(source)!=report['source_manifest_sha256']: raise ValueError('Source fingerprint mismatch')
    out.mkdir(parents=True,exist_ok=False)
    items=[('base',None)]+[(t['id'],tasks/t['id']/'solution.patch') for t in report['tasks'] if t['status']=='DRAFT_ONLY']
    def run(item):
        name,patch=item; target=out/name; target.mkdir()
        with tempfile.TemporaryDirectory(prefix='forge-regression-') as td:
            work=Path(td)/'repo'; shutil.copytree(repo,work,ignore=shutil.ignore_patterns('.git','__pycache__','.pytest_cache','.venv'))
            if manifest(work)!=source: raise ValueError('Copy mismatch')
            if patch: subprocess.run(['git','apply',str(patch)],cwd=work,check=True,capture_output=True)
            return name,run_tests(work,work/'tests',target,'regression',True)
    with ThreadPoolExecutor(max_workers=jobs) as pool: records=dict(pool.map(run,items))
    base=records.pop('base')
    def signature(r): return ([r.get(k) for k in ('total','passed','failed','errors','skipped_or_xfailed','exit_code')],sorted((v['class'],v['name']) for v in r.get('failure_cases',[])))
    results={k:{'report':v,'same_outcome_as_baseline':bool(v.get('total',0)>0 and signature(v)==signature(base)),'green':v.get('exit_code')==0} for k,v in records.items()}
    result={'default_suite_only':True,'baseline':base,'tasks':results,'original_unchanged':manifest(repo)==source,'harbor_validated':False,'note':'Matching a failing baseline is not a passing regression gate.'}
    write_json(out/'regression_report.json',result)
    print(json.dumps({k:{'same':v['same_outcome_as_baseline'],'passed':v['report'].get('passed'),'failed':v['report'].get('failed')} for k,v in results.items()},indent=2))

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--archive',type=Path,required=True); p.add_argument('--tasks',type=Path,required=True); p.add_argument('--out',type=Path,required=True); p.add_argument('--jobs',type=int,default=2); a=p.parse_args()
    with tempfile.TemporaryDirectory(prefix='forge-source-') as td:
        repo,_=extract_archive(a.archive,Path(td)); compare(repo,a.tasks.resolve(),a.out.resolve(),a.jobs)
if __name__=='__main__': main()
