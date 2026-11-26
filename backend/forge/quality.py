"""Rank evidence-backed drafts, with hard gates separate from heuristic quality."""
import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import shutil
import tempfile
from .discovery import digest, local_hits
from .intake import extract_archive, git, manifest, sha256, write_json
from .mutation import classify, run
from .packaging import check
from .repair import apply, all_fail
from .validation import inspect_trial

WEIGHTS = {'novelty_proxy':15,'clarity_proxy':15,'scope_proxy':10,
           'test_breadth_proxy':15,'mutation_resistance':25,'diversity':10,'evidence_integrity':10}

def load(p):
    return json.loads(p.read_text(encoding='utf-8'))

def unique_index(records, key):
    result = {r[key]:r for r in records}
    if len(result)!=len(records): raise ValueError('duplicate evidence identities')
    return result

def score(parts):
    if set(parts)!=set(WEIGHTS) or any(type(v) not in (int,float) or not 0<=v<=1 for v in parts.values()):
        raise ValueError('invalid quality dimensions')
    return round(sum(WEIGHTS[k]*parts[k] for k in WEIGHTS),2)

def select(rows, limit=5, eligible=False):
    """Greedy diversity-aware ranking; never fills vacancies with rejected tasks."""
    if not 1<=limit<=5: raise ValueError('limit must be 1–5')
    pool=[r for r in rows if r['local_gate'] and (not eligible or all(r['mandatory_gates'].values()))]
    seen_family=set(); seen_path=set(); chosen=[]
    while pool and len(chosen)<limit:
        def ranked(r):
            d=.5*int(r['family'] not in seen_family)+.5*int(r['path'] not in seen_path)
            parts={**r['components'],'diversity':d}
            return score(parts),parts
        best=min(pool,key=lambda r:(-ranked(r)[0],r['id']))
        value,parts=ranked(best)
        chosen.append({'id':best['id'],'title':best['title'],'score':value,'components':parts,'rank':len(chosen)+1})
        seen_family.add(best['family']); seen_path.add(best['path']); pool.remove(best)
    return chosen

def mutation_evidence(root, record, expected):
    """Recalculate mutant outcomes from recorded test phases and check all hashes."""
    folder=root/record['task']; control=load(folder/'control/result.json')
    if classify(control,expected)!='survived' or record['control']!='survived': raise ValueError('invalid mutation control')
    counts={'killed':0,'survived':0,'invalid':0}
    mutants=unique_index(record['mutants'],'id'); hashes=set()
    for ident,m in mutants.items():
        if not re.fullmatch(r'm\d{3}',ident): raise ValueError('invalid mutant id')
        dest=folder/ident
        for filename,field in [('mutation.patch','patch_sha256'),('pytest.log','log_sha256'),('result.json','result_sha256')]:
            p=dest/filename
            if (sha256(p) if p.is_file() else None)!=m[field]: raise ValueError('mutation evidence hash mismatch')
        if m['patch_sha256'] in hashes: raise ValueError('duplicate mutation patch')
        hashes.add(m['patch_sha256'])
        result=load(dest/'result.json') if (dest/'result.json').is_file() else None
        actual=classify(result,expected)
        if actual!=m['status']: raise ValueError('mutation status mismatch')
        counts[actual]+=1
    n=sum(counts.values()); valid=counts['killed']+counts['survived']; rate=counts['killed']/valid if valid else None
    if n!=record['generated'] or any(counts[k]!=record[k] for k in counts) or rate!=record['mutation_score']:
        raise ValueError('mutation aggregate mismatch')
    return {**counts,'generated':n,'mutation_score':rate}

def official_matrix(validation, pkg, fingerprints):
    if validation is None: return False
    try:
        report=load(validation/'validation_report.json')
        task=unique_index(report['tasks'],'id')[pkg.name]
        if not (report['evidence_type']=='official_harbor_controller' and report['preflight']['ready'] is True and task['status']=='MATRIX_PASS' and task['package_unchanged'] is True and task['matches_packaging_report'] is True and task['package_sha256']==fingerprints): return False
        for agent in ('nop','oracle'):
            observed=inspect_trial(validation/pkg.name/agent,pkg,agent)
            prior=task['runs'][agent]
            if observed['status']!='PASS' or prior['status']!='PASS' or observed['evidence_sha256']!=prior['evidence_sha256'] or prior['reward']!=observed['reward']: return False
        return True
    except (OSError,ValueError,KeyError,TypeError,AttributeError): return False

def evaluate(repo, commit, packages, discovery, generation, mutation, out, validation=None, jobs=4):
    inputs=[repo,packages,discovery,generation,mutation]+([validation] if validation else [])
    if out.exists() or any(out.is_relative_to(p) or p.is_relative_to(out) for p in inputs): raise ValueError('output must be new and separate')
    if not 1<=jobs<=5: raise ValueError('jobs must be 1–5')
    source=manifest(repo); gen=load(generation/'generation_report.json'); pack=load(packages.parent/'package_report.json'); mut=load(mutation/'mutation_report.json')
    if not (commit==gen['base_commit_candidate']==pack['base_commit_candidate'] and digest(source)==gen['source_manifest_sha256']==mut['source_manifest_sha256'] and mut['inputs_unchanged'] is True): raise ValueError('source provenance mismatch')
    # Candidate records may include more than the packaged subset.
    candidates=unique_index(load(discovery/'selected.json'),'id'); generated=unique_index(gen['tasks'],'id'); packed=unique_index(pack['tasks'],'id'); mutations=unique_index(mut['tasks'],'task')
    if set(packed)!={p.name for p in packages.iterdir()} or not set(packed)<=set(candidates)&set(generated) or set(packed)!=set(mutations): raise ValueError('task membership mismatch')
    out.mkdir(parents=True); rows=[]
    def one(ident):
        p=packages/ident; c=candidates[ident]; g=generated[ident]; item=packed[ident]; m=mutations[ident]
        if not re.fullmatch('[0-9a-f]{16}',ident) or any(f.is_symlink() for f in p.rglob('*')): raise ValueError('invalid package')
        hashes=check(p)
        if hashes!=item['files']: raise ValueError('package fingerprint mismatch')
        for f in ('instruction.md','solution.patch'):
            target=p/('solution/solution.patch' if f=='solution.patch' else f)
            if sha256(target)!=sha256(generation/ident/f): raise ValueError('contract or solution changed')
        expected=load(p/'tests/fail_to_pass.json')
        if len(expected)!=item['feature_tests']: raise ValueError('feature count mismatch')
        source_path=c['evidence']['path']
        if source_path not in source or sha256(repo/source_path)!=c['evidence']['file_sha256'] or g['changed_paths']!=[source_path]: raise ValueError('anchor mismatch')
        local_novel=not local_hits(repo,c['identifier'])
        summary=mutation_evidence(mutation,m,expected)
        # Re-execute current package tests on fresh source and oracle, not just old counts.
        dest=out/'execution'/ident
        base,_,_=run(repo,p/'tests/test_feature.py',dest/'baseline',60)
        with tempfile.TemporaryDirectory(prefix='forge-quality-') as td:
            oracle=Path(td)/'repo'; shutil.copytree(repo,oracle,ignore=shutil.ignore_patterns('.git','__pycache__','.pytest_cache','.venv'))
            if manifest(oracle)!=source: raise ValueError('oracle source mismatch')
            apply(oracle,p/'solution/solution.patch')
            good,_,_=run(oracle,p/'tests/test_feature.py',dest/'oracle',60)
        local_gate=bool(all_fail(base,expected) and classify(good,expected)=='survived' and summary['generated'] and not summary['invalid'] and local_novel and g['structural_pass'])
        instr=(p/'instruction.md').read_text(); patch=(p/'solution/solution.patch').read_text(); tests=(p/'tests/test_feature.py').read_text()
        funcs=[n for n in ast.parse(tests).body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')]
        requirements=instr.partition('## Requirements')[2].partition('## Constraints')[0]
        rules=[line for line in requirements.splitlines() if line.startswith('- ')]
        clarity=sum([bool(rules),len(rules)>=3,'## Constraints' in instr,'default' in instr.lower(),bool(re.search(r'error|reject|invalid|raise',instr,re.I))])/5
        changed=sum(line.startswith(('+','-')) and not line.startswith(('+++','---')) for line in patch.splitlines())
        scope=1.0 if 10<=changed<=150 else .5 if 1<=changed<=300 else 0.0
        breadth=(min(len(expected)/12,1)+min(len(funcs)/5,1))/2
        components={'novelty_proxy':float(local_novel),'clarity_proxy':clarity,'scope_proxy':scope,'test_breadth_proxy':breadth,'mutation_resistance':summary['killed']/summary['generated'] if summary['generated'] else 0,'diversity':1.0,'evidence_integrity':float(local_gate)}
        gates={'local_feature_and_integrity':local_gate,'green_git_baseline':bool(pack.get('git_checkout_verified_locally') is True and pack.get('regression_green') is True and pack.get('regression_failed')==0 and pack.get('source_unchanged') is True and gen.get('baseline_gate_passed') is True),'official_harbor_matrix':official_matrix(validation,p,hashes),'independent_upstream_provenance':False,'semantic_upstream_novelty':False,'generalized_generation_verified':False}
        return {'id':ident,'title':c['title'],'family':c['family'],'path':source_path,'components':components,'local_gate':local_gate,'mandatory_gates':gates,'blocked_by':[k for k,v in gates.items() if not v],'feature_tests':len(expected),'test_functions':len(funcs),'changed_lines':changed,'mutation':summary,'package_sha256':hashes,'fresh_feature_baseline_all_fail':all_fail(base,expected),'fresh_feature_oracle_all_pass':classify(good,expected)=='survived','local_execution_sha256':{str(f.relative_to(out)):sha256(f) for f in sorted(dest.rglob('*')) if f.is_file()}}
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        rows=list(pool.map(one,sorted(packed)))
    if manifest(repo)!=source or any(check(packages/r['id'])!=r['package_sha256'] for r in rows): raise RuntimeError('inputs changed')
    ranked=select(rows); final=select(rows,eligible=True)
    result={'status':'LOCAL_RANKING_ONLY' if not final else 'ELIGIBLE_RANKING','weights':WEIGHTS,'base_commit_candidate':commit,'source_manifest_sha256':digest(source),'candidate_count':len(rows),'local_shortlist':ranked,'submission_selection':final,'submission_ready':len(final)==5,'tasks':rows,'limitations':['Weights and proxies are internal heuristics, not official judging criteria or measured code coverage.','Only packaged candidates ranked; no comparison against ungenerated candidates.','Mutation evidence is local and bounded; archived hashes are consistency checks, not signed attestations.','Independent provenance, semantic novelty and generalized generation verification are intentionally fail-closed until implemented.']}
    write_json(out/'quality_report.json',result); return result

def main():
    p=argparse.ArgumentParser(description=__doc__); g=p.add_mutually_exclusive_group(required=True); g.add_argument('--archive',type=Path); g.add_argument('--repo',type=Path)
    for name in ('packages','discovery','generation','mutation','out'): p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--validation',type=Path); p.add_argument('--jobs',type=int,default=4); a=p.parse_args()
    def go(repo,commit): return evaluate(repo,commit,*(getattr(a,n).resolve() for n in ('packages','discovery','generation','mutation','out')),a.validation.resolve() if a.validation else None,a.jobs)
    if a.repo:
        if git(a.repo,'status','--porcelain','--untracked-files=all'): raise ValueError('dirty repository')
        r=go(a.repo.resolve(),git(a.repo,'rev-parse','HEAD'))
    else:
        with tempfile.TemporaryDirectory() as td: repo,commit=extract_archive(a.archive,Path(td)); r=go(repo,commit)
    print(json.dumps({k:r[k] for k in ('status','candidate_count','local_shortlist','submission_selection','submission_ready')},indent=2)); return 0 if r['status']=='LOCAL_RANKING_ONLY' or r['submission_ready'] else 2
if __name__=='__main__': raise SystemExit(main())
