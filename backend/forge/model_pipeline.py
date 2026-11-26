"""Model-first workflow. Generated code is executed only by an explicit sandbox runner.
Official Harbor is an explicit separate opt-in on a disposable trusted-review workstation.
"""
import argparse, ast, difflib, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from . import model_factory as mf
from .intake import extract_archive, git, manifest, write_json, sha256
from .mutation import candidates, classify
from .packaging import check
from .model_agents import request
from .discovery import digest


def load(path): return json.loads(path.read_text(encoding='utf-8'))

def mutant_patches(repo, folder, limit):
    """Apply as data to a temporary source copy; never import or execute generated Python."""
    patch=(folder/'solution.patch').read_text(); tests=(folder/'test_feature.py').read_text()
    paths=mf.static_check(repo,{'tests':tests,'patch':patch})
    with tempfile.TemporaryDirectory() as td:
        work=Path(td)
        if any(p.is_symlink() for p in (repo/'src').rglob('*')): raise ValueError('Symlink source')
        shutil.copytree(repo/'src',work/'src')
        patchfile=work/'input.patch'; patchfile.write_text(patch)
        subprocess.run(['git','apply','--check',str(patchfile)],cwd=work,check=True,capture_output=True)
        subprocess.run(['git','apply',str(patchfile)],cwd=work,check=True,capture_output=True)
        old={p:(repo/p).read_text() for p in paths}; new={p:(work/p).read_text() for p in paths}
        queue=[]
        for p in paths:
            for m in candidates(old[p],new[p],limit): queue.append((p,m))
        for i,(path,m) in enumerate(queue[:limit]):
            parts=[]
            for p in paths:
                text=m['source'] if p==path else new[p]
                diff=''.join(difflib.unified_diff(old[p].splitlines(True),text.splitlines(True),fromfile='a/'+p,tofile='b/'+p))
                if diff: parts.append(f'diff --git a/{p} b/{p}\n'+diff)
            yield {'id':f'm{i+1:03d}','path':path,'operator':m['operator'],'patch':''.join(parts)}


def sample(repo,folder,mutants,runner,expected,phase):
    dest=folder/phase; dest.mkdir(); rows=[]
    for m in mutants:
        d=dest/m['id']; d.mkdir(); shutil.copyfile(folder/'test_feature.py',d/'test_feature.py'); (d/'solution.patch').write_text(m['patch'],encoding='utf-8',newline='\n')
        result=None; error=None
        try:
            mf.static_check(repo,{'tests':(d/'test_feature.py').read_text(),'patch':m['patch']})
            result=runner(repo,d,'mutant'); write_json(d/'result.json',result)
            status=classify(result.get('feature'),expected) if result.get('integrity') is True else 'invalid'
        except (ValueError,OSError,RuntimeError,subprocess.SubprocessError,SyntaxError,KeyError,TypeError) as e:
            status='invalid'; error=type(e).__name__
        rows.append({'id':m['id'],'operator':m['operator'],'path':m['path'],'status':status,'error':error,'patch_sha256':sha256(d/'solution.patch'),'result_sha256':sha256(d/'result.json') if result is not None and (d/'result.json').exists() else None})
    counts={k:sum(r['status']==k for r in rows) for k in ('killed','survived','invalid')}; valid=counts['killed']+counts['survived']
    report={**counts,'generated':len(rows),'mutation_score':counts['killed']/valid if valid else None,'mutants':rows}; write_json(dest/'summary.json',report); return report


def append_only(original,extra):
    if not isinstance(extra,str) or not extra.strip() or len(extra)>20000: raise ValueError('Invalid added tests')
    tree=ast.parse(extra); old=ast.parse(original); names={n.name for n in ast.walk(old) if isinstance(n,(ast.FunctionDef,ast.ClassDef,ast.AsyncFunctionDef))}
    if not tree.body or any(not isinstance(n,ast.FunctionDef) or not n.name.startswith('test_') or n.name in names or n.decorator_list for n in tree.body): raise ValueError('Only fresh undecorated test functions allowed')
    if len({n.name for n in tree.body})!=len(tree.body): raise ValueError('Duplicate new test')
    return original+'\n\n'+extra+'\n'


def enhance(repo,folder,c,n,o,budget,runner,limit=6,repair=True):
    if any(classify(x['feature'],x['feature']['nodes'])!=status for x,status in ((n,'killed'),(o,'survived'))): raise ValueError('Missing or invalid feature call-phase evidence')
    mutants=list(mutant_patches(repo,folder,limit)); expected=n['feature']['nodes']; before=sample(repo,folder,mutants,runner,expected,'mutation_before'); after=before; accepted=False; reason='No surviving mutant or repair disabled/budget exhausted'
    survivors=[x for x in before['mutants'] if x['status']=='survived']
    details={m['id']:m for m in mutants}
    if repair and survivors and budget.used<budget.limit:
        original=(folder/'test_feature.py').read_text(); extra_dir=folder/'repair_trial'; extra_dir.mkdir()
        try:
            response,_=budget('test_repair','Add only fresh pytest test functions to cover documented behavior missed by existing tests. Return {"extra_tests":"Python functions"}. No changes to original tests or implementation. Do not enforce implementation details.',{'instruction':(folder/'instruction.md').read_text(),'existing_tests':original,'surviving_mutations':[{**m,'mutation_patch':details[m['id']]['patch'][:18000]} for m in survivors]})
            added=append_only(original,response.get('extra_tests')); patch=(folder/'solution.patch').read_text(); mf.static_check(repo,{'tests':added,'patch':patch}); (extra_dir/'test_feature.py').write_text(added); shutil.copyfile(folder/'solution.patch',extra_dir/'solution.patch')
            nn=runner(repo,extra_dir,'nop'); oo=runner(repo,extra_dir,'oracle'); write_json(extra_dir/'nop.json',nn); write_json(extra_dir/'oracle.json',oo)
            newnodes=nn['feature']['nodes']
            if not mf.gate(nn,oo) or not set(expected)<set(newnodes) or classify(nn['feature'],newnodes)!='killed' or classify(oo['feature'],newnodes)!='survived': raise ValueError('Repair does not preserve and extend feature gates')
            attempt=sample(repo,extra_dir,mutants,runner,newnodes,'mutation_after')
            prev={r['id']:r['status'] for r in before['mutants']}; now={r['id']:r['status'] for r in attempt['mutants']}
            if any(now[k]!='killed' for k,v in prev.items() if v=='killed') or not any(now[k]=='killed' for k,v in prev.items() if v=='survived') or attempt['invalid']>before['invalid']: raise ValueError('Repair failed identical-mutant improvement gate')
            (folder/'test_feature.py').write_text(added); n,o=nn,oo; after=attempt; accepted=True; reason='Identical-mutant detection improved; full gates passed'
        except (ValueError,OSError,RuntimeError,subprocess.SubprocessError,SyntaxError,KeyError,TypeError,AttributeError) as e: reason=f'Rejected: {type(e).__name__}'
    result={'before':before,'after':after,'accepted_repair':accepted,'reason':reason}; write_json(folder/'enhancement.json',result)
    return n,o,{'mutation':after,'repair_accepted':accepted,'feature_tests':len(n['feature']['nodes'])}


def finalize(out,report):
    """Bind exported packages to actual bytes; rank only sandbox-gated drafts."""
    rows=[]; pack=[]; packages=out/'packages'; tasks=packages/'tasks'; tasks.mkdir(parents=True)
    selected=set(report.get('selected',[]))
    for r in report['tasks']:
        if r['id'] not in selected: continue
        d=out/r['id']; p=d/'HARBOR_DRAFT_NOT_FOR_SUBMISSION'; gated=r['status']=='SANDBOX_GATE_PASSED_NOT_HARBOR'; mutation=r.get('mutation',{}); score=mutation.get('mutation_score') if gated else None
        row={**r,'mutation_score':score,'mandatory_gates':{'sandbox':gated,'official_harbor':False,'upstream_provenance':False,'semantic_novelty':False},'submission_eligible':False}; rows.append(row)
        if p.is_dir() and gated:
            hashes=check(p)
            if hashes!=r.get('package_sha256'): raise ValueError('Package integrity mismatch')
            shutil.copytree(p,tasks/r['id']); pack.append({'id':r['id'],'files':hashes})
    rows.sort(key=lambda x:(x['mutation_score'] is None,-(x['mutation_score'] or 0),x['id']))
    for i,r in enumerate(rows,1): r['rank']=i if r['mutation_score'] is not None else None
    write_json(packages/'package_report.json',{'base_commit_candidate':report.get('base_commit_candidate'),'tasks':pack,'git_checkout_verified_locally':False,'regression_green':False,'source_unchanged':report.get('source_unchanged'),'regression_failed':None,'status':'MODEL_DRAFTS_ONLY'})
    summary={'mode':report['mode'],'status':report['status'],'tasks':rows,'draft_count':len(pack),'reviewed_count':len(rows),'submission_count':0,'submission_ready':False,'model_calls':report['model_calls'],'base_commit_candidate':report['base_commit_candidate'],'source_unchanged':report['source_unchanged'],'candidate_count':report['candidate_count'],'ranking_method':'sampled mutation detection only; unexecuted candidates are unranked','official_harbor':'NOT_RUN'}
    write_json(out/'production_report.json',summary); return summary


def run(repo,out,commit,call=request,runner=None,limit=45,target=5,upstream=None,mutations=6,repair=True,mode='live_api'):
    if not 1<=mutations<=12: raise ValueError('Mutation limit 1–12')
    callback=(lambda repo,folder,c,n,o,b:enhance(repo,folder,c,n,o,b,runner,mutations,repair)) if runner else None
    report=mf.run(repo,out,commit,call=call,runner=runner,limit=limit,target=target,upstream=upstream,mode=mode,enhance=callback)
    return finalize(out,report)


def main():
    p=argparse.ArgumentParser(description=__doc__); g=p.add_mutually_exclusive_group(required=True); g.add_argument('--archive',type=Path); g.add_argument('--repo',type=Path); p.add_argument('--out',type=Path,required=True); p.add_argument('--comparison-repo',type=Path); p.add_argument('--sandbox-image'); p.add_argument('--call-budget',type=int,default=45); p.add_argument('--target',type=int,default=5); p.add_argument('--mutations',type=int,default=6); p.add_argument('--no-repair',action='store_true'); a=p.parse_args()
    if not 6<=a.call_budget<=101 or not 1<=a.target<=5 or not 1<=a.mutations<=12: p.error('Invalid limits')
    if not os.getenv('FORGE_MODEL') or not os.getenv('FORGE_API_KEY'): p.error('Set FORGE_MODEL and FORGE_API_KEY locally')
    runner=None
    if a.sandbox_image:
        subprocess.run(['docker','info'],check=True,stdout=subprocess.DEVNULL); subprocess.run(['docker','image','inspect',a.sandbox_image],check=True,stdout=subprocess.DEVNULL)
        runner=lambda repo,folder,mode:mf.sandbox(a.sandbox_image,repo,folder,mode)
    kw=dict(runner=runner,limit=a.call_budget,target=a.target,upstream=a.comparison_repo.resolve() if a.comparison_repo else None,mutations=a.mutations,repair=not a.no_repair)
    if a.repo:
        repo=a.repo.resolve()
        if git(repo,'remote','get-url','origin').rstrip('/') not in ('https://github.com/pallets/click.git','https://github.com/pallets/click','git@github.com:pallets/click.git') or git(repo,'status','--porcelain','--untracked-files=all'): p.error('Clean official Click checkout required')
        summary=run(repo,a.out.resolve(),git(repo,'rev-parse','HEAD'),**kw)
    else:
        with tempfile.TemporaryDirectory() as td:
            repo,commit=extract_archive(a.archive,Path(td)); summary=run(repo,a.out.resolve(),commit,**kw)
    print(json.dumps(summary,indent=2)); return 0 if summary['reviewed_count']==a.target else 2
if __name__=='__main__': raise SystemExit(main())
