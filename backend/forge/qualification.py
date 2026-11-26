"""Qualification handoff: verify live-run receipts, review exact packages, run Harbor,
and audit raw trial evidence. Local receipts are consistency checks, not attestations."""
import argparse
import json
import os
import re
import sys
import tomllib
from pathlib import Path
from . import production as p, validation as v, model_factory as mf
from .intake import sha256, write_json
from .packaging import check
from .harbor_verifier import protected_manifest

ROLES={'architect','test_engineer','developer','reviewer','independent_acceptance_review'}
HEX=re.compile(r'[0-9a-f]{64}')
ID=re.compile(r'[0-9a-f]{16}')

def load(path):
    return json.loads(path.read_text(encoding='utf-8'))

def require(value, reason):
    if not value: raise ValueError(reason)

def safe_tree(root):
    require(root.is_dir() and not root.is_symlink() and not any(x.is_symlink() for x in root.rglob('*')), 'Missing directory or symlink detected')

def hashes(path):
    safe_tree(path); return check(path)

def receipt(work,run,target):
    """Recheck current checkout, image and source, not just a prior success label."""
    repo,commit,iid=p.verify_ready(work)
    safe_tree(run)
    r=load(run/'workstation_launch.json')
    require(r['target']==target and r['base_commit']==commit and r['sandbox_image_id']==iid and r['readiness_sha256']==sha256(work/'readiness.json'),'Run not bound to current preparation')
    for name in ('provider_smoke','production_report','model_audit','model_factory_report'):
        require(r[name+'_sha256']==sha256(run/(name+'.json')), 'Run receipt mismatch: '+name)
    s=load(run/'provider_smoke.json'); model=s['record']['model']
    require(s['status']=='LIVE_RESPONSE_RECEIVED' and s['calls']==1 and s['repository_sent'] is False and s['record']['role']=='connectivity_check' and isinstance(model,str) and bool(model.strip()), 'No live connectivity receipt')
    for field in ('input_sha256','response_sha256'):
        require(HEX.fullmatch(s['record'][field]),'Invalid provider digest')
    a=load(run/'model_audit.json'); f=load(run/'model_factory_report.json'); q=load(run/'production_report.json')
    require(f['mode']==q['mode']=='live_api' and f['source_unchanged'] is q['source_unchanged'] is True and f['base_commit_candidate']==q['base_commit_candidate']==commit and f['target_met'] is True and f['source_manifest_sha256']==load(work/'readiness.json')['source_manifest_sha256'], 'Run not successful/live or wrong source')
    require(1+5*target<=len(a)==f['model_calls']==q['model_calls']<=r['factory_call_budget'], 'Model audit incomplete or over budget')
    require(a[0]['role']=='feature_discovery', 'Missing discovery call')
    for event in a:
        pr=event['provider_record']
        require(pr['model']==model and pr['role']==event['role'] and all(HEX.fullmatch(pr[k]) for k in ('input_sha256','response_sha256')) and all(HEX.fullmatch(event[k]) for k in ('input_digest','output_digest')), 'Invalid model call record')
    for role in ROLES:
        require(sum(e['role']==role for e in a)>=target,'Missing model agent evidence: '+role)
    pkgroot=run/'packages/tasks'; safe_tree(pkgroot)
    ids=f['selected']; require(len(ids)==len(set(ids))==target and all(ID.fullmatch(i) for i in ids), 'Wrong selected task count/ID')
    require(set(x.name for x in pkgroot.iterdir())==set(ids), 'Unexpected exported tasks')
    manifest=load(run/'packages/package_report.json'); declared={x['id']:x['files'] for x in manifest['tasks']}; rows={x['id']:x for x in q['tasks']}; original={x['id']:x for x in f['tasks']}
    require(q['draft_count']==target and set(declared)==set(rows)==set(ids) and len(manifest['tasks'])==len(q['tasks'])==target,'Incomplete export reports')
    base=load(work/'baseline/result.json')['regression']; tasks=[]
    for ident in ids:
        folder=run/ident; pkg=pkgroot/ident; row=rows[ident]; h=hashes(pkg)
        require(h==declared[ident]==row['package_sha256']==original[ident]['package_sha256']==hashes(folder/'HARBOR_DRAFT_NOT_FOR_SUBMISSION'), 'Package mismatch: '+ident)
        require(row['status']==original[ident]['status']=='SANDBOX_GATE_PASSED_NOT_HARBOR', 'Task not sandbox-gated')
        meta=tomllib.loads((pkg/'task.toml').read_text())['metadata']
        require(meta['base_commit']==commit and meta['repository']=='https://github.com/pallets/click' and meta['license']=='BSD-3-Clause','Wrong task metadata')
        n,o=load(folder/'nop.json'),load(folder/'oracle.json')
        require(mf.gate(n,o) and all(p.baseline_green(x) and x['regression']['outcomes']==base['outcomes'] for x in (n,o)), 'Regression baseline mismatch: '+ident)
        require(set(load(pkg/'tests/regression_nodes.json'))==set(base['nodes']) and set(load(pkg/'tests/pass_to_pass.json'))=={k for k,val in base['outcomes'].items() if val=='passed'} and set(load(pkg/'tests/fail_to_pass.json'))==set(n['feature']['nodes']), 'Test manifest mismatch: '+ident)
        require(load(pkg/'tests/protected_files.json')==protected_manifest(repo), 'Protected upstream tests mismatch')
        for source,dest in [('instruction.md','instruction.md'),('solution.patch','solution/solution.patch'),('test_feature.py','tests/test_feature.py')]:
            require(sha256(folder/source)==h[dest],'Draft/export mismatch: '+ident)
        require(load(folder/'acceptance_review.json')['accept'] is True,'Missing independent model review')
        c=load(folder/'candidate.json'); require(c['id']==ident and c['family']==row['family'] and c['evidence']['path']==row['module'],'Candidate identity mismatch')
        tasks.append({'id':ident,'title':row['title'],'family':row['family'],'module':row['module'],'files':h})
    require(len({x['family'] for x in tasks})==len({x['module'] for x in tasks})==target,'Insufficient feature diversity')
    return {'base_commit':commit,'sandbox_image_id':iid,'model':model,'target':target,'launch_sha256':sha256(run/'workstation_launch.json'),'tasks':sorted(tasks,key=lambda x:x['id'])}

def review_template(work,run,target,out):
    require(not out.exists() and not out.is_relative_to(run) and not out.is_relative_to(work),'Choose fresh review file outside run and workstation')
    snapshot=receipt(work,run,target)
    result={'schema':1,'snapshot':snapshot,'reviewer':'','reviewed_upstream_commit':'','reviewed_upstream_url':'','tasks':[{'id':x['id'],'novel_feature_confirmed':False,'requirements_and_tests_aligned':False,'safe_for_disposable_harbor':False,'notes':''} for x in snapshot['tasks']]}
    write_json(out,result); return result

def approved(snapshot,review):
    require(review['snapshot']==snapshot,'Review is stale or for different task bytes')
    require(isinstance(review['reviewer'],str) and bool(review['reviewer'].strip()),'Name of human reviewer required')
    upstream=review['reviewed_upstream_commit']; url=review['reviewed_upstream_url']
    require(re.fullmatch(r'[0-9a-f]{40}',upstream) and url==f'https://github.com/pallets/click/tree/{upstream}', 'Record exact upstream comparison commit and URL')
    tasks=review['tasks']; ids=[x['id'] for x in tasks]
    require(len(ids)==len(set(ids))==snapshot['target'] and set(ids)=={x['id'] for x in snapshot['tasks']},'Incomplete review')
    for row in tasks:
        require(all(row[k] is True for k in ('novel_feature_confirmed','requirements_and_tests_aligned','safe_for_disposable_harbor')) and isinstance(row['notes'],str) and bool(row['notes'].strip()), 'Explicit review and evidence notes required: '+row['id'])
    return True

def execute(work,run,target,reviewfile,out,confirmed=False):
    require(confirmed,'Explicit disposable-workstation acknowledgement required')
    snapshot=receipt(work,run,target); approved(snapshot,load(reviewfile))
    # Separate process environment for Harbor; generated code must not receive provider credentials.
    secrets={k:os.environ.pop(k) for k in ('FORGE_API_KEY','OPENAI_API_KEY','ANTHROPIC_API_KEY','OPENROUTER_API_KEY','GEMINI_API_KEY','GOOGLE_API_KEY') if k in os.environ}
    try: result=v.run(run/'packages/tasks',out)
    finally: os.environ.update(secrets)
    write_json(out/'qualification_binding.json',{'snapshot':snapshot,'review_sha256':sha256(reviewfile),'validation_sha256':sha256(out/'validation_report.json')})
    return result

def audit(work,run,target,reviewfile,harbor):
    snapshot=receipt(work,run,target); approved(snapshot,load(reviewfile)); safe_tree(harbor)
    binding=load(harbor/'qualification_binding.json')
    require(binding['snapshot']==snapshot and binding['review_sha256']==sha256(reviewfile) and binding['validation_sha256']==sha256(harbor/'validation_report.json'),'Harbor binding mismatch')
    r=load(harbor/'validation_report.json'); require(r.get('preflight',{}).get('ready') is True and r.get('official_runs')==target*2 and r.get('matrix_passed')==target,'Incomplete Harbor matrix')
    records={x['id']:x for x in r['tasks']}; require(len(records)==len(r['tasks'])==target and set(records)=={x['id'] for x in snapshot['tasks']},'Unexpected trial IDs')
    for task in snapshot['tasks']:
        ident=task['id']; pkg=run/'packages/tasks'/ident; item=records[ident]
        require(item['status']=='MATRIX_PASS' and item['package_unchanged'] is True and item['package_sha256']==task['files'],'Package/validation mismatch')
        for agent in ('nop','oracle'):
            rec=item['runs'][agent]; raw=v.inspect_trial(harbor/ident/agent,pkg,agent)
            require(raw['status']==rec['status']=='PASS' and raw['reward']==rec['reward']==(0.0 if agent=='nop' else 1.0) and raw['evidence_sha256']==rec['evidence_sha256'] and rec['execution']['exit_code']==0,'Trial evidence invalid: '+ident+'/'+agent)
            trial=harbor/ident/agent/raw['result']; reg=load(trial.parent/'verifier/regression.json'); feat=load(trial.parent/'verifier/feature.json')
            require(p.baseline_green({'integrity':True,'regression':reg}) and reg['outcomes']==load(work/'baseline/result.json')['regression']['outcomes'],'Harbor regression outcomes differ from prepared baseline')
            require(set(feat['phases'])==set(feat['nodes']) and all(ph.get('setup')=='passed' and ph.get('teardown')=='passed' and ph.get('call')==feat['outcomes'][node] for node,ph in feat['phases'].items()),'Feature call phase not verified')
    return {'status':'FIVE_TASK_EVIDENCE_CHECKS_PASSED' if target==5 else 'SMOKE_EVIDENCE_CHECKS_PASSED','base_commit':snapshot['base_commit'],'model':snapshot['model'],'tasks':target,'matrix_passed':target,'review_kind':'human-reported novelty and safety; not independently attested','submission_ready':False,'reason':'Local evidence consistency passed; team must approve final deliverables and event requirements.'}

def main():
    parser=argparse.ArgumentParser(description=__doc__); sub=parser.add_subparsers(dest='action',required=True)
    for action in ('review','validate','audit'):
        c=sub.add_parser(action); c.add_argument('--work',type=Path,default=Path('workstation')); c.add_argument('--run',type=Path,required=True); c.add_argument('--target',type=int,choices=(1,5),required=True); c.add_argument('--review',type=Path,required=True)
        if action!='review': c.add_argument('--harbor',type=Path,required=True)
        if action=='validate': c.add_argument('--disposable-workstation-reviewed',action='store_true')
    args=parser.parse_args()
    try:
        if args.action=='review': result=review_template(args.work.resolve(),args.run.resolve(),args.target,args.review.resolve())
        elif args.action=='validate': result=execute(args.work.resolve(),args.run.resolve(),args.target,args.review.resolve(),args.harbor.resolve(),args.disposable_workstation_reviewed)
        else: result=audit(args.work.resolve(),args.run.resolve(),args.target,args.review.resolve(),args.harbor.resolve())
        print(json.dumps(result,indent=2)); return 2 if args.action=='validate' and result['matrix_passed']!=args.target else 0
    except (ValueError,OSError,KeyError,TypeError,AttributeError,RuntimeError) as e:
        print('Qualification blocked: '+str(e) if type(e) is ValueError else 'Qualification blocked: '+type(e).__name__,file=sys.stderr); return 2
if __name__=='__main__': raise SystemExit(main())
