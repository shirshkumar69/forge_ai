"""Build a read-only public viewer from FORGE's archived diagnostic evidence."""
from pathlib import Path
import sys, json, shutil, re, tempfile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from forge.dashboard import snapshot, PROJECT, Controller, BUNDLED, FILES
pub=ROOT/'public'
pub.mkdir(exist_ok=True)
data=pub/'data'
data.mkdir(exist_ok=True)
s=snapshot(PROJECT/'evidence/v09_pipeline')
with tempfile.TemporaryDirectory() as d:
    c=Controller(Path(d),BUNDLED)
    source=c.source()
    source['host_trusted']=False
    keys={'intake':['blockers','results','source_and_tests_unchanged'],'discovery':['base_commit_candidate','indexed_callable_count','proposed_count','accepted_count'],'repair':['feature_tests_after','before','after','accepted_repairs'],'validation':['status','matrix_passed'],'export':['draft_count','submission_ready'],'quality':['local_shortlist','tasks']}
    r={k:{f:s['reports'][k][f] for f in fs if f in s['reports'][k]} for k,fs in keys.items()}
    r['intake']['results']={k:r['intake']['results'].get(k) for k in ('passed','failed')}
    r['quality']['local_shortlist']=[{k:x[k] for k in ('id','rank','title','score')} for x in r['quality']['local_shortlist']]
    r['quality']['tasks']=[{k:x[k] for k in ('id','family','feature_tests','mutation','mandatory_gates')} for x in r['quality']['tasks']]
    state={k:s[k] for k in ('status','stages','events','submission_ready','diagnostic')}
    for stage in state['stages']:
        stage['attempts']=[{k:a[k] for k in ('number','status','seconds','exit_code') if k in a} for a in stage['attempts']]
    state.update(reports=r,archived=True,busy=False,stage_logs=[],launcher_log='',launcher_exit=None)
    cfg={'public_demo':True,'can_start':False,'can_model':False,'busy':False,'runs':[{'id':'archive','label':'Archived v0.9 evidence','archived':True}],'source':source,'setup':{}}
    def write(p,x):
        p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
    write(data/'config.json',cfg)
    write(data/'state.json',state)
    for t in r['quality']['local_shortlist']:
        for k in FILES:
            txt=c.detail('archive',t['id'],k)
            if not txt or re.search(r'(?i)(?:sk-[a-z0-9_-]{20,}|ghp_[a-z0-9]{20,})',txt):
                raise RuntimeError('Archive task missing or failed content scan')
            write(data/f'{t["id"]}-{k}.json',{'text':txt})
for f in ('index.html','app.js','style.css'):
    shutil.copy2(PROJECT/'frontend'/f,pub/f)
p=pub/'app.js'
js=p.read_text(encoding='utf-8')
def replace_checked(s,a,b):
    if a not in s: raise RuntimeError('Unexpected frontend version: '+a)
    return s.replace(a,b)
js=replace_checked(js,"let r=await fetch(p,o),d=await r.json();","if(o)throw Error('Public evidence demo is read-only.');let u=new URL(p,location.href),q=u.searchParams;let dest=u.pathname==='/api/config'?'data/config.json':u.pathname==='/api/state'&&q.get('run')==='archive'?'data/state.json':u.pathname==='/api/file'&&q.get('run')==='archive'&&/^[a-f0-9]{16}$/.test(q.get('task')||'')&&['instruction','patch','tests','metadata','docker'].includes(q.get('kind'))?'data/'+q.get('task')+'-'+q.get('kind')+'.json':null;if(!dest)throw Error('Unavailable in public demo');let r=await fetch(dest),d=await r.json();")
js=replace_checked(js,'let busy=cfg.busy||launching;','let busy=cfg.public_demo||cfg.busy||launching;')
js=replace_checked(js,"function setup(){let a=cfg.source","function setup(){if(cfg.public_demo){let a=cfg.source;fill('source-info',[pair('Source','Archived Click snapshot'),pair('Commit candidate',a.commit?.slice(0,12)),pair('Files / Python modules',num(a.files)+' / '+num(a.modules)),pair('SHA-256',a.sha256?.slice(0,16))]);fill('setup-checks',[pair('Mode','Public evidence viewer'),pair('Execution','Local operator only'),pair('Harbor','Not certified')]);$('setup-state').textContent='PUBLIC DEMO';$('ai-mode').textContent='AI runs are not available in the public demo.';controls();return}let a=cfg.source")
js=replace_checked(js,"$('control-note').textContent=cfg.can_start?","$('control-note').textContent=cfg.public_demo?'Public demo · Inspect real archived diagnostic evidence. Execution is available in the local operator console.':cfg.can_start?")
js=re.sub(r'setInterval\(refresh,\s*\d+\);?','',js)
p.write_text(js,encoding='utf-8')
p=pub/'index.html'
h=p.read_text(encoding='utf-8')
h=h.replace('Loading execution controls…','Public evidence demo · execution is available locally.').replace('Configure your run','Repository &amp; execution environment').replace('Choose the repository and check your computer before starting. Your inputs stay in the local workspace; the AI mode sends repository context to your selected model provider.','This public viewer presents archived diagnostic evidence. Run controls and model credentials are available only in the original local operator console.').replace('Choose Run diagnostic above for the bundled offline pipeline.','Public demo · browse the ranked tasks, diagnostic stages and archived execution events below.').replace('Rosé Atelier · Local diagnostic operator console.','Rosé Atelier · Public archived-evidence viewer.')
for id in ('api-key','model-id','provider','target','budget','mutants','start','strict','resume','model-start','configured-model','source-upload','source-reset','source-file'):
    h=h.replace(f'id="{id}"',f'id="{id}" disabled')
h=h.replace('id="check-setup"','id="check-setup" hidden')
p.write_text(h,encoding='utf-8')
print('Public archived evidence built:',state['status'],len(r['quality']['local_shortlist']),'ranked draft tasks')
