"""Local-only operator dashboard; archived evidence and controlled pipeline launch."""
import argparse, json, os, re, secrets, subprocess, sys, threading, time, shutil, zipfile, io, hashlib, importlib.util, stat
from pathlib import PurePosixPath
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
from .pipeline import STAGES, REPORTS
PROJECT=Path(__file__).resolve().parents[2]
ASSETS=PROJECT/'frontend'
BUNDLED=PROJECT/'inputs/click-main.zip'
MAX_ARCHIVE=16*1024*1024
PROVIDERS={'openai':'https://api.openai.com/v1','openrouter':'https://openrouter.ai/api/v1'}
ID=re.compile(r'run-[0-9a-f]{12}$')
MODEL_ID=re.compile(r'model-[0-9a-f]{12}$')
TASK=re.compile(r'[0-9a-f]{16}$')
FILES={'instruction':'instruction.md','patch':'solution/solution.patch','tests':'tests/test_feature.py','metadata':'task.toml','docker':'environment/Dockerfile'}

def read_json(p,default=None):
    try: return json.loads(p.read_text(encoding='utf-8'))
    except (OSError,ValueError): return default

def inside(root,rel):
    p=(root/rel).resolve()
    if not p.is_relative_to(root.resolve()): raise ValueError('Invalid evidence path')
    return p

def tail(p,limit=18000):
    try:
        with p.open('rb') as f:
            f.seek(max(0,p.stat().st_size-limit)); return f.read(limit).decode('utf-8','replace')
    except OSError: return ''

def archive_info(data):
    if not 0<len(data)<=MAX_ARCHIVE: raise ValueError('Choose a ZIP smaller than 16 MiB.')
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            files=z.infolist(); seen=set(); roots=set()
            if len(files)>5000 or sum(x.file_size for x in files)>64*1024*1024: raise ValueError('Archive exceeds safe size limits.')
            for x in files:
                n=x.filename; parts=PurePosixPath(n).parts
                if not parts or n.startswith('/') or any(q in n for q in ('\\',':','\x00')) or any(q.lower() in ('..','.','.git') or q.endswith(('.', ' ')) or q.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]} for q in parts) or stat.S_ISLNK(x.external_attr>>16): raise ValueError('Unsafe archive entry.')
                key=n.rstrip('/').casefold()
                if key in seen: raise ValueError('Duplicate archive path.')
                seen.add(key); roots.add(parts[0])
            if len(roots)!=1: raise ValueError('ZIP must contain one Click repository folder.')
            root=next(iter(roots)); names=set(z.namelist())
            required=[root+'/src/click/__init__.py',root+'/pyproject.toml']
            if not all(n in names for n in required) or not any(n.startswith(root+'/tests/test_') for n in names): raise ValueError('Only the official pallets/click repository layout is supported.')
            commit=z.comment.decode('ascii','replace').strip()
            if not re.fullmatch('[0-9a-f]{40}',commit): raise ValueError('Use the official GitHub commit ZIP (40-character commit comment required).')
            if z.testzip() is not None: raise ValueError('Corrupt ZIP contents.')
            return {'sha256':hashlib.sha256(data).hexdigest(),'commit':commit,'files':sum(not x.is_dir() for x in files),'modules':sum(n.startswith(root+'/src/click/') and n.endswith('.py') for n in names),'size':len(data),'provenance':'Declared by ZIP; not independently verified'}
    except (zipfile.BadZipFile,RuntimeError,NotImplementedError) as e: raise ValueError('Invalid or unsupported ZIP archive.') from e

def setup_checks():
    return {'python':sys.version.split()[0],'python_ok':sys.version_info>=(3,12),'pytest':importlib.util.find_spec('pytest') is not None,'git':bool(shutil.which('git')),'less':bool(shutil.which('less')),'docker_cli':bool(shutil.which('docker')),'harbor_cli':bool(shutil.which('harbor')),'platform':sys.platform}

def snapshot(root):
    s=read_json(root/'pipeline_state.json',{}) or {}; stages=[]; reports={}; stage_logs=[]
    for stage in STAGES:
        r=s.get('stages',{}).get(stage,{})
        stages.append({'name':stage,'status':r.get('status','PENDING'),'attempts':r.get('attempts',[])})
        if r.get('log'):
            message=tail(inside(root,r['log']),6000)
            if message: stage_logs.append({'stage':stage,'text':message})
        if stage=='intake' and r.get('path'):
            message=tail(inside(root,r['path'])/'baseline.log',6000)
            if message: stage_logs.append({'stage':'upstream pytest','text':message})
        if r.get('path') and r.get('status')!='RUNNING':
            reports[stage]=read_json(inside(root,r['path'])/(REPORTS[stage]+'.json'))
    e=[]
    for line in tail(root/'events.jsonl',30000).splitlines():
        try: e.append(json.loads(line))
        except ValueError: pass
    return {'status':s.get('status','NOT_STARTED'),'stages':stages,'reports':reports,'events':e,'diagnostic':s.get('config',{}).get('diagnostic'),'submission_ready':s.get('submission_ready',False),'source_kind':s.get('config',{}).get('kind'),'stage_logs':stage_logs}

class Controller:
    def __init__(self,root,archive=None,sandbox_image=None):
        self.root=root.resolve(); self.root.mkdir(parents=True,exist_ok=True); self.archive=archive.resolve() if archive else None; self.sandbox_image=sandbox_image; self.token=secrets.token_urlsafe(32); self.lock=threading.Lock(); self.child=None; self.current=None; self.source_meta=None; self.host_trusted=bool(self.archive)
    def source(self):
        if not self.archive or not self.archive.is_file(): return None
        if self.source_meta is None:
            try: self.source_meta=archive_info(self.archive.read_bytes())
            except (ValueError,OSError) as e: return {'name':self.archive.name,'error':str(e)}
        return {'name':self.archive.name,**self.source_meta,'host_trusted':self.host_trusted}
    def select_archive(self,data):
        with self.lock:
            if self.busy(): raise ValueError('Wait for the active run before changing the repository.')
            info=archive_info(data)
            # A browser upload never grants arbitrary host-code execution. Only the
            # exact original user-supplied Click archive is enabled by default.
            trusted=BUNDLED.is_file() and info['sha256']==hashlib.sha256(BUNDLED.read_bytes()).hexdigest()
            folder=self.root/'inputs'; folder.mkdir(exist_ok=True)
            path=folder/(info['sha256']+'.zip'); path.write_bytes(data)
            self.archive=path; self.source_meta=info; self.host_trusted=trusted
            return self.source()
    def reset_archive(self):
        with self.lock:
            if self.busy(): raise ValueError('Wait for the active run before changing the repository.')
            if not BUNDLED.is_file(): raise ValueError('Bundled Click ZIP is missing.')
            self.archive=BUNDLED; self.source_meta=None; self.host_trusted=True
            return self.source()
    def run_path(self,ident):
        if ident=='archive': return PROJECT/'evidence/v09_pipeline'
        if not (ID.fullmatch(ident) or MODEL_ID.fullmatch(ident)): raise ValueError('Invalid run')
        p=inside(self.root,ident)
        if not p.is_dir() and not (self.root/(ident+'.log')).is_file(): raise ValueError('Unknown run')
        return p
    def list_runs(self):
        return [{'id':'archive','label':'Archived v0.9 evidence','archived':True}]+[{'id':p.name,'label':p.name,'archived':False} for p in sorted({x if x.is_dir() else x.with_suffix('') for x in self.root.iterdir() if x.is_dir() or x.suffix=='.log'},reverse=True) if (ID.fullmatch(p.name) or MODEL_ID.fullmatch(p.name))]
    def busy(self): return self.child is not None and self.child.poll() is None
    def start(self,diagnostic,resume=None):
        with self.lock:
            if self.busy(): raise ValueError('A pipeline is already running')
            if not self.archive or not self.archive.is_file(): raise ValueError('Select the trusted Click ZIP in Repository setup.')
            if not self.host_trusted: raise ValueError('Uploaded snapshots other than the bundled one are inspection/model-only. Use --archive only with a trusted local source for host execution.')
            checks=setup_checks()
            if not checks['python_ok'] or not checks['pytest'] or not checks['git']: raise ValueError('Install Python 3.12+, Git and pytest in the Python environment running FORGE, then refresh.')
            if resume:
                if resume=='archive': raise ValueError('Archived evidence is read-only')
                p=self.run_path(resume); s=read_json(p/'pipeline_state.json',{}) or {}; cfg=s.get('config',{})
                if not cfg or cfg.get('source')!=str(self.archive) or cfg.get('kind')!='archive': raise ValueError('Run source does not match configured archive')
                diagnostic=cfg.get('diagnostic',False); ident=resume
            else:
                ident='run-'+secrets.token_hex(6); p=self.root/ident
            args=[sys.executable,'-m','forge.pipeline','--archive',str(self.archive),'--out',str(p)]
            if diagnostic: args+=['--diagnostic']
            if resume: args+=['--resume']
            logfile=self.root/(ident+'.log')
            with logfile.open('ab') as f: self.child=subprocess.Popen(args,cwd=PROJECT,stdout=f,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,env={k:v for k,v in os.environ.items() if k not in ('FORGE_API_KEY','FORGE_MODEL','FORGE_API_BASE')})
            self.current=ident
            return ident
    def model_ready(self):
        return bool(self.archive and self.archive.is_file() and os.getenv('FORGE_MODEL') and os.getenv('FORGE_API_KEY'))
    def start_model(self,settings=None):
        with self.lock:
            if self.busy(): raise ValueError('A pipeline is already running')
            if not self.archive or not self.archive.is_file(): raise ValueError('Select the trusted Click ZIP first.')
            env=os.environ.copy(); settings=settings or {}
            if not isinstance(settings,dict): raise ValueError('Invalid AI settings')
            extra=[]
            if settings:
                provider=settings.get('provider'); model=settings.get('model',''); key=settings.get('key','')
                if provider not in PROVIDERS or not isinstance(model,str) or not model.strip() or len(model)>200 or not isinstance(key,str) or len(key)>1000: raise ValueError('Select provider and enter an exact model ID.')
                if not key and (env.get('FORGE_API_BASE','https://api.openai.com/v1').rstrip('/')!=PROVIDERS[provider] or not env.get('FORGE_API_KEY')): raise ValueError('Enter the API key for the selected provider.')
                env.update(FORGE_API_BASE=PROVIDERS[provider],FORGE_MODEL=model.strip(),FORGE_API_KEY=key or env.get('FORGE_API_KEY',''))
                for k,lo,hi,flag in [('target',1,5,'--target'),('budget',6,101,'--call-budget'),('mutations',1,12,'--mutations')]:
                    v=settings.get(k)
                    if type(v) is not int or not lo<=v<=hi: raise ValueError('Invalid '+k+' limit.')
                    extra.extend([flag,str(v)])
            if not env.get('FORGE_MODEL') or not env.get('FORGE_API_KEY'): raise ValueError('Enter model ID and API key, or configure them in the terminal.')
            ident='model-'+secrets.token_hex(6); p=self.root/ident
            args=[sys.executable,'-m','forge.model_pipeline','--archive',str(self.archive),'--out',str(p)]
            args+=extra
            if self.sandbox_image: args+=['--sandbox-image',self.sandbox_image]
            with (self.root/(ident+'.log')).open('ab') as f: self.child=subprocess.Popen(args,cwd=PROJECT,stdout=f,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,env=env)
            self.current=ident; return ident
    def detail(self,ident,task,kind):
        if not TASK.fullmatch(task) or kind not in FILES: raise ValueError('Invalid task or file')
        root=self.run_path(ident)
        if MODEL_ID.fullmatch(ident):
            report=read_json(root/'model_factory_report.json',{}) or {}
            if not any(x.get('id')==task for x in report.get('tasks',[])): raise ValueError('Unknown model task')
            direct={'instruction':'instruction.md','patch':'solution.patch','tests':'test_feature.py'}
            rel=task+'/'+(direct[kind] if kind in direct else 'HARBOR_DRAFT_NOT_FOR_SUBMISSION/'+FILES[kind])
            return tail(inside(root,rel),90000)
        s=read_json(root/'pipeline_state.json',{}) or {}; rec=s.get('stages',{}).get('repair',{})
        if rec.get('status')!='PASS': raise ValueError('Repaired packages not available')
        p=inside(root,rec['path']+'/packages/tasks/'+task+'/'+FILES[kind]); return tail(p,90000)

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def send(self,status,data,ctype='application/json; charset=utf-8'):
        b=data if isinstance(data,bytes) else json.dumps(data).encode()
        self.send_response(status); self.send_header('Content-Type',ctype); self.send_header('Content-Length',str(len(b))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','DENY'); self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"); self.end_headers(); self.wfile.write(b)
    def valid_host(self): return self.headers.get('Host') in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')
    def do_GET(self):
        if not self.valid_host(): return self.send(403,{'error':'Invalid host'})
        u=urlsplit(self.path); q=parse_qs(u.query); get=lambda k,d='':q.get(k,[d])[0]; c=self.server.controller
        try:
            if u.path in ('/','/app.js','/style.css'):
                name,ctype={'/':('index.html','text/html'),'/app.js':('app.js','text/javascript'),'/style.css':('style.css','text/css')}[u.path]; return self.send(200,(ASSETS/name).read_bytes(),ctype+'; charset=utf-8')
            if u.path=='/api/config': return self.send(200,{'token':c.token,'can_start':bool(c.archive and c.archive.is_file() and c.host_trusted),'can_model':c.model_ready(),'model_sandbox':bool(c.sandbox_image),'busy':c.busy(),'current':c.current,'runs':c.list_runs(),'source':c.source(),'setup':setup_checks()})
            if u.path=='/api/state':
                ident=get('run','archive')
                if MODEL_ID.fullmatch(ident):
                    root=c.root/ident if ident==c.current and c.busy() else c.run_path(ident)
                    data={'model_run':True,'model_report':read_json(root/'model_factory_report.json',{}) or {},'production_report':read_json(root/'production_report.json',{}) or {},'submission_ready':False}
                elif ident==c.current and c.busy() and not (c.root/ident).exists(): data=snapshot(c.root/ident)
                else: data=snapshot(c.run_path(ident))
                data.update(archived=ident=='archive',busy=c.busy() and ident==c.current,launcher_log=tail(c.root/(ident+'.log')) if ID.fullmatch(ident) or MODEL_ID.fullmatch(ident) else '',launcher_exit=c.child.poll() if ident==c.current and c.child else None)
                return self.send(200,data)
            if u.path=='/api/file': return self.send(200,{'text':c.detail(get('run'),get('task'),get('kind'))})
            return self.send(404,{'error':'Not found'})
        except (ValueError,OSError,KeyError) as e: return self.send(400,{'error':str(e)})
    def do_POST(self):
        c=self.server.controller
        if not self.valid_host() or self.headers.get('X-Forge-Token')!=c.token or self.headers.get('Origin') not in (f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}'): return self.send(403,{'error':'Invalid local request'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            if self.path=='/api/source':
                if not 0<n<=MAX_ARCHIVE: raise ValueError('Choose a ZIP smaller than 16 MiB.')
                return self.send(200,{'source':c.select_archive(self.rfile.read(n))})
            if not 0<n<=4096: raise ValueError('Invalid request size')
            d=json.loads(self.rfile.read(n));
            if self.path=='/api/source/reset' and d=={}: return self.send(200,{'source':c.reset_archive()})
            if self.path=='/api/model-run' and isinstance(d,dict): return self.send(202,{'id':c.start_model(d)})
            if self.path!='/api/run' or not isinstance(d,dict) or type(d.get('diagnostic')) is not bool: raise ValueError('Invalid request')
            resume=d.get('resume');
            if resume is not None and not isinstance(resume,str): raise ValueError('Invalid resume')
            return self.send(202,{'id':c.start(d['diagnostic'],resume)})
        except (ValueError,OSError,KeyError) as e: return self.send(400,{'error':str(e)})

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--archive',type=Path); p.add_argument('--runs',type=Path,default=PROJECT/'runs/dashboard'); p.add_argument('--sandbox-image'); p.add_argument('--port',type=int,default=8765); a=p.parse_args(); server=ThreadingHTTPServer(('127.0.0.1',a.port),Handler); server.controller=Controller(a.runs,a.archive or (BUNDLED if BUNDLED.is_file() else None),a.sandbox_image); print(f'FORGE dashboard: http://127.0.0.1:{server.server_port}',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
if __name__=='__main__': main()
