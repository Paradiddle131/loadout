// Checks a dashboard page: each view loads without script errors, tab clicks read no data again,
// and nothing in the top bar moves between tabs, with real scrollbars, on a short and a tall window.
//   node check.cjs <site dir> [--views a,b] [--width 1280] [--shots <dir>]
// Serves <site dir> on localhost. Set CDN_FILE to a local copy of the chart library when the CDN is unreachable.
const { chromium } = require('playwright'); const http = require('http'); const fs = require('fs'); const path = require('path');
const [dir, ...rest] = process.argv.slice(2), opt = k => { const i = rest.indexOf('--' + k); return i < 0 ? null : rest[i + 1]; };
const srv = http.createServer((q, r) => fs.readFile(path.join(dir, decodeURIComponent(q.url.split('?')[0])), (e, b) => { r.writeHead(e ? 404 : 200); r.end(e ? '' : b); })).listen(0);
(async () => {
  const b = await chromium.launch({ ignoreDefaultArgs: ['--hide-scrollbars'] }), p = await b.newPage({ viewport: { width: +(opt('width') || 1280), height: 900 } });
  const problems = [], reads = [];
  p.on('pageerror', e => problems.push('script error: ' + e.message));
  p.on('request', q => /\.(json|csv)$/.test(q.url()) && reads.push(q.url()));
  if (process.env.CDN_FILE) await p.route(/cdnjs|jsdelivr|unpkg/, r => r.fulfill({ body: fs.readFileSync(process.env.CDN_FILE), contentType: 'text/javascript' }));
  const base = `http://localhost:${srv.address().port}/index.html`, shots = opt('shots');
  if (shots) fs.mkdirSync(shots, { recursive: true });
  for (const v of (opt('views') || '').split(',')) {
    await p.goto(v ? `${base}#${v}` : base); await p.waitForTimeout(2000);
    if (shots) await p.screenshot({ path: path.join(shots, (v || 'index') + '.png'), fullPage: true });
  }
  const tabs = await p.$$('nav a'), before = reads.length;
  for (let i = 0; i < 3; i++) for (const t of tabs) { await t.click(); await p.waitForTimeout(150); }
  if (reads.length > before) problems.push(`tab clicks read ${reads.length - before} files again`);
  const bar = () => p.evaluate(() => { const top = document.querySelector('header') || document.querySelector('nav').parentElement;
    return [top, ...top.querySelectorAll('*')].filter(e => e.offsetParent || e === top).map((e, i) => { const r = e.getBoundingClientRect();
      return `${i}:${e.id || e.className || e.tagName} ` + (e.children.length ? [r.x, r.y, r.width, r.height] : [r.x, r.y, r.height]).map(Math.round); }); });
  for (const h of [700, 1400]) {
    await p.setViewportSize({ width: +(opt('width') || 1280), height: h }); let first = null;
    for (const t of tabs) { await t.click(); await p.waitForTimeout(400); const now = await bar();
      if (!first) first = now; else now.forEach((x, i) => x !== first[i] && problems.push(`top bar moves at height ${h}: ${first[i]} -> ${x}`)); }
  }
  console.log(problems.concat(`${problems.length} problems`).join('\n'));
  await b.close(); srv.close(); process.exit(problems.length ? 1 : 0);
})();
