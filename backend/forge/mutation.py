"""Bounded AST mutation analysis of trusted Click feature patches (local, not Harbor)."""
import argparse
import ast
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from .intake import extract_archive, manifest, sha256, write_json
from .discovery import digest
from .packaging import check
from .harbor_verifier import Recorder, protected_manifest


def candidates(before, after, limit):
    """Generate single-expression mutations on added/replaced lines only."""
    old, new = before.splitlines(), after.splitlines()
    changed = {i+1 for tag, _, _, j, k in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes() if tag != 'equal' for i in range(j,k)}
    raw = after.encode('utf-8'); lines = raw.splitlines(keepends=True); offsets = [0]
    for line in lines: offsets.append(offsets[-1]+len(line))
    def span(n): return offsets[n.lineno-1]+n.col_offset, offsets[n.end_lineno-1]+n.end_col_offset
    def source(n):
        a,b=span(n); return raw[a:b].decode('utf-8')
    groups=defaultdict(list); seen=set()
    def add(n, operator, replacement):
        a,b=span(n); orig=source(n)
        if orig==replacement or not changed.intersection(range(n.lineno,n.end_lineno+1)): return
        data=raw[:a]+replacement.encode()+raw[b:]
        if data in seen: return
        try: compile(data,'mutant.py','exec')
        except (SyntaxError,ValueError): return
        seen.add(data); groups[operator].append({'operator':operator,'line':n.lineno,'column':n.col_offset,'original':orig,'replacement':replacement,'source':data.decode('utf-8')})
    swaps={ast.Eq:'!=',ast.NotEq:'==',ast.Lt:'<=',ast.LtE:'<',ast.Gt:'>=',ast.GtE:'>',ast.Is:'is not',ast.IsNot:'is',ast.In:'not in',ast.NotIn:'in'}
    for n in ast.walk(ast.parse(after)):
        if not isinstance(n,ast.expr) or not hasattr(n,'lineno') or n.lineno not in changed: continue
        if isinstance(n,ast.Compare) and len(n.ops)==1 and type(n.ops[0]) in swaps:
            add(n,'comparison',f'({source(n.left)} {swaps[type(n.ops[0])]} {source(n.comparators[0])})')
        if isinstance(n,ast.BoolOp):
            join=' or ' if isinstance(n.op,ast.And) else ' and '
            add(n,'boolean_connector','('+join.join('('+source(v)+')' for v in n.values)+')')
            for v in n.values: add(n,'drop_boolean_operand','('+source(v)+')')
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.Not): add(n,'remove_not','('+source(n.operand)+')')
        if isinstance(n,ast.IfExp):
            add(n,'force_branch','('+source(n.body)+')'); add(n,'force_branch','('+source(n.orelse)+')')
        if isinstance(n,ast.Constant) and type(n.value) is int: add(n,'integer_boundary',str(n.value+1))
        if isinstance(n,ast.Constant) and type(n.value) is bool: add(n,'boolean_literal',str(not n.value))
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr in {'strip','lower','upper','replace','get'}:
            if n.func.attr=='get' and len(n.args)==2: add(n,'discard_lookup','('+source(n.args[1])+')')
            elif n.func.attr in {'strip','lower','upper','replace'}: add(n,'discard_transform','('+source(n.func.value)+')')
        if isinstance(n,ast.Subscript) and isinstance(n.slice,ast.Slice) and n.slice.upper is not None:
            add(n.slice.upper,'slice_boundary','('+source(n.slice.upper)+' + 1)')
    # Balance operator families before taking more mutations of any one kind.
    result=[]
    while groups and len(result)<limit:
        for op in list(sorted(groups)):
            result.append(groups[op].pop(0))
            if not groups[op]: del groups[op]
            if len(result)>=limit: break
    return result


def classify(record, expected):
    if not record or record.get('exit_code') not in (0,1) or record.get('collection_errors'): return 'invalid'
    nodes=record.get('nodes',[]); phases=record.get('phases',{})
    if len(nodes)!=len(expected) or set(nodes)!=set(expected) or set(phases)!=set(expected): return 'invalid'
    if any(p.get('setup')!='passed' or p.get('teardown')!='passed' or p.get('call') not in ('passed','failed') for p in phases.values()): return 'invalid'
    failed=any(p['call']=='failed' for p in phases.values())
    if record['exit_code'] != int(failed): return 'invalid'
    return 'killed' if failed else 'survived'


def worker(record, target):
    import pytest
    rec=Recorder(); code=pytest.main(['-q','--tb=short','-p','no:cacheprovider','-o','addopts=','--rootdir',str(target.parent),str(target)],plugins=[rec])
    data=rec.results(code); data['phases']=rec.reports; write_json(record,data)
    return 0


def run(repo,target,out,timeout):
    out.mkdir(parents=True,exist_ok=False); env=os.environ.copy()
    for k in ('PYTEST_ADDOPTS','PYTEST_PLUGINS','PYTHONHOME'): env.pop(k,None)
    env.update(PYTHONPATH=os.pathsep.join([str(repo/'src'),str(Path(__file__).resolve().parents[1])]),PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',PYTHONDONTWRITEBYTECODE='1')
    record=out/'result.json'; start=time.monotonic()
    try:
        with (out/'pytest.log').open('w') as log:
            proc=subprocess.run([sys.executable,'-m','forge.mutation','_worker',str(record),str(target)],cwd=repo,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=timeout)
        data=json.loads(record.read_text()) if proc.returncode==0 and record.is_file() else None
        error=None if data is not None else 'worker failure'
    except (subprocess.TimeoutExpired,OSError,ValueError) as exc: data=None; error=type(exc).__name__
    return data,round(time.monotonic()-start,3),error


def analyze(repo, packages, out, limit=12,jobs=3,timeout=30,commit=None):
    if not 1<=limit<=100 or not 1<=jobs<=8 or timeout<=0: raise ValueError('invalid mutation limits')
    if out.exists() or out.is_relative_to(repo) or out.is_relative_to(packages): raise ValueError('output must be new and outside inputs')
    before=manifest(repo); package_report=json.loads((packages.parent/'package_report.json').read_text()); fingerprints={x['id']:x['files'] for x in package_report['tasks']}
    if not fingerprints or set(fingerprints)!={p.name for p in packages.iterdir()}: raise ValueError('package list mismatch')
    if commit!=package_report['base_commit_candidate']: raise ValueError('base commit mismatch')
    out.mkdir(parents=True); reports=[]
    for pkg in sorted(packages.iterdir()):
        if check(pkg)!=fingerprints[pkg.name]: raise ValueError('package hash mismatch')
        if protected_manifest(repo)!=json.loads((pkg/'tests/protected_files.json').read_text()): raise ValueError('protected baseline mismatch')
        expected=json.loads((pkg/'tests/fail_to_pass.json').read_text()); dest=out/pkg.name; dest.mkdir()
        with tempfile.TemporaryDirectory(prefix='forge-mutation-') as tmp:
            oracle=Path(tmp)/'oracle'; shutil.copytree(repo,oracle,ignore=shutil.ignore_patterns('.git','__pycache__','.pytest_cache','.venv'))
            if manifest(oracle)!=before: raise ValueError('source copy mismatch')
            subprocess.run(['git','apply','--check',str(pkg/'solution/solution.patch')],cwd=oracle,check=True,capture_output=True)
            subprocess.run(['git','apply',str(pkg/'solution/solution.patch')],cwd=oracle,check=True,capture_output=True)
            patched=manifest(oracle); paths=[p for p in sorted(set(before)|set(patched)) if before.get(p)!=patched.get(p)]
            if not paths or any(not p.startswith('src/click/') or not p.endswith('.py') or p not in before or p not in patched for p in paths): raise ValueError('unexpected patch scope')
            target=pkg/'tests/test_feature.py'; control,seconds,error=run(oracle,target,dest/'control',timeout)
            control_status=classify(control,expected)
            result={'task':pkg.name,'title':(pkg/'instruction.md').read_text().splitlines()[0].lstrip('# '),'control':control_status,'control_seconds':seconds,'control_error':error,'mutants':[]}
            if control_status=='survived':
                queue=[]
                for p in paths:
                    old=(repo/p).read_text(); new=(oracle/p).read_text()
                    for m in candidates(old,new,limit): queue.append((p,new,m))
                def evaluate(item):
                    i,(p,new,m)=item; ident=f'm{i:03d}'; folder=dest/ident
                    with tempfile.TemporaryDirectory(prefix='forge-mutant-') as td:
                        work=Path(td)/'repo'; shutil.copytree(oracle,work,ignore=shutil.ignore_patterns('__pycache__','.pytest_cache'))
                        (work/p).write_text(m['source'],encoding='utf-8'); data,elapsed,err=run(work,target,folder,timeout)
                        status=classify(data,expected); diff=''.join(difflib.unified_diff(new.splitlines(True),m['source'].splitlines(True),fromfile='a/'+p,tofile='b/'+p))
                        (folder/'mutation.patch').write_text(diff,encoding='utf-8',newline='\n')
                        return {**{k:v for k,v in m.items() if k!='source'},'id':ident,'path':p,'status':status,'seconds':elapsed,'error':err,'failed_tests':sorted(n for n,v in (data or {}).get('phases',{}).items() if v.get('call')=='failed'),'patch_sha256':sha256(folder/'mutation.patch'),'result_sha256':sha256(folder/'result.json') if (folder/'result.json').exists() else None,'log_sha256':sha256(folder/'pytest.log')}
                with ThreadPoolExecutor(max_workers=jobs) as pool: result['mutants']=list(pool.map(evaluate,enumerate(queue[:limit],1)))
            if manifest(oracle)!=patched: raise RuntimeError('oracle source changed')
        counts={s:sum(m['status']==s for m in result['mutants']) for s in ('killed','survived','invalid')}; valid=counts['killed']+counts['survived']; result.update(counts,generated=len(result['mutants']),mutation_score=counts['killed']/valid if valid else None)
        write_json(dest/'summary.json',result); reports.append(result); print(result['title'],counts,flush=True)
    if manifest(repo)!=before or any(check(packages/k)!=v for k,v in fingerprints.items()): raise RuntimeError('input changed')
    counts={s:sum(r[s] for r in reports) for s in ('killed','survived','invalid','generated')}; valid=counts['killed']+counts['survived']
    result={'status':'LOCAL_MUTATION_EVIDENCE_ONLY','source_manifest_sha256':digest(before),'inputs_unchanged':True,'official_harbor':False,'scope':'feature tests only; trusted local execution, not a sandbox','max_mutants_per_task':limit,**counts,'mutation_score':counts['killed']/valid if valid else None,'tasks':reports,'limitations':['Survivors may be equivalent or reveal missing coverage; not adjudicated.','Invalid mutants excluded from score, reported separately.','No regression or Harbor execution in mutation runs.']}
    write_json(out/'mutation_report.json',result); return result


def main():
    if len(sys.argv)>1 and sys.argv[1]=='_worker': return worker(Path(sys.argv[2]),Path(sys.argv[3]))
    p=argparse.ArgumentParser(description=__doc__); g=p.add_mutually_exclusive_group(required=True); g.add_argument('--archive',type=Path); g.add_argument('--repo',type=Path); p.add_argument('--packages',type=Path,required=True); p.add_argument('--out',type=Path,required=True); p.add_argument('--limit',type=int,default=12); p.add_argument('--jobs',type=int,default=3); p.add_argument('--timeout',type=float,default=30); a=p.parse_args()
    def go(repo,commit): return analyze(repo,a.packages.resolve(),a.out.resolve(),a.limit,a.jobs,a.timeout,commit)
    if a.repo:
        from .intake import git
        if git(a.repo,'status','--porcelain','--untracked-files=all'): raise ValueError('dirty repository')
        report=go(a.repo.resolve(),git(a.repo,'rev-parse','HEAD'))
    else:
        with tempfile.TemporaryDirectory() as td: repo,commit=extract_archive(a.archive,Path(td)); report=go(repo,commit)
    print(json.dumps({k:v for k,v in report.items() if k!='tasks'},indent=2)); return 0 if all(t['control']=='survived' and t['generated'] and not t['invalid'] for t in report['tasks']) else 2

if __name__=='__main__': raise SystemExit(main())
