// Run from repo root with playwright-core and its Chromium installed.
const { chromium } = require('playwright-core');
const assert = require('node:assert/strict');
const read = path => require('node:fs').readFileSync('luci-app-nikki-unblock/' + path, 'utf8');
const www = path => read('root/www/' + path);
const cgi = '/cgi-bin/nikki-unblock';
const luci = '/cgi-bin/luci/admin/services/nikki-unblock';
const view = read('htdocs/luci-static/resources/view/nikki-unblock/app.js');
const errors = [];
let last;
const rules = [
  { type:'DOMAIN-SUFFIX', matcher:'example.com', node:'PROXY', idx:0 },
  { type:'IP-CIDR', matcher:'192.0.2.0/24', node:'DIRECT', idx:1 },
  { type:'GEOSITE', matcher:'sample', node:'PROXY', idx:2 },
  { type:'DOMAIN', matcher:'two.example.com', node:'DIRECT', idx:3 },
  { type:'IP-CIDR6', matcher:'2001:db8::/32', node:'Other', idx:4 }
];
const server = require('node:http').createServer(async (req, res) => {
  const { pathname, searchParams } = new URL(req.url, 'http://localhost');
  const api = searchParams.get('api');
  if (['/nikki','/unblock'].includes(pathname)) {
    res.writeHead(301, {Location:pathname + '/'}).end();
    return;
  }
  if (req.method === 'POST'){
    let body = '';
    for await (const chunk of req) body += chunk;
    last = Object.fromEntries(new URLSearchParams(body));
    const reply = JSON.stringify({ok:last.domain !== 'error.test', dup:last.domain === 'old.test'});
    if (last.action === 'add'){
      server.emit('add-ready', () => res.end(reply));
    }
    else res.end(reply);
    return;
  }
  if (api){
    const fixtures = {config:{nikki:1,zapret2:1}, list:rules, iplist:[], presets:[], nodes:[],
      z2status:{present:1}, z2hosts:{user:[],auto:[],exclude:[]}, z2presets:[]};
    return res.end(JSON.stringify(fixtures[api] || {}));
  }
  if (/^\/nikki-unblock\/app\.(css|js)$/.test(pathname)){
    res.setHeader('Content-Type', pathname.endsWith('css') ? 'text/css' : 'text/javascript');
    return res.end(www(pathname));
  }
  res.setHeader('Content-Type','text/html;charset=utf-8');
  if (pathname === luci) return res.end(`<body style="margin:0"><script>
    const L={env:{}}, view={extend:x=>x}, E=(tag,attrs)=>Object.assign(document.createElement(tag),attrs);
    document.body.append((function(){${view}})().render())</script>`);
  if (pathname === cgi) return res.end(www('nikki-unblock/app.html'));
  if (['/nikki/','/unblock/'].includes(pathname)) return res.end(www(pathname+'index.html'));
  res.writeHead(404).end();
});

server.listen(0,'127.0.0.1', async () => {
  let browser;
  try {
    browser = await chromium.launch({executablePath:process.env.CHROMIUM});
    const base = 'http://127.0.0.1:'+server.address().port;
    for (const width of [320,390,1366]){
      const page = await browser.newPage({viewport:{width,height:800},colorScheme:width===390?'dark':'light'});
      page.setDefaultTimeout(3000);
      page.on('pageerror', e => errors.push(e.stack));
      await page.goto(base+'/unblock');
      await page.waitForURL(base+cgi+'?page=unblock');
      await page.waitForSelector('#domain');
      await page.press('#kioskHead [data-lang=en]', 'Enter');
      assert.equal(await page.title(), 'Unblock a site');
      await page.press('#kioskHead [data-lang=ru]', 'Space');
      assert.equal(await page.locator('.tabs:visible,.view:visible').count(),0);
      for (const [site,state] of [['bad','error'],['https://example.com/a?q=b','success'],['old.test','duplicate'],['error.test','error']]){
        const pending = site==='bad' ? null : new Promise(resolve => {
          server.once('add-ready', resolve);
        });
        await page.fill('#domain',site);
        await page.keyboard.press('Enter');
        if(site!=='bad'){
          await page.waitForSelector('[data-state=busy]');
          const finishAdd = await pending;
          finishAdd();
        }
        await page.waitForSelector('[data-state='+state+']');
        if(state==='success') assert.equal(last.domain,'example.com');
      }
      await page.keyboard.press('Tab');
      assert.equal(await page.evaluate(()=>document.activeElement.id),'addBtn');
      await page.press('#extras summary','Enter');
      await page.waitForSelector('#view-domains');
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      // Delay the catalog until after keyboard interaction with the manual list.
      let releaseCatalog;
      const catalog = new Promise(resolve => { releaseCatalog = resolve; });
      await page.route(/\?api=presets$/, async route => {
        await catalog;
        await route.fulfill({json:[{id:'sample', name:'Sample', geosite:'sample'}]});
      });
      for(const path of ['/nikki',luci]){
        await page.goto(base+path);
        if(path!==luci) await page.waitForURL(base+cgi);
        const frame = path===luci ? page.frames()[1] : page.mainFrame();
        await frame.waitForSelector('body:not(.starting)');
        if(path===luci) assert(await frame.locator('body.embedded').count());
        await frame.press('[data-mode=advanced]','Enter');
        if(path!==luci){
          const states = await frame.evaluate(() => {
            const saved = RULES;
            try {
              const app = {id:'youtube-app', domains:['youtubei.googleapis.com']};
              const full = {id:'youtube', geosite:'youtube'};
              const item = {type:'DOMAIN-SUFFIX', matcher:app.domains[0], node:'DIRECT', enabled:'1', src:app.id};
              RULES = [item,{type:'GEOSITE', matcher:'youtube', node:'UNBLOCK', src:full.id}];
              const before = [presetState(app).part, presetState(full).part];
              item.node = 'UNBLOCK';
              return [...before, presetState(app).part, presetState(full).part];
            } finally { RULES = saved; }
          });
          assert.deepEqual(states,[true,true,false,false]);
          const order = () => frame.locator('#list li.domain-rule:visible').evaluateAll(
            rows => rows.map(row => Number(row.dataset.idx)));
          const pick = frame.locator('#list .pick[data-key="3"]');
          await pick.waitFor();
          assert.deepEqual(await order(),[3,2,0,4,1]);
          assert.equal(await frame.locator('#modeToggle,#bulkWrap,#saveList,#cancelList').count(),0);
          await pick.press('Space');
          releaseCatalog();
          await frame.waitForSelector('#presets .pcard');
          assert.deepEqual(await order(),[3,0,4,1]);
          assert(await pick.isChecked());
          assert(await pick.evaluate(el => el === document.activeElement));
          const filter = frame.locator('#fltList'), all = frame.locator('#fallList');
          await filter.fill('*EXAMPLE.COM');
          assert.deepEqual(await order(),[3,0]);
          assert(await all.evaluate(el => el.indeterminate));
          await all.check();
          assert.equal(await frame.locator('#list .pick:checked').count(),2);
          await filter.fill('absent.invalid');
          assert.deepEqual(await order(),[]);
          assert(!await all.isChecked());
          assert(await frame.isDisabled('#fdelList'));
          await filter.fill('example.com');
          await all.check();
          assert.equal(await frame.locator('#list .pick:checked').count(),2);
          await filter.fill('');
          assert.deepEqual(await frame.evaluate(() => RULES.map(x => x.idx)),[0,1,2,3,4]);
        }
        let count = 0;
        for(const engine of await frame.locator('.tab-top').all()){
          await engine.press('Space');
          for(const tab of await frame.locator('.tab:visible').all()){
            await tab.press('Enter');
            const id = await tab.getAttribute('data-view');
            await frame.waitForSelector('#view-'+id+'.active');
            count++;
            const overflow = await frame.evaluate(()=> document.documentElement.scrollWidth>innerWidth &&
              [...document.querySelectorAll('*')].filter(el=>el.getBoundingClientRect().right>innerWidth+1).slice(0,5).map(el=>el.id||el.className));
            if(overflow) errors.push([width,path,id,overflow]);
          }
        }
        assert.equal(count,10);
      }
      await page.close();
      console.log(width,'checked');
    }
    assert.deepEqual(errors,[]);
  } finally { await browser?.close(); server.close(); }
});
