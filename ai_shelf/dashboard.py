"""Render the report as a single self-contained HTML dashboard (no external files)."""

from __future__ import annotations

import html
import json
from pathlib import Path

TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
.viz-root {
  color-scheme: light;
  --page: #f9f9f9; --surface-1: #ffffff; --text-primary: #191919; --text-secondary: #666666;
  --grid: #e7e7e7; --axis: #c2c2c2; --border: rgba(11,11,11,0.10);
  --series-1: #257de0; --series-2: #f47230; --muted-bar: #c2c2c2;
  --pos: #257de0; --neu: #c2c2c2; --neg: #ec4647;
  --banner-bg: #fff4d6; --banner-ink: #5c4300;
}
@media (prefers-color-scheme: dark) {
  :root:where(:not([data-theme="light"])) .viz-root {
    color-scheme: dark;
    --page: #0b0b0b; --surface-1: #191919; --text-primary: #efefef; --text-secondary: #9c9c9c;
    --grid: #303030; --axis: #474747; --border: rgba(255,255,255,0.10);
    --series-1: #338ced; --series-2: #e76624; --muted-bar: #474747;
    --pos: #338ced; --neu: #474747; --neg: #eb6263;
    --banner-bg: #3a2f10; --banner-ink: #f5dc9a;
  }
}
:root[data-theme="dark"] .viz-root {
  color-scheme: dark;
  --page: #0b0b0b; --surface-1: #191919; --text-primary: #efefef; --text-secondary: #9c9c9c;
  --grid: #303030; --axis: #474747; --border: rgba(255,255,255,0.10);
  --series-1: #338ced; --series-2: #e76624; --muted-bar: #474747;
  --pos: #338ced; --neu: #474747; --neg: #eb6263;
  --banner-bg: #3a2f10; --banner-ink: #f5dc9a;
}
* { box-sizing: border-box; }
html, body { margin: 0; }
.viz-root { background: var(--page); color: var(--text-primary); min-height: 100vh;
  font-family: system-ui, -apple-system, "Segoe UI", sans-serif; font-size: 14px; line-height: 1.45; }
.wrap { max-width: 1120px; margin: 0 auto; padding: 28px 20px 60px; }
header { display: flex; justify-content: space-between; gap: 16px; align-items: flex-start; flex-wrap: wrap; }
h1 { font-size: 26px; margin: 0 0 4px; letter-spacing: -0.01em; }
h2 { font-size: 17px; margin: 0 0 4px; }
.sub { color: var(--text-secondary); margin: 0; }
.meta { color: var(--text-secondary); font-size: 12.5px; margin-top: 8px; }
.banner { background: var(--banner-bg); color: var(--banner-ink); border-radius: 8px; padding: 10px 14px;
  margin: 18px 0 0; font-size: 13.5px; }
.banner strong { font-weight: 650; }
button.theme { background: var(--surface-1); color: var(--text-primary); border: 1px solid var(--border);
  border-radius: 8px; padding: 6px 12px; font: inherit; font-size: 13px; cursor: pointer; }
.grid { display: grid; gap: 16px; margin-top: 16px; }
.g2 { grid-template-columns: 1fr 1fr; }
@media (max-width: 860px) { .g2 { grid-template-columns: 1fr; } }
.card { background: var(--surface-1); border: 1px solid var(--border); border-radius: 12px; padding: 18px 18px 14px; min-width: 0; }
.card .sub { font-size: 13px; margin-bottom: 12px; }
.tiles { display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; margin-top: 18px; }
@media (max-width: 860px) { .tiles { grid-template-columns: repeat(2, 1fr); } }
.tile { background: var(--surface-1); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px; }
.tile .label { color: var(--text-secondary); font-size: 12.5px; }
.tile .value { font-size: 28px; font-weight: 650; margin-top: 2px; letter-spacing: -0.01em; }
.tile .note { color: var(--text-secondary); font-size: 12px; }
.legend { display: flex; gap: 16px; flex-wrap: wrap; font-size: 12.5px; color: var(--text-secondary); margin-bottom: 6px; }
.legend span { display: inline-flex; align-items: center; gap: 6px; }
.sw { width: 10px; height: 10px; border-radius: 2px; display: inline-block; }
svg text { font-family: inherit; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th { text-align: left; color: var(--text-secondary); font-weight: 500; font-size: 12px; padding: 6px 8px;
  border-bottom: 1px solid var(--axis); white-space: nowrap; }
td { padding: 7px 8px; border-bottom: 1px solid var(--grid); vertical-align: top; font-variant-numeric: tabular-nums; }
td.num, th.num { text-align: right; }
.heat td.cell { text-align: center; font-weight: 500; min-width: 54px; border: 2px solid var(--surface-1); border-radius: 4px; cursor: default; }
.heat th.col { text-align: center; }
.heat tr.target td:first-child { font-weight: 650; }
.heat td:first-child, .nw { white-space: nowrap; }
.scroll { overflow-x: auto; }
.inbar { height: 8px; border-radius: 0 4px 4px 0; background: var(--series-1); min-width: 2px; }
.inbar.muted { background: var(--muted-bar); }
.barcell { display: flex; align-items: center; gap: 8px; }
.barcell .track { flex: 1; min-width: 60px; }
ul.actions { margin: 0; padding-left: 18px; }
ul.actions li { margin-bottom: 3px; }
.chip { display: inline-block; font-size: 11.5px; padding: 1px 7px; margin: 1px 3px 1px 0; border-radius: 10px;
  border: 1px solid var(--border); color: var(--text-secondary); }
.stack { display: flex; height: 22px; gap: 2px; margin: 8px 0 6px; }
.stack div { height: 100%; }
.stack div:first-child { border-radius: 4px 0 0 4px; }
.stack div:last-child { border-radius: 0 4px 4px 0; }
.terms { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 10px; }
.terms h3, .card h3 { font-size: 13px; margin: 8px 0 4px; color: var(--text-secondary); font-weight: 500; }
details { margin-top: 8px; font-size: 13px; }
summary { cursor: pointer; color: var(--text-secondary); }
.example { border-top: 1px solid var(--grid); padding: 10px 0; }
.example .q { font-weight: 550; }
.small { font-size: 12.5px; color: var(--text-secondary); }
footer { margin-top: 28px; color: var(--text-secondary); font-size: 12.5px; }
#tip { position: fixed; z-index: 10; pointer-events: none; background: var(--surface-1); color: var(--text-primary);
  border: 1px solid var(--border); box-shadow: 0 4px 16px rgba(0,0,0,.12); border-radius: 8px; padding: 8px 10px;
  font-size: 12.5px; max-width: 280px; }
#tip b { font-weight: 650; }
</style>
</head>
<body>
<div class="viz-root">
<div class="wrap">
  <header>
    <div>
      <h1 id="title"></h1>
      <p class="sub" id="subtitle"></p>
      <div class="meta" id="meta"></div>
    </div>
    <button class="theme" id="themeBtn" type="button">Toggle dark mode</button>
  </header>
  <div id="banner"></div>

  <div class="tiles" id="tiles"></div>

  <div class="grid g2">
    <section class="card">
      <h2>Who AI recommends</h2>
      <p class="sub">Share of unbranded shopper questions where each brand is named</p>
      <div id="brandBars"></div>
      <details><summary>Data table</summary><div class="scroll" id="brandTable"></div></details>
    </section>
    <section class="card">
      <h2>Visibility by market</h2>
      <p class="sub">Mention rate (%) by brand and market. Stronger blue means named more often.</p>
      <div class="scroll" id="heat"></div>
    </section>
  </div>

  <div class="grid g2">
    <section class="card">
      <h2>By AI assistant</h2>
      <p class="sub" id="provSub"></p>
      <div class="legend" id="provLegend"></div>
      <div id="provBars"></div>
    </section>
    <section class="card">
      <h2>By shopper intent</h2>
      <p class="sub" id="intentSub"></p>
      <div class="legend" id="intentLegend"></div>
      <div id="intentBars"></div>
    </section>
  </div>

  <div class="grid">
    <section class="card">
      <h2>Prioritised opportunities</h2>
      <p class="sub">Market and intent combinations where competitors are named more often, ranked by gap × demand × commercial value</p>
      <div class="scroll" id="opps"></div>
    </section>
  </div>

  <div class="grid g2">
    <section class="card">
      <h2>Sources AI cites</h2>
      <p class="sub">Most-cited domains in unbranded answers, and how often the target brand is named when each one is cited</p>
      <div class="scroll" id="cites"></div>
    </section>
    <section class="card">
      <h2>How AI describes the brand</h2>
      <p class="sub" id="percSub"></p>
      <div id="perception"></div>
    </section>
  </div>

  <div class="grid">
    <section class="card">
      <h2>Structured data audit</h2>
      <p class="sub">schema.org Product fields found on audited product pages. AI shopping answers rely on this data.</p>
      <div class="scroll" id="audit"></div>
    </section>
  </div>

  <div class="grid">
    <section class="card">
      <h2>Example answers where the brand was missing</h2>
      <p class="sub">Unbranded questions where competitors were named but the target was not</p>
      <div id="examples"></div>
    </section>
  </div>

  <footer id="footer"></footer>
</div>
<div id="tip" hidden></div>
</div>

<script id="report-data" type="application/json">__DATA__</script>
<script>
(function () {
const R = JSON.parse(document.getElementById('report-data').textContent);
const T = R.target;
const NS = 'http://www.w3.org/2000/svg';
const root = document.querySelector('.viz-root');
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const f1 = v => v == null ? '–' : (Math.round(v * 10) / 10).toLocaleString('en-GB');
const pct = v => v == null ? '–' : f1(v) + '%';
const cssv = n => getComputedStyle(root).getPropertyValue(n).trim();
const isDark = () => {
  const t = document.documentElement.dataset.theme;
  return t ? t === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
};

// ---------- tooltip ----------
const tip = document.getElementById('tip');
function showTip(e, h) { tip.innerHTML = h; tip.hidden = false; moveTip(e); }
function moveTip(e) {
  const pad = 14; const r = tip.getBoundingClientRect();
  let x = e.clientX + pad, y = e.clientY + pad;
  if (x + r.width > innerWidth - 8) x = e.clientX - r.width - pad;
  if (y + r.height > innerHeight - 8) y = e.clientY - r.height - pad;
  tip.style.left = x + 'px'; tip.style.top = y + 'px';
}
function hideTip() { tip.hidden = true; }
function bindTip(node, h) {
  node.addEventListener('mouseenter', e => showTip(e, h));
  node.addEventListener('mousemove', moveTip);
  node.addEventListener('mouseleave', hideTip);
}

function svgEl(tag, attrs, parent) {
  const n = document.createElementNS(NS, tag);
  for (const k in attrs) n.setAttribute(k, attrs[k]);
  if (parent) parent.appendChild(n);
  return n;
}
function barPath(x0, y, w, h) {
  const r = Math.max(0, Math.min(4, w / 2, h / 2));
  const x1 = x0 + w;
  return `M${x0},${y} H${x1 - r} Q${x1},${y} ${x1},${y + r} V${y + h - r} Q${x1},${y + h} ${x1 - r},${y + h} H${x0} Z`;
}

// ---------- horizontal bars (one or two series) ----------
function hbars(container, cats, series, opts = {}) {
  container.innerHTML = '';
  const W = Math.max(320, container.clientWidth);
  const labelW = Math.min(opts.labelW || 150, W * 0.38);
  const valueW = 46, barH = 14, gap = 2;
  const groupH = series.length * barH + (series.length - 1) * gap;
  const rowH = groupH + (series.length > 1 ? 16 : 12);
  const top = 4, axisH = 22;
  const H = top + cats.length * rowH + axisH;
  const plotW = W - labelW - valueW;
  const max = opts.max || 100;
  const x = v => labelW + (v / max) * plotW;
  const svg = svgEl('svg', { width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: 'img',
    'aria-label': opts.aria || 'Bar chart' }, container);
  const ticks = [0, 25, 50, 75, 100].filter(t => t <= max);
  ticks.forEach(t => {
    svgEl('line', { x1: x(t), x2: x(t), y1: top, y2: H - axisH, stroke: t === 0 ? cssv('--axis') : cssv('--grid'), 'stroke-width': 1 }, svg);
    const tx = svgEl('text', { x: x(t), y: H - 6, 'text-anchor': 'middle', 'font-size': 11, fill: cssv('--text-secondary') }, svg);
    tx.textContent = t + '%';
  });
  cats.forEach((c, i) => {
    const y0 = top + i * rowH + (rowH - groupH) / 2;
    const lab = svgEl('text', { x: labelW - 10, y: y0 + groupH / 2 + 4, 'text-anchor': 'end', 'font-size': 12.5,
      fill: cssv('--text-primary'), 'font-weight': c.bold ? 650 : 400 }, svg);
    lab.textContent = c.label.length > 24 ? c.label.slice(0, 23) + '…' : c.label;
    series.forEach((s, j) => {
      const v = c.values[j] || 0;
      const y = y0 + j * (barH + gap);
      const color = (c.colors && c.colors[j]) || s.color;
      svgEl('path', { d: barPath(x(0), y, Math.max(1, x(v) - x(0)), barH), fill: color }, svg);
      const vt = svgEl('text', { x: x(v) + 6, y: y + barH - 3, 'font-size': 11.5, fill: cssv('--text-secondary') }, svg);
      vt.textContent = pct(v);
    });
    const hit = svgEl('rect', { x: 0, y: top + i * rowH, width: W, height: rowH, fill: 'transparent' }, svg);
    if (c.tip) bindTip(hit, c.tip);
  });
}

function legend(el, series) {
  el.innerHTML = series.map(s => `<span><i class="sw" style="background:${s.color}"></i>${esc(s.name)}</span>`).join('');
}

// ---------- header ----------
function header() {
  document.getElementById('title').textContent = `AI Shelf: ${T}`;
  document.getElementById('subtitle').textContent = `How ${T} shows up when shoppers ask AI assistants for advice`;
  const m = R.meta, c = R.counts;
  const date = m.last_answer ? new Date(m.last_answer).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : '';
  document.getElementById('meta').textContent =
    `${c.headline_responses + c.branded_responses} answers · ${m.prompts} prompts · ${Object.keys(R.by_market).length} market${Object.keys(R.by_market).length === 1 ? '' : 's'} · ` +
    `${Object.keys(R.providers).length} AI assistants · competitors: ${R.competitors.length}` + (date ? ` · collected ${date}` : '') +
    (m.capture === 'manual' ? ' · answers copied from the consumer apps' : '') +
    (c.errors ? ` · ${c.errors} failed calls excluded` : '');
  if (m.is_sample) {
    document.getElementById('banner').innerHTML = `<div class="banner"><strong>Demo data.</strong> Fictional brands and synthetic answers, generated to show how the tool works. These numbers are not a measurement of any real brand. Run <code>python -m ai_shelf run</code> with your API keys for real results.</div>`;
  }
}

// ---------- KPI tiles ----------
function tiles() {
  const s = R.summary;
  const t = s.find(r => r.brand === T);
  const ranked = [...s].sort((a, b) => b.mention_rate - a.mention_rate);
  const rank = ranked.findIndex(r => r.brand === T) + 1;
  const leader = ranked[0];
  const items = [
    ['Mention rate', pct(t.mention_rate), 'of unbranded answers name the brand'],
    ['Rank vs competitors', `#${rank} of ${s.length}`, rank === 1 ? 'most-named brand' : `leader: ${leader.brand} (${pct(leader.mention_rate)})`],
    ['Share of voice', pct(t.share_of_voice), 'of all brand mentions'],
    ['Named in top 3', pct(t.top3_rate), 'of unbranded answers'],
    ['Average position', t.avg_position == null ? '–' : f1(t.avg_position), 'when named (1 = first)'],
  ];
  document.getElementById('tiles').innerHTML = items.map(([l, v, n]) =>
    `<div class="tile"><div class="label">${esc(l)}</div><div class="value">${esc(v)}</div><div class="note">${esc(n)}</div></div>`).join('');
}

// ---------- brand bars ----------
function brandBars() {
  const rows = [...R.summary].sort((a, b) => b.mention_rate - a.mention_rate);
  const cats = rows.map(r => ({
    label: r.brand, bold: r.brand === T, values: [r.mention_rate],
    colors: [r.brand === T ? cssv('--series-1') : cssv('--muted-bar')],
    tip: `<b>${esc(r.brand)}</b><br>Mention rate: ${pct(r.mention_rate)}<br>Share of voice: ${pct(r.share_of_voice)}<br>Top 3: ${pct(r.top3_rate)}<br>Avg position: ${r.avg_position == null ? '–' : f1(r.avg_position)}`,
  }));
  hbars(document.getElementById('brandBars'), cats, [{ name: 'Mention rate', color: cssv('--series-1') }], { aria: 'Mention rate by brand' });
  document.getElementById('brandTable').innerHTML = `<table><thead><tr><th>Brand</th><th class="num">Mention rate</th><th class="num">Share of voice</th><th class="num">Named first</th><th class="num">Top 3</th><th class="num">Avg position</th></tr></thead><tbody>` +
    rows.map(r => `<tr><td>${esc(r.brand)}</td><td class="num">${pct(r.mention_rate)}</td><td class="num">${pct(r.share_of_voice)}</td><td class="num">${pct(r.first_mention_rate)}</td><td class="num">${pct(r.top3_rate)}</td><td class="num">${r.avg_position == null ? '–' : f1(r.avg_position)}</td></tr>`).join('') + `</tbody></table>`;
}

// ---------- heatmap ----------
const RAMP = ['#cce3fd','#b6d5f8','#9dc8f7','#84b9f3','#6aabf1','#519ced','#338ced','#257de0','#2370cd','#1b64be','#1757ac','#0f4a96','#0e3d7e'];
function heatColor(v) {
  const ramp = isDark() ? [...RAMP].reverse() : RAMP;
  const i = Math.min(ramp.length - 1, Math.floor((v / 100) * ramp.length));
  const ink = isDark() ? (i >= 6 ? '#0b0b0b' : '#efefef') : (i >= 6 ? '#ffffff' : '#191919');
  return [ramp[i], ink];
}
function heat() {
  const markets = Object.keys(R.markets).filter(m => R.by_market[m]);
  const brands = [...R.summary].sort((a, b) => b.mention_rate - a.mention_rate).map(r => r.brand);
  let h = `<table class="heat"><thead><tr><th>Brand</th>` + markets.map(m => `<th class="col" title="${esc(R.markets[m])}">${esc(m)}</th>`).join('') + `</tr></thead><tbody>`;
  brands.forEach(b => {
    h += `<tr class="${b === T ? 'target' : ''}"><td>${esc(b)}</td>`;
    markets.forEach(m => {
      const v = R.by_market[m].rates[b] || 0; const [bg, ink] = heatColor(v);
      h += `<td class="cell" data-b="${esc(b)}" data-m="${esc(m)}" style="background:${bg};color:${ink}">${Math.round(v)}</td>`;
    });
    h += `</tr>`;
  });
  h += `</tbody></table><div class="small" style="margin-top:6px">n = answers per market: ` + markets.map(m => `${esc(m)} ${R.by_market[m].n}`).join(' · ') + `</div>`;
  const el = document.getElementById('heat'); el.innerHTML = h;
  el.querySelectorAll('td.cell').forEach(td => {
    const b = td.dataset.b, m = td.dataset.m;
    bindTip(td, `<b>${esc(b)}</b> in ${esc(R.markets[m])}<br>Named in ${pct(R.by_market[m].rates[b])} of ${R.by_market[m].n} answers`);
  });
}

// ---------- target vs best competitor ----------
function vsBest(group, labels, elId, legendId, subId, what) {
  const keys = Object.keys(group);
  const s1 = { name: T, color: cssv('--series-1') };
  const s2 = { name: 'Most-named competitor', color: cssv('--series-2') };
  const cats = keys.map(k => {
    const rates = group[k].rates;
    const comp = Object.entries(rates).filter(([b]) => b !== T).sort((a, b) => b[1] - a[1])[0] || ['–', 0];
    return {
      label: labels[k] || k, values: [rates[T] || 0, comp[1]],
      tip: `<b>${esc(labels[k] || k)}</b><br>${esc(T)}: ${pct(rates[T])}<br>${esc(comp[0])}: ${pct(comp[1])}<br><span class="small">${group[k].n} answers</span>`,
    };
  });
  legend(document.getElementById(legendId), [s1, s2]);
  document.getElementById(subId).textContent = `Mention rate for ${T} against the most-named competitor in each ${what}`;
  hbars(document.getElementById(elId), cats, [s1, s2], { labelW: 170, aria: `Mention rate by ${what}` });
}

// ---------- opportunities ----------
function opps() {
  const o = R.opportunities;
  const el = document.getElementById('opps');
  if (!o.length) { el.innerHTML = `<p class="small">No gaps above the threshold. ${esc(T)} is named at least as often as competitors everywhere.</p>`; return; }
  const max = Math.max(...o.map(x => x.score));
  let h = '';
  if ((R.cross_cutting || []).length) {
    h += `<h3>Applies across markets</h3><ul class="actions" style="margin-bottom:12px">` + R.cross_cutting.map(c => `<li>${esc(c)}</li>`).join('') + `</ul>`;
  }
  h += `<table><thead><tr><th class="num">#</th><th>Market</th><th>Intent</th><th class="num">${esc(T)}</th><th>Leader</th><th class="num">Gap</th><th>Priority</th><th>What to do</th></tr></thead><tbody>` +
    o.slice(0, 10).map(x => `<tr><td class="num">${x.rank}</td><td class="nw">${esc(x.market_label)}</td><td>${esc(x.intent_label)}</td>` +
      `<td class="num">${pct(x.target_rate)}</td><td>${esc(x.leader)} <span class="small nw">${pct(x.leader_rate)}</span></td>` +
      `<td class="num nw">${f1(x.gap_pp)} pts</td>` +
      `<td><div class="barcell" style="min-width:110px"><div class="track"><div class="inbar" style="width:${(100 * x.score / max).toFixed(1)}%"></div></div><span>${f1(x.score)}</span></div></td>` +
      `<td>${esc(x.action)}` + (x.publishers_when_lost.length ? `<div style="margin-top:4px"><span class="small">Sources cited when competitors win:</span> ${x.publishers_when_lost.map(d => `<span class="chip">${esc(d)}</span>`).join('')}</div>` : '') + `</td></tr>`).join('') +
    `</tbody></table>` + (o.length > 10 ? `<p class="small">Showing top 10 of ${o.length}. Full list in report.json.</p>` : '');
  el.innerHTML = h;
}

// ---------- citations ----------
function cites() {
  const c = R.citations;
  const el = document.getElementById('cites');
  if (!c.length) { el.innerHTML = '<p class="small">No citations recorded. Turn on web_search in config/providers.yaml.</p>'; return; }
  const max = Math.max(...c.map(x => x.cited_rate));
  el.innerHTML = `<table><thead><tr><th>Domain</th><th>Cited in</th><th class="num">${esc(T)} named</th></tr></thead><tbody>` +
    c.slice(0, 12).map(x => `<tr><td>${esc(x.domain)}${x.own_site_of ? ` <span class="chip">${esc(x.own_site_of)} site</span>` : ''}</td>` +
      `<td><div class="barcell"><div class="track"><div class="inbar muted" style="width:${(100 * x.cited_rate / max).toFixed(1)}%"></div></div><span>${pct(x.cited_rate)}</span></div></td>` +
      `<td class="num">${pct(x.target_present_rate)}</td></tr>`).join('') + `</tbody></table>` +
    `<p class="small">A low "${esc(T)} named" figure means AI cites this source when recommending other brands, which makes it a PR or partnership target.</p>`;
}

// ---------- perception ----------
function perception() {
  const p = R.perception;
  const el = document.getElementById('perception');
  document.getElementById('percSub').textContent = `Tone of the sentences that mention ${T}, across ${p.responses} branded answers ("Is ${T} worth it?", "brands like ${T}")`;
  if (!p.responses) { el.innerHTML = '<p class="small">No branded prompts in this run.</p>'; return; }
  const tot = p.tone.positive + p.tone.neutral + p.tone.negative || 1;
  const parts = [['Positive', p.tone.positive, '--pos'], ['Neutral', p.tone.neutral, '--neu'], ['Negative', p.tone.negative, '--neg']];
  let h = `<div class="stack" role="img" aria-label="Tone breakdown">` + parts.filter(x => x[1]).map(([n, v, c]) =>
    `<div style="width:${(100 * v / tot).toFixed(1)}%;background:var(${c})" title="${n}: ${v}"></div>`).join('') + `</div>`;
  h += `<div class="legend">` + parts.map(([n, v, c]) => `<span><i class="sw" style="background:var(${c})"></i>${n} ${pct(100 * v / tot)}</span>`).join('') + `</div>`;
  const list = arr => arr.length ? arr.map(([t, n]) => `<span class="chip">${esc(t)} · ${n}</span>`).join('') : '<span class="small">none</span>';
  h += `<div class="terms"><div><h3>Positive words used</h3>${list(p.top_positive_terms)}</div><div><h3>Negative words used</h3>${list(p.top_negative_terms)}</div></div>`;
  h += `<p class="small">Tone is counted per answer: an answer counts as negative only when its negative words outnumber its positive ones, so a word like "overpriced" can appear while negative tone stays low.</p>`;
  if (p.named_as_alternatives.length) {
    h += `<h3>Named as alternatives to ${esc(T)}</h3>` + p.named_as_alternatives.slice(0, 6).map(a => `<span class="chip">${esc(a.brand)} · ${pct(a.rate)}</span>`).join('');
  }
  el.innerHTML = h;
}

// ---------- audit ----------
function audit() {
  const a = R.schema_audit;
  const el = document.getElementById('audit');
  if (!a.length) { el.innerHTML = '<p class="small">No pages audited yet. Add product URLs to config/audit_urls.yaml and run <code>python -m ai_shelf audit</code>.</p>'; return; }
  el.innerHTML = `<table><thead><tr><th>Brand</th><th>Market</th><th>Status</th><th>Product data completeness</th><th class="num">hreflang links</th><th>Missing fields</th></tr></thead><tbody>` +
    a.map(r => `<tr><td${r.brand === T ? ' style="font-weight:650"' : ''}>${esc(r.brand)}</td><td>${esc(r.market || '')}</td><td>${esc(r.status)}</td>` +
      (r.status === 'ok' ? `<td><div class="barcell"><div class="track"><div class="inbar${r.brand === T ? '' : ' muted'}" style="width:${r.completeness}%"></div></div><span>${pct(r.completeness)}</span></div></td>` +
        `<td class="num">${r.hreflang_count}</td><td>${(r.missing_fields || []).map(f => `<span class="chip">${esc(f)}</span>`).join('') || '<span class="small">none</span>'}</td>`
        : `<td colspan="3" class="small">not checked</td>`) + `</tr>`).join('') + `</tbody></table>`;
}

// ---------- examples ----------
function examples() {
  const ex = R.examples;
  const el = document.getElementById('examples');
  if (!ex.length) { el.innerHTML = '<p class="small">None found.</p>'; return; }
  el.innerHTML = ex.map(e => `<div class="example"><div class="q">“${esc(e.prompt)}”</div>` +
    `<div class="small">${esc(e.provider)} · ${esc(R.markets[e.market] || e.market)} · ${esc(R.intents[e.intent] || e.intent)}</div>` +
    `<div style="margin-top:4px">Named: ${e.brands_named.map(b => `<span class="chip">${esc(b)}</span>`).join('')}</div>` +
    (e.cited.length ? `<div class="small" style="margin-top:2px">Cited: ${e.cited.map(esc).join(', ')}</div>` : '') + `</div>`).join('');
}

function footer() {
  const m = R.meta;
  document.getElementById('footer').innerHTML =
    `<p><b>Method.</b> ${m.capture === 'manual' ? 'Answers were copied by hand from the consumer apps, using a new chat for each question. ' : ''}Each prompt was sent ${m.headline_on_unbranded_only ? 'to every AI assistant; headline figures use only unbranded prompts (questions that do not name ' + esc(T) + '), because naming the brand guarantees a mention' : 'to every AI assistant'}. ` +
    `A brand counts as mentioned if any of its configured names appears in the answer. Position is the order of first mention. Tone tagging uses a small, visible word list, not a sentiment model. ` +
    `AI answers vary between runs, so treat differences of a few points as noise.</p>` +
    `<p>Models: ${m.models.map(esc).join(' · ')}<br>Generated ${new Date(m.generated_at).toLocaleString('en-GB')} by AI Shelf.</p>`;
}

function renderCharts() {
  brandBars(); heat();
  vsBest(R.by_provider, R.providers, 'provBars', 'provLegend', 'provSub', 'AI assistant');
  vsBest(R.by_intent, R.intents, 'intentBars', 'intentLegend', 'intentSub', 'intent');
}
header(); tiles(); renderCharts(); opps(); cites(); perception(); audit(); examples(); footer();

let rt; addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(renderCharts, 120); });
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', renderCharts);
document.getElementById('themeBtn').addEventListener('click', () => {
  document.documentElement.dataset.theme = isDark() ? 'light' : 'dark';
  renderCharts();
});
})();
</script>
</body>
</html>
"""


def render_dashboard(report: dict, out_path: Path) -> Path:
    data = json.dumps(report, ensure_ascii=False).replace("</", "<\\/")
    title = f"AI Shelf: {report['target']}" + (" (demo data)" if report["meta"].get("is_sample") else "")
    page = TEMPLATE.replace("__TITLE__", html.escape(title)).replace("__DATA__", data)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(page, encoding="utf-8")
    return out_path
