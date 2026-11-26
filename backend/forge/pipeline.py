"""Checkpointed single-command orchestration of trusted Click templates."""
import argparse, json, os, shutil, subprocess, sys, time
from pathlib import Path
from .intake import sha256, git, manifest
from .packaging import check
from . import __version__
STAGES=['intake','discovery','generation','packaging','mutation','repair','validation','quality','export']
REPORTS=dict(zip(STAGES,['baseline_report','discovery_report','generation_report','package_report','mutation_report','repair_report','validation_report','quality_report','export_report']))
def load(p): return json.loads(p.read_text(encoding='utf-8'))
def save(p,v):
    t=p.with_suffix('.tmp'); t.write_text(json.dumps(v,indent=2,sort_keys=True)+'\n',encoding='utf-8'); os.replace(t,p)
def hashes(p):
    result={}
    for f in sorted(p.rglob('*')):
        if f.is_symlink(): raise ValueError('Unexpected symlink')
        if f.is_file() and '__pycache__' not in f.parts and f.suffix!='.pyc': result[f.relative_to(p).as_posix()]=sha256(f)
    return result

def identity(kind,source):
    if kind=='archive': return sha256(source)
    if git(source,'status','--porcelain','--untracked-files=all'): raise ValueError('Dirty Git checkout')
    return [git(source,'rev-parse','HEAD'),git(source,'remote','get-url','origin'),manifest(source)]

def gate(s,r,code,diagnostic):
    if s=='intake':
        if code==0 and r.get('gate')=='PASS_LOCAL_BASELINE': return 'PASS'
        if code==2 and r.get('gate')=='BLOCKED':
            x=r.get('results') or {}
            return 'DIAGNOSTIC' if diagnostic and r.get('source_and_tests_unchanged') is True and x.get('passed',0)>0 and not x.get('errors') and r.get('exit_code') in (0,1) else 'BLOCKED'
    if s=='validation' and code==2 and r.get('status') in ('BLOCKED_PREFLIGHT','MATRIX_INCOMPLETE'): return 'DIAGNOSTIC' if diagnostic else 'BLOCKED'
    if s=='export' and r.get('status')=='BLOCKED_SUBMISSION': return 'BLOCKED'
    if code!=0: return 'FAILED'
    tests={
      'discovery':lambda:r.get('selected_count')==5 and r.get('source_and_tests_unchanged') is True,
      'generation':lambda:r.get('generated')==5 and r.get('local_feature_gates_passed')==5,
      'packaging':lambda:len(r.get('tasks',[]))==5 and r.get('source_unchanged') is True and (diagnostic or r.get('regression_green') is True),
      'mutation':lambda:len(r.get('tasks',[]))==5 and r.get('generated',0)>0 and r.get('invalid')==0 and r.get('inputs_unchanged') is True,
      'repair':lambda:r.get('status')=='LOCAL_REPAIR_EVIDENCE_ONLY' and r.get('same_mutant_set') is True and r.get('no_previous_kills_lost') is True,
      'validation':lambda:r.get('status')=='MATRIX_COMPLETE' and r.get('matrix_passed')==5,
      'quality':lambda:len(r.get('local_shortlist',[]))==5,
      'export':lambda:r.get('status')=='DRAFTS_EXPORTED' and r.get('draft_count')==5}
    return 'PASS' if s in tests and tests[s]() else 'FAILED'

def command(s,kind,source,out,p,d,jobs,limit,ht):
    src=['--'+kind,str(source)]; get=lambda k:str(p.get(k,out)); pkg=str(p.get('repair',out)/'packages/tasks'); original=str(p.get('packaging',out)/'tasks')
    args={'intake':src,'discovery':src+['--baseline',get('intake')],'generation':src+['--discovery',get('discovery'),'--execute-local'],'packaging':src+['--drafts',get('generation')]+(['--allow-drafts'] if d else []),'mutation':src+['--packages',original,'--limit',str(limit),'--jobs',str(jobs)],'repair':src+['--packages',original,'--previous',get('mutation'),'--jobs',str(jobs)],'validation':['--packages',pkg,'--timeout',str(ht)],'quality':src+['--packages',pkg,'--discovery',get('discovery'),'--generation',get('generation'),'--mutation',str(p.get('repair',out)/'revalidation'),'--validation',get('validation'),'--jobs',str(jobs)]}
    return [sys.executable,'-m','forge.'+s]+args[s]+['--out',str(out)]

def export(out,p,diagnostic):
    q=load(p['quality']/'quality_report.json'); rows={r['id']:r for r in q['tasks']}; out.mkdir(parents=True)
    selected=q['local_shortlist'] if diagnostic else []
    for r in selected:
        ident=r['id']; pkg=p['repair']/'packages/tasks'/ident
        if not rows[ident]['local_gate'] or check(pkg)!=rows[ident]['package_sha256']: raise ValueError('Export package mismatch')
        shutil.copytree(pkg,out/'DRAFTS_NOT_FOR_SUBMISSION'/ident)
    report={'status':'DRAFTS_EXPORTED' if selected else 'BLOCKED_SUBMISSION','draft_count':len(selected),'submission_count':0,'submission_ready':False,'blockers':sorted({b for r in rows.values() for b in r['blocked_by']})}
    save(out/'export_report.json',report); return report

def run(kind,source,root,diagnostic=False,resume=False,retries=1,jobs=4,limit=12,ht=4000,timeout=1200):
    source=source.resolve(); root=root.resolve()
    if root==source or source.is_relative_to(root) or (kind=='repo' and root.is_relative_to(source)): raise ValueError('Output must be separate from input')
    config={'version':__version__,'kind':kind,'source':str(source),'identity':identity(kind,source),'engine':hashes(Path(__file__).parent),'diagnostic':diagnostic,'jobs':jobs,'limit':limit,'harbor_timeout':ht,'timeout':timeout,'python':sys.version}
    if not resume: root.mkdir(parents=True,exist_ok=False)
    lock=root/'run.lock'; fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    try:
        with os.fdopen(fd,'w') as f: f.write(str(os.getpid()))
        sf=root/'pipeline_state.json'; state=load(sf) if resume else {'config':config,'stages':{},'submission_ready':False}
        if state['config']!=config: raise ValueError('Source or configuration changed; start new run')
        def event(s,status):
            print(s,status,flush=True)
            with (root/'events.jsonl').open('a',encoding='utf-8') as f: f.write(json.dumps({'time':time.time(),'stage':s,'status':status})+'\n')
        state['status']='RUNNING'; save(sf,state); paths={}
        for s in STAGES:
            prev=state['stages'].get(s,{})
            if prev.get('status') in ('PASS','DIAGNOSTIC'):
                out=root/prev['path']
                if not out.resolve().is_relative_to(root) or not out.is_dir() or hashes(out)!=prev['hashes'] or sha256(root/prev['log'])!=prev['log_sha256']:
                    state['status']='INTEGRITY_BLOCKED'; save(sf,state); raise ValueError('Checkpoint changed: '+s)
                paths[s]=out; event(s,'REUSED'); continue
            history=prev.get('attempts',[])
            for _ in range(retries+1):
                n=len(history)+1; folder=root/'stages'/s/f'attempt-{n:02d}'; folder.mkdir(parents=True,exist_ok=False); out=folder/'output'; log=folder/'execution.log'; start=time.monotonic()
                rec={'path':out.relative_to(root).as_posix(),'log':log.relative_to(root).as_posix(),'status':'RUNNING','attempts':history}; history.append({'number':n,'status':'RUNNING'}); state['stages'][s]=rec; save(sf,state); event(s,'RUNNING')
                code=None; error=None; r={}
                try:
                    if s=='export': r=export(out,paths,diagnostic); code=0; log.write_text(json.dumps(r),encoding='utf-8')
                    else:
                        with log.open('w',encoding='utf-8') as f: code=subprocess.run(command(s,kind,source,out,paths,diagnostic,jobs,limit,ht),stdout=f,stderr=subprocess.STDOUT,timeout=max(timeout,10*ht+120) if s=='validation' else timeout).returncode
                        r=load(out/(REPORTS[s]+'.json'))
                    status=gate(s,r,code,diagnostic)
                except (OSError,ValueError,KeyError,subprocess.TimeoutExpired) as e:
                    status='FAILED'; error=str(e)
                    with log.open('a',encoding='utf-8') as f: f.write('\n'+error+'\n')
                history[-1].update(status=status,exit_code=code,error=error,seconds=round(time.monotonic()-start,3)); rec.update(status=status,hashes=hashes(out),log_sha256=sha256(log),report_status=r.get('status',r.get('gate'))); save(sf,state); event(s,status)
                if status!='FAILED': break
            if status not in ('PASS','DIAGNOSTIC'):
                state['status']=status; save(sf,state); return state
            paths[s]=out
        if identity(kind,source)!=config['identity']:
            state['status']='INTEGRITY_BLOCKED'; save(sf,state); raise ValueError('Source changed')
        state.update(status='COMPLETE_DIAGNOSTIC',draft_count=load(paths['export']/'export_report.json')['draft_count']); save(sf,state); return state
    finally: lock.unlink(missing_ok=True)

def main():
    p=argparse.ArgumentParser(description=__doc__); g=p.add_mutually_exclusive_group(required=True); g.add_argument('--archive',type=Path); g.add_argument('--repo',type=Path); p.add_argument('--out',type=Path,required=True); p.add_argument('--diagnostic',action='store_true'); p.add_argument('--resume',action='store_true'); p.add_argument('--retries',type=int,default=1); p.add_argument('--jobs',type=int,default=4); p.add_argument('--limit',type=int,default=12); p.add_argument('--harbor-timeout',type=int,default=4000); p.add_argument('--stage-timeout',type=int,default=1200); a=p.parse_args()
    if not (0<=a.retries<=2 and 1<=a.jobs<=5 and 1<=a.limit<=12 and min(a.harbor_timeout,a.stage_timeout)>0): p.error('Invalid bounded settings')
    r=run('archive' if a.archive else 'repo',a.archive or a.repo,a.out,a.diagnostic,a.resume,a.retries,a.jobs,a.limit,a.harbor_timeout,a.stage_timeout); print(r['status']); return 0 if r['status']=='COMPLETE_DIAGNOSTIC' else 2
if __name__=='__main__': raise SystemExit(main())
