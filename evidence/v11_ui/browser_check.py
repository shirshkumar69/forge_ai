from forge.dashboard import Controller, Handler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
import json, time, urllib.request, urllib.error
with TemporaryDirectory() as td:
 server=ThreadingHTTPServer(('127.0.0.1',0),Handler); server.controller=Controller(Path(td),Path('/mnt/data/click-main.zip')); Thread(target=server.serve_forever,daemon=True).start(); url=f'http://127.0.0.1:{server.server_port}'
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']); page=browser.new_page(viewport={'width':1440,'height':960},device_scale_factor=1); errors=[]; page.on('pageerror',lambda e:errors.append(str(e))); 
   def forward(path,opts):
    headers=opts.get('headers',{}); headers['Origin']=url
    request=urllib.request.Request(url+path,data=opts.get('body','').encode() if opts.get('body') else None,method=opts.get('method','GET'),headers=headers)
    try: resp=urllib.request.urlopen(request)
    except urllib.error.HTTPError as ex: resp=ex
    return {'ok':200<=resp.status<300,'data':json.loads(resp.read())}
   page.expose_function('forwardAPI',forward); page.set_content(Path('forge/dashboard_assets/index.html').read_text().replace('<link rel="stylesheet" href="/style.css">','').replace('<script defer src="/app.js"></script>','')); page.add_style_tag(path='forge/dashboard_assets/style.css'); page.evaluate("() => {window.fetch=async (path,opts={})=>{let x=await window.forwardAPI(path,opts);return {ok:x.ok,json:async()=>x.data}};}"); page.add_script_tag(path='forge/dashboard_assets/app.js'); page.wait_for_selector('.task-row'); assert page.locator('.task-row').count()==5; assert '98.21%' in page.locator('#metrics').inner_text(); assert page.locator('.gate').count()==6; assert page.locator('.stage').count()==9
   page.screenshot(path='/mnt/data/FORGE_AI_v1.1_Desktop.png',full_page=True,animations='disabled'); page.locator('.task-row').first.click(); page.wait_for_function("document.getElementById('task-file').textContent.toLowerCase().includes('confirmation')"); page.locator('#file').select_option('patch'); page.wait_for_function("document.getElementById('task-file').textContent.includes('diff --git') || document.getElementById('task-file').textContent.includes('--- a/')"); print('Inline browser document with fetch bridge to actual local API. Desktop evidence, task inspector, file selector: PASS')
   page.set_viewport_size({'width':390,'height':844}); page.evaluate('window.scrollTo(0,0)'); page.wait_for_timeout(350); assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'); page.screenshot(path='/mnt/data/FORGE_AI_v1.1_Mobile.png',full_page=True,animations='disabled'); print('Mobile layout no horizontal document overflow: PASS')
   page.set_viewport_size({'width':1440,'height':960}); page.locator('#strict').click(); page.wait_for_function("document.getElementById('run').value.startsWith('run-')",timeout=10000); page.wait_for_function("document.getElementById('notice').textContent.includes('BLOCKED')",timeout=40000); print('Real strict run started from UI and blocked at baseline: PASS'); assert 'Not certified' in page.locator('#notice').inner_text(); assert not errors,errors; print('Browser JS errors:',errors); browser.close()
  req=urllib.request.Request(url+'/api/run',data=b'{"diagnostic":true}',method='POST',headers={'Content-Type':'application/json'});
  try: urllib.request.urlopen(req); raise AssertionError('missing token accepted')
  except urllib.error.HTTPError as e: assert e.code==403
  print('Missing-token POST rejected: PASS')
 finally: server.shutdown();server.server_close()
