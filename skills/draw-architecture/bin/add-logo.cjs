#!/usr/bin/env node
// Adds or replaces a logo in logos/registry.json. The mark keeps its brand colours, is scaled to a
// 24-unit square and weighed so every logo carries about the same ink; a one-ink copy is stored beside
// it for a theme where the colours do not read on the card.
// Usage: node bin/add-logo.cjs <id> <file.svg> --title "Name" --source <where> --license <licence>
//          [--hex RRGGBB] [--aliases "Name,Other name"]
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const TARGET = 0.36;
const MIN_SCALE = 0.7;
const MAX_WEIGHT = 1.2;
const VISIBLE = 2;
// visibility, not WCAG's 3:1: a sheet prints the name beside each logo, and 3:1 would grey dbt's orange and BigQuery's blue.
// share of ink that must read; below it the theme draws the one-ink copy
const READS = 1 / 3;
const CARDS = { light: '#ffffff', dark: '#1c1d20' }; // kit/sheet.css --card per theme
const regPath = path.join(__dirname, '..', 'logos', 'registry.json');

const args = process.argv.slice(2);
const flag = name => { const i = args.indexOf(`--${name}`); return i >= 0 ? args[i + 1] : undefined; };
const [id, file] = args;
if (!id || !file || !flag('title') || !flag('source') || !flag('license')) {
  console.error('usage: node bin/add-logo.cjs <id> <file.svg> --title "Name" --source <where> --license <licence> [--hex RRGGBB] [--aliases "A,B"]');
  process.exit(2);
}

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.setContent('<!doctype html><body></body>');
  const out = await page.evaluate(async ({ svgText, id, hex, TARGET, MIN_SCALE, MAX_WEIGHT, CARDS, VISIBLE, READS }) => {
    const NS = 'http://www.w3.org/2000/svg';
    const parse = () => new DOMParser().parseFromString(svgText, 'image/svg+xml').documentElement;
    const strip = root => {
      // a product icon paints by class in a <style> block: inline each class's paint as attributes first
      const rules = {};
      for (const st of root.querySelectorAll('style')) for (const [, sel, body] of st.textContent.matchAll(/([^{}]+)\{([^}]*)\}/g)) {
        const props = Object.fromEntries(body.split(';').map(p => p.split(':').map(v => v.trim())).filter(p => p.length === 2 && /^(fill|stroke|fill-rule|stroke-width)$/.test(p[0])));
        for (const c of sel.split(',')) Object.assign((rules[c.trim().replace(/^\./, '')] ??= {}), props);
      }
      for (const n of root.querySelectorAll('[class]')) for (const c of n.getAttribute('class').split(/\s+/)) for (const [k, v] of Object.entries(rules[c] ?? {})) if (!n.hasAttribute(k)) n.setAttribute(k, v);
      // masks, clip paths and filters stay: they draw the mark, and their ids are prefixed like a gradient's
      root.querySelectorAll('title, desc, metadata, style, script').forEach(n => n.remove());
      // an invisible shape (a product icon's bounding square) would pick up the emboldening stroke
      root.querySelectorAll('[fill="none"]:not([stroke]):not(g):not(svg)').forEach(n => { if (!n.closest('mask, clipPath')) n.remove(); });
      for (const n of root.querySelectorAll('*')) {
        for (const a of ['style', 'class']) n.removeAttribute(a);
        for (const a of [...n.attributes]) if (a.name.includes(':') && a.name !== 'xlink:href') n.removeAttribute(a.name);
      }
      return root;
    };
    const prefix = (root, pre) => {
      for (const n of root.querySelectorAll('[id]')) n.id = `${pre}${n.id}`;
      for (const n of root.querySelectorAll('*')) {
        for (const a of ['fill', 'stroke', 'mask', 'clip-path', 'filter']) if (n.hasAttribute(a)) n.setAttribute(a, n.getAttribute(a).replace(/url\(#([^)]+)\)/, `url(#${pre}$1)`));
        for (const a of ['href', 'xlink:href']) if (n.getAttribute(a)?.startsWith('#')) n.setAttribute(a, `#${pre}${n.getAttribute(a).slice(1)}`);
      }
    };
    const effect = n => !!n.closest('mask, clipPath, filter'); // paint inside these shapes the mark, it is not the mark's ink
    const inner = root => [...root.childNodes].map(n => new XMLSerializer().serializeToString(n)).join('').replace(/ xmlns="[^"]*"/g, '').replace(/\s+/g, ' ').trim();

    const colour = strip(parse());
    if (colour.nodeName !== 'svg') throw new Error('not an SVG file');
    prefix(colour, `${id}-`);
    const rootFill = colour.getAttribute('fill') === 'none' ? 'none' : hex ? `#${hex}` : 'currentColor';
    const mono = strip(parse());
    mono.querySelectorAll('linearGradient, radialGradient').forEach(n => n.remove());
    prefix(mono, `${id}-m-`);
    const paint = v => (v && v !== 'none' ? 'currentColor' : v);
    for (const n of mono.querySelectorAll('*')) {
      if (effect(n)) continue;
      if (n.hasAttribute('fill')) n.setAttribute('fill', paint(n.getAttribute('fill')));
      if (n.hasAttribute('stroke')) n.setAttribute('stroke', paint(n.getAttribute('stroke')));
    }
    const monoFill = mono.getAttribute('fill') === 'none' ? 'none' : 'currentColor';
    const vb = colour.getAttribute('viewBox') ?? `0 0 ${parseFloat(colour.getAttribute('width'))} ${parseFloat(colour.getAttribute('height'))}`;
    const colourInner = inner(colour), monoInner = inner(mono);
    const outlined = colour.cloneNode(true);
    for (const n of outlined.querySelectorAll('path, rect, circle, ellipse, polygon, polyline')) {
      if (effect(n)) continue;
      const f = n.getAttribute('fill');
      if (!n.hasAttribute('stroke') && f && f !== 'none') n.setAttribute('stroke', f);
    }
    const outlinedInner = inner(outlined);
    const multi = !hex && /fill="(?!none|currentColor)[^"]+"|stroke="(?!none|currentColor)[^"]+"|Gradient/.test(colourInner);

    const probe = document.createElementNS(NS, 'svg');
    probe.setAttribute('viewBox', vb);
    const g = document.createElementNS(NS, 'g');
    g.innerHTML = monoInner;
    probe.appendChild(g); document.body.appendChild(probe);
    const box = g.getBBox();
    let b = { x: box.x, y: box.y, width: box.width, height: box.height };
    const r = v => Math.round(v * 1e4) / 1e4;
    const wrap = (s, w, fill, body, strokeColour) => {
      const k = ((24 - w) / Math.max(b.width, b.height)) * s; // a stroke of w units stays inside the square
      const tx = 12 - (b.x + b.width / 2) * k, ty = 12 - (b.y + b.height / 2) * k;
      const stroke = w ? `${strokeColour ? ` stroke="${strokeColour}"` : ''} stroke-width="${r(w / k)}" stroke-linejoin="round"` : '';
      return `<g fill="${fill}"${stroke} transform="matrix(${r(k)} 0 0 ${r(k)} ${r(tx)} ${r(ty)})">${body}</g>`;
    };
    const colourBody = (s, w) => (multi && w ? wrap(s, w, rootFill, outlinedInner, null) : wrap(s, w, rootFill, colourInner, hex ? `#${hex}` : 'currentColor'));
    const monoBody = (s, w) => wrap(s, w, monoFill, monoInner, 'currentColor');
    const raster = async (svgBody, bg) => {
      const svg = `<svg xmlns="${NS}" viewBox="0 0 24 24" width="240" height="240" style="color:black">${svgBody}</svg>`;
      const img = new Image();
      img.src = 'data:image/svg+xml;base64,' + btoa(unescape(encodeURIComponent(svg)));
      await img.decode();
      const c = document.createElement('canvas'); c.width = c.height = 240;
      const x = c.getContext('2d');
      if (bg) { x.fillStyle = bg; x.fillRect(0, 0, 240, 240); }
      x.drawImage(img, 0, 0);
      return x.getImageData(0, 0, 240, 240).data;
    };
    // the ink a raster shows: a mask or a clip path can hide much of the shapes' box
    {
      const d = await raster(colourBody(1, 0));
      let x0 = 240, y0 = 240, x1 = -1, y1 = -1;
      for (let i = 0; i < 240 * 240; i++) if (d[i * 4 + 3] > 16) { const x = i % 240, y = (i / 240) | 0; x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
      if (x1 >= 0) {
        const k = 24 / Math.max(b.width, b.height), tx = 12 - (b.x + b.width / 2) * k, ty = 12 - (b.y + b.height / 2) * k;
        b = { x: (x0 / 10 - tx) / k, y: (y0 / 10 - ty) / k, width: (x1 + 1 - x0) / 10 / k, height: (y1 + 1 - y0) / 10 / k };
      }
    }
    const coverage = async body => { const d = await raster(body); let ink = 0; for (let i = 3; i < d.length; i += 4) ink += d[i] / 255; return ink / (240 * 240); };
    const full = await coverage(colourBody(1, 0));
    const scale = Math.max(MIN_SCALE, Math.min(1, Math.sqrt(TARGET / full)));
    let weight = 0;
    if (full < 0.8 * TARGET) {
      for (let w = 0.2; w <= MAX_WEIGHT + 1e-9; w += 0.2) { weight = Math.round(w * 10) / 10; if (await coverage(colourBody(1, weight)) >= 0.8 * TARGET) break; }
    }
    const lum = (r8, g8, b8) => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r8) + 0.7152 * f(g8) + 0.0722 * f(b8); };
    const hexRgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
    const themes = {};
    const ink = await raster(colourBody(scale, weight));
    for (const [theme, bg] of Object.entries(CARDS)) {
      const Lb = lum(...hexRgb(bg));
      const d = await raster(colourBody(scale, weight), bg);
      let n = 0, ok = 0;
      for (let i = 0; i < d.length; i += 4) {
        if (ink[i + 3] < 128) continue;
        n++;
        const L = lum(d[i], d[i + 1], d[i + 2]);
        if ((Math.max(L, Lb) + 0.05) / (Math.min(L, Lb) + 0.05) >= VISIBLE) ok++;
      }
      themes[theme] = { share: ok / n, use: ok / n >= READS ? 'colour' : 'mono' };
    }
    return { body: colourBody(scale, weight), mono: monoBody(scale, weight), full, scale, weight, coverage: await coverage(colourBody(scale, weight)), themes, multi };
  }, { svgText: fs.readFileSync(file, 'utf8'), id, hex: flag('hex'), TARGET, MIN_SCALE, MAX_WEIGHT, CARDS, VISIBLE, READS });
  await browser.close();

  const reg = fs.existsSync(regPath) ? JSON.parse(fs.readFileSync(regPath, 'utf8')) : { logos: {} };
  // a bare hex of digits reads as an issue number to the generic-content guard, so colours go in rgb()
  const rgb = svg => svg.replace(/#([0-9a-f]{6}|[0-9a-f]{3})(?![\w-])/gi, (_, h) => {
    const x = h.length === 3 ? [...h].map(c => c + c).join('') : h;
    return `rgb(${[0, 2, 4].map(i => parseInt(x.slice(i, i + 2), 16)).join(', ')})`;
  });
  out.body = rgb(out.body); out.mono = rgb(out.mono);
  reg.target_coverage = TARGET;
  reg.logos[id] = {
    title: flag('title'),
    aliases: (flag('aliases') ?? flag('title')).split(',').map(s => s.trim()).filter(Boolean),
    source: flag('source'), license: flag('license'),
    coverage: Math.round(out.coverage * 1000) / 1000, scale: Math.round(out.scale * 1000) / 1000, weight: out.weight,
    light: out.themes.light.use, dark: out.themes.dark.use,
    body: out.body, mono: out.mono,
  };
  reg.logos = Object.fromEntries(Object.entries(reg.logos).sort(([a], [b]) => a.localeCompare(b)));
  fs.writeFileSync(regPath, JSON.stringify(reg, null, 1) + '\n');
  const pct = v => `${Math.round(v * 100)}%`;
  console.log(`${id}: ${out.multi ? 'multi-colour' : 'one colour'}; ink ${pct(out.full)} at full size, scale ${out.scale.toFixed(2)}, weight ${out.weight}, ink now ${pct(out.coverage)}; reads at ${VISIBLE}:1 on light ${pct(out.themes.light.share)} (${out.themes.light.use}), on dark ${pct(out.themes.dark.share)} (${out.themes.dark.use})`);
})().catch(e => { console.error(e.message); process.exit(1); });
