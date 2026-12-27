from pathlib import Path
import sys, time, json, threading, functools, statistics, argparse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--baseline',required=True)
parser.add_argument('--playwright-path',required=True)
parser.add_argument('--rounds',type=int,default=2)
parser.add_argument('--resume',action='store_true')
parser.add_argument('--chrome',default=r'C:\Program Files\Google\Chrome\Application\chrome.exe')
args=parser.parse_args()
sys.path.insert(0,args.playwright_path)
from playwright.sync_api import sync_playwright
OUT=ROOT/'qa-private'/'room-deferred-loader'
OUT.mkdir(parents=True,exist_ok=True)
class Handler(SimpleHTTPRequestHandler):
 def log_message(self,*args): pass
 def end_headers(self):
  self.send_header('Cache-Control','no-store')
  super().end_headers()
servers={}
for label,root in [('baseline',Path(args.baseline)/'docs'),('candidate',ROOT/'docs')]:
 assert (root/'room'/'main.js').is_file()
 server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(root)))
 threading.Thread(target=server.serve_forever,daemon=True).start()
 servers[label]=server
def url(label,lang='ru'): return f'http://127.0.0.1:{servers[label].server_port}/room/?lang={lang}'
WAIT="window.__SLICE__?.ready && performance.getEntriesByName('studio-interactive').length>0"
FULL="window.__SLICE__?.inspect().stream.detailsReady===true"
ALL="window.__SLICE__?.inspect().stream.ready && Object.values(window.__SLICE__.inspect().stream.phases).every(p=>p.status==='ready')"
renderer="""() => {const gl=document.querySelector('#scene').getContext('webgl2'), x=gl.getExtension('WEBGL_debug_renderer_info');return x?gl.getParameter(x.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER)}"""
def wait(p,expr,timeout=90000):
 until=time.monotonic()+timeout/1000
 while time.monotonic()<until:
  if p.evaluate(expr): return
  time.sleep(.08)
 raise RuntimeError('Timeout: '+expr+'; state='+str(p.evaluate("window.__SLICE__?.inspect().stream ?? null")))
def context(b,mobile=False,lang='ru'):
 c=b.new_context(viewport={'width':390,'height':844} if mobile else {'width':960,'height':720},device_scale_factor=1,has_touch=mobile,is_mobile=mobile,reduced_motion='reduce')
 c.add_init_script("localStorage.setItem('room-studio-slice-audio-v1',JSON.stringify({version:1,muted:true}));sessionStorage.setItem('office-cord-guide','seen')")
 return c
def open_case(p,mobile=False):
 a=p.locator('#actions-toggle')
 if a.get_attribute('aria-expanded')!='true': (a.tap() if mobile else a.click())
 btn=p.locator('#case-button'); (btn.tap() if mobile else btn.click())
 p.locator('#panel[open] .project-card').first.wait_for(timeout=15000)
 assert p.locator('#panel[open] .project-card').count()==6
 p.keyboard.press('Escape')
 p.locator('#panel').wait_for(state='hidden')
def enter(p,mobile=False):
 if mobile:
  a=p.locator('#actions-toggle')
  if a.get_attribute('aria-expanded')!='true': a.tap()
  p.locator('#desk-button').tap()
 else:
  p.locator('#scene').focus()
  p.keyboard.press('Enter')
 wait(p,"window.__SLICE__.inspect().progress===1 && window.__SLICE__.inspect().cameraClear")
def collect(b,label,index):
 c=context(b);p=c.new_page();p.set_default_timeout(20000)
 cdp=c.new_cdp_session(p)
 cdp.send('Network.enable');cdp.send('Network.setCacheDisabled',{'cacheDisabled':True})
 cdp.send('Network.emulateNetworkConditions',{'offline':False,'latency':80,'downloadThroughput':1250000,'uploadThroughput':1250000})
 errors=[];responses=[];requests=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.on('response',lambda r:responses.append({'url':r.url,'status':r.status}))
 p.on('request',lambda r:requests.append(r.url))
 try:
  p.goto(url(label),wait_until='domcontentloaded',timeout=40000)
  wait(p,WAIT)
  gpu=p.evaluate(renderer)
  assert 'RTX 3050' in gpu and 'D3D11' in gpu,gpu
  ready=p.evaluate("performance.getEntriesByName('studio-interactive').at(-1).startTime")
  before=p.evaluate("""t=>{const a=performance.getEntriesByType('resource').filter(e=>e.responseEnd<=t);return{requests:a.length,encodedBytes:a.reduce((s,e)=>s+e.encodedBodySize,0),atlasBefore:a.some(e=>e.name.includes('tree-atlas.webp'))}}""",ready)
  if label=='candidate':
   assert not any('tree-atlas.webp' in x for x in requests),'Atlas requested before entry'
   assert not p.evaluate("window.__SLICE__.inspect().stream.detailsReady")
  # Enter through the same keyboard interaction, then wait for optional layers to be fully assembled.
  enter(p)
  desk=p.evaluate("performance.now()")
  wait(p,FULL if label=='candidate' else ALL)
  p.wait_for_timeout(500)
  s=p.evaluate("window.__SLICE__.inspect()")
  assert s['window']['loaded'] and s['cameraClear'],s
  assert all(v['status']=='ready' for v in s['stream']['phases'].values()),s['stream']
  assert any('tree-atlas.webp' in z['url'] and z['status']==200 for z in responses),responses
  full=s['fullSceneAt']
  assert full is not None
  total=p.evaluate("""()=>{const a=performance.getEntriesByType('resource');return{encodedBytes:a.reduce((s,e)=>s+e.encodedBodySize,0),requests:a.length,atlas:a.filter(e=>e.name.includes('tree-atlas.webp')).map(e=>({start:e.startTime,end:e.responseEnd,bytes:e.encodedBodySize}))}}""")
  p.screenshot(path=OUT/f'{label}-{index}-desk.png')
  # Visit the window using public controls, not an internal capture hook.
  a=p.locator('#actions-toggle')
  if a.get_attribute('aria-expanded')!='true':a.click()
  p.locator('#window-button').click()
  wait(p,"window.__SLICE__.inspect().viewName==='window' && window.__SLICE__.inspect().cameraClear")
  p.wait_for_timeout(500)
  p.screenshot(path=OUT/f'{label}-{index}-window.png')
  open_case(p)
  assert not errors,errors
  assert not [r for r in responses if r['status']>=400],responses
  row={'variant':label,'round':index,'gpu':gpu,'ready_s':round(ready/1000,3),'desk_s':round(desk/1000,3),'full_s':round(full/1000,3),'before':before,'full':total,'stream':s['stream'],'window_loaded':s['window']['loaded'],'asset_ids':[a['id'] for a in s['assets']],'page_errors':errors,'passed':True}
  print(json.dumps(row,ensure_ascii=False),flush=True);return row
 finally:c.close()
def failure_and_touch(b):
 c=context(b,True);p=c.new_page();p.set_default_timeout(25000)
 failing={'enabled':True};attempts={'plant':0,'atlas':0}
 def block(kind):
  def handler(route):
   attempts[kind]+=1
   if failing['enabled']:route.abort('failed')
   else:route.continue_()
  return handler
 p.route('**/assets/potted_plant_02/selected.gltf',block('plant'))
 p.route('**/assets/exterior/tree-atlas.webp',block('atlas'))
 errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
 try:
  p.goto(url('candidate','en'),wait_until='domcontentloaded',timeout=40000);wait(p,WAIT)
  enter(p,True)
  wait(p,"(()=>{let s=window.__SLICE__.inspect().stream;return !s.detailsLoading && s.phases.decor.status==='error' && s.phases.expo.status==='error'})()")
  assert p.evaluate("window.sliceUsable && !window.sliceFatal")
  assert p.locator('#stream-retry').is_visible() and p.locator('#stream-retry').is_enabled()
  open_case(p,True)
  failing['enabled']=False
  p.locator('#stream-retry').tap()
  wait(p,FULL)
  s=p.evaluate("window.__SLICE__.inspect()")
  assert all(v['status']=='ready' for v in s['stream']['phases'].values()),s['stream']
  assert s['window']['loaded'] and s['cameraClear'] and s['stream']['detailsReady']
  assert attempts['plant']>=2 and attempts['atlas']>=2,attempts
  assert not errors,errors
  p.screenshot(path=OUT/'candidate-touch-recovered.png')
  return {'pass':True,'attempts':attempts,'stream':s['stream'],'viewport':'390x844 touch emulation','page_errors':errors}
 finally:c.close()
def fallback(b,lang):
 c=context(b,True);c.add_init_script("""(()=>{const old=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(type,...args){if(type==='webgl2')return null;return old.call(this,type,...args)}})()""")
 p=c.new_page()
 try:
  p.goto(url('candidate',lang),wait_until='domcontentloaded')
  wait(p,"window.sliceFatal===true")
  assert p.locator('#loading').is_visible()
  assert p.locator('#scene').get_attribute('aria-disabled')=='true'
  p.locator('#load-projects').tap()
  p.locator('#panel[open] .project-card').first.wait_for()
  assert p.locator('#panel[open] .project-card').count()==6
  assert p.locator('html').get_attribute('lang')==lang
  return {'lang':lang,'pass':True}
 finally:c.close()
def normal_motion(b):
 c=b.new_context(viewport={'width':960,'height':720},device_scale_factor=1,reduced_motion='no-preference')
 c.add_init_script("localStorage.setItem('room-studio-slice-audio-v1',JSON.stringify({version:1,muted:true}));sessionStorage.setItem('office-cord-guide','seen')")
 p=c.new_page();p.set_default_timeout(20000);errors=[];atlas=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.on('request',lambda r:atlas.append(r.url) if 'tree-atlas.webp' in r.url else None)
 try:
  p.goto(url('candidate'),wait_until='domcontentloaded');wait(p,WAIT)
  enter(p);wait(p,FULL)
  p.locator('#scene').focus();p.keyboard.press('Home')
  wait(p,"window.__SLICE__.inspect().progress===0 && window.__SLICE__.inspect().cameraClear",60000)
  enter(p);wait(p,FULL)
  assert len(atlas)==1,atlas
  assert not errors,errors
  p.screenshot(path=OUT/'candidate-normal-motion.png')
  return {'pass':True,'atlas_requests':len(atlas),'no_page_errors':True,'entry_exit_reentry':True}
 finally:c.close()
def core_retry(b):
 c=context(b);p=c.new_page();p.set_default_timeout(20000)
 fail={'on':True};attempts=[]
 def handler(route):
  attempts.append(route.request.url)
  if fail['on']:route.abort('failed')
  else:route.continue_()
 p.route('**/assets/helio.webp',handler)
 try:
  p.goto(url('candidate'),wait_until='domcontentloaded')
  wait(p,"window.__SLICE__?.inspect().stream.phases.room.status==='error'")
  assert p.locator('#retry').is_visible() and not p.evaluate('window.sliceUsable')
  fail['on']=False;p.locator('#retry').click();wait(p,WAIT)
  enter(p);wait(p,FULL)
  assert len(attempts)>=2 and p.evaluate('window.sliceUsable')
  return {'pass':True,'attempts':len(attempts)}
 finally:c.close()
report={'runs':[],'fallback':[],'method':'Fresh contexts, no cache, loopback; 10 Mbit/s download and 80 ms latency, 960x720 reduced-motion desktop; same GPU. Byte totals encoded HTTP response body sizes. Mobile emulation, no claim of physical phone. Full assembly and optional failures tested.'}
if args.resume:
 report=json.loads((OUT/'report.json').read_text(encoding='utf-8'));assert report['touch_failure_retry']['pass'] and len(report['runs'])==args.rounds*2 and all(r['passed'] for r in report['runs']);report.pop('error',None);report['fallback']=[];report.pop('passed',None)
def save(): (OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path=args.chrome,headless=True,args=['--enable-gpu','--use-angle=d3d11','--force_high_performance_gpu','--disable-software-rasterizer','--mute-audio'])
  try:
   report['browser']=b.version
   for i in ([] if args.resume else range(args.rounds)):
    for label in ['baseline','candidate'] if i%2==0 else ['candidate','baseline']:
     print('START',label,i,flush=True)
     report['runs'].append(collect(b,label,i));save()
   if not args.resume: report['touch_failure_retry']=failure_and_touch(b);save()
   for lang in ['ru','kk','en']:
    report['fallback'].append(fallback(b,lang));save();print('FALLBACK PASS',lang,flush=True)
   report['normal_motion']=normal_motion(b);save();print('NORMAL MOTION PASS',flush=True)
   report['core_retry']=core_retry(b);save();print('CORE RETRY PASS',flush=True)
   report['passed']=True;save();print('PASS',json.dumps(report['touch_failure_retry']),report['fallback'],flush=True)
  finally:b.close()
except Exception as e:
 report['passed']=False;report['error']=repr(e);save();raise
finally:
 for s in servers.values():s.shutdown()
