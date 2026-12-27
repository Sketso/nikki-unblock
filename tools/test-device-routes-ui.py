"""Smoke-test the per-device editor in a local mocked Nipret panel.
Requires playwright Python and a Chromium/Edge executable (CHROMIUM env).
"""
import json, os, threading
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]/'luci-app-nikki-unblock/root/www/nikki-unblock'
MAC='02:11:22:33:44:55'
requests=[]
rules=[{"action":"tunnel","kind":"preset","value":"jellyfin"}]
fail_get=False
fixtures={'config':{'nikki':1,'zapret2':1,'lang':'ru'},'list':[],'iplist':[], 'presets':[{'id':'sample','name':'Sample','domains':['example.org']}], 'nodes':[], 'devicesall':{'nikki':{'present':1,'mode':'exclude'},'zapret2':{'present':1,'mode':'exclude'},'devices':[{'name':'NAS','mac':MAC,'ip':'192.0.2.123','nikki':True,'zapret2':True,'lan_ok':True}]},'z2status':{'present':1},'z2hosts':{'user':[],'auto':[],'exclude':[]},'z2presets':[]}
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*a): pass
 def out(self,data,ctype='application/json'):
  self.send_response(200);self.send_header('Content-Type',ctype);self.end_headers();self.wfile.write(data)
 def do_GET(self):
  u=urlparse(self.path);q=parse_qs(u.query);a=q.get('api',[''])[0]
  if a:self.out(json.dumps(fixtures.get(a,{})).encode());return
  name=u.path.rsplit('/',1)[-1]
  if name in ('app.js','app.css'):self.out((ROOT/name).read_bytes(),'text/javascript' if name.endswith('.js') else 'text/css');return
  self.out((ROOT/'app.html').read_bytes(),'text/html; charset=utf-8')
 def do_POST(self):
  params={k:v[0] for k,v in parse_qs(self.rfile.read(int(self.headers['Content-Length'])).decode(),keep_blank_values=True).items()};requests.append(params)
  if params['action']=='devrouteget':
   self.out(json.dumps({'ok':False,'error':'test failure'} if fail_get else {'ok':True,'rules':rules}).encode());return
  if params['action']=='devroutesave':
   rules[:]=[dict(zip(('action','kind','value'),x.split('|'))) for x in params['entries'].split()]
  self.out(json.dumps({'ok':True}).encode())
server=ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM'),headless=True)
 for width in (320,390,1366):
  rules[:]=[{'action':'tunnel','kind':'preset','value':'jellyfin'}]
  page=browser.new_page(viewport={'width':width,'height':800});errors=[];page.on('pageerror',lambda e: errors.append(str(e)))
  page.goto(f'http://127.0.0.1:{server.server_port}/cgi-bin/nikki-unblock');page.wait_for_selector('body:not(.starting)');page.locator('[data-mode=advanced]').click()
  page.locator('.tab-top[data-engine=common]').click();page.locator('.tab[data-view=devices]').click();page.get_by_role('button',name='NAS',exact=False).click()
  page.wait_for_selector('#drRows .dr-rule');assert page.locator('#drName').inner_text()=='NAS'
  assert 'Jellyfin' in page.locator('#drRows').inner_text()
  assert page.locator('#drEditor').evaluate('(d)=>d.matches(":modal")')
  assert page.locator('#drAddress').inner_text()==MAC+' · 192.0.2.123'
  assert page.locator('#drSave').is_disabled()
  page.locator('#drDomain').fill('example.org');page.locator('#drAction').select_option('direct');page.locator('#drAdd').click()
  assert page.locator('#drRows .dr-rule').count()==2
  page.locator('#drKind').select_option('preset');page.locator('#drPreset').select_option('sample');page.locator('#drAction').select_option('tunnel');page.locator('#drAdd').click()
  assert page.locator('#drRows .dr-rule').count()==3
  page.locator('#drSave').click();page.wait_for_function("document.querySelector('#drSave').disabled && !document.querySelector('#drControls').disabled")
  last=[r for r in requests if r.get('action')=='devroutesave'][-1];assert last['mac']==MAC;assert set(last['entries'].split())=={'tunnel|preset|jellyfin','direct|domain|example.org','tunnel|preset|sample'}
  assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), f'viewport overflow at {width}'
  assert page.locator('#drEditor').evaluate('(d)=>d.scrollWidth<=d.clientWidth+1')
  if width==390: page.screenshot(path=os.path.join(os.environ.get('TEMP','.'),'nipret-device-rules-390.png'))
  page.locator('#drClose').click();assert not page.locator('#drEditor').is_visible()
  page.locator('[data-device-rules]').click();page.wait_for_function("document.querySelectorAll('#drRows .dr-rule').length===3")
  page.locator('#drRows .dr-rule').filter(has_text='Jellyfin').locator('select').select_option('direct')
  assert page.locator('#drSave').is_enabled()
  page.once('dialog',lambda dialog:dialog.dismiss());page.keyboard.press('Escape');assert page.locator('#drEditor').is_visible()
  page.locator('#drRows .dr-rule').filter(has_text='example.org').locator('button').click()
  page.locator('#drSave').click();page.wait_for_function("document.querySelector('#drSave').disabled && !document.querySelector('#drControls').disabled")
  last=[r for r in requests if r.get('action')=='devroutesave'][-1];assert set(last['entries'].split())=={'direct|preset|jellyfin','tunnel|preset|sample'}
  page.keyboard.press('Escape');assert not page.locator('#drEditor').is_visible()
  fail_get=True;page.locator('[data-device-rules]').click();page.wait_for_function("document.querySelector('#drMsg').textContent.includes('test failure')")
  assert page.locator('#drSave').is_disabled() and page.locator('#drAdd').is_disabled()
  page.locator('#drClose').click();fail_get=False
  assert not errors, errors
  print(f'{width}px: device, saved preset, domain/direct, preset/tunnel, serialized payload, no overflow OK')
  page.close()
 browser.close()
server.shutdown()
