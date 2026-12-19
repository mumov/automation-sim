/* Automation Sim UI. Uses only the public REST + WebSocket API. */
'use strict';
const $ = s => document.querySelector(s);
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

// ---------------------------------------------------------------- formatting
const pct = v => v == null ? '–' : (100 * v).toFixed(1) + '%';
const f2 = v => v == null ? '–' : Number(v).toFixed(2);
const f3 = v => v == null ? '–' : Number(v).toFixed(3);
function num(v, d = 3) {
  if (v == null || !isFinite(v)) return '–';
  const a = Math.abs(v);
  if (a >= 1e6) return (v / 1e6).toFixed(2) + 'M';
  if (a >= 1e4) return Math.round(v).toLocaleString('en-US');
  if (a >= 100) return v.toFixed(0);
  return Number(v).toPrecision(d);
}
function people(m) {  // millions -> readable
  if (m == null) return '–';
  if (m >= 1000) return (m / 1000).toFixed(2) + ' bn';
  if (m >= 1) return m.toFixed(m >= 100 ? 0 : 1) + ' M';
  return (m * 1000).toFixed(0) + ' k';
}
const pretty = s => s.replace(/_/g, ' ');

// Warning when a labor shortage limits output (planned labor demand): planned work that went undone.
function shortage(m) {
  const parts = workerPops().map(w => [`labor_fill.${w.work}`, workName(w.work)])
    .filter(([k]) => m[k] && m[k].value != null && m[k].value < 0.95)
    .map(([k, n]) => `${pct(1 - m[k].value)} of the planned ${n} work`);
  return parts.length ? `<p class="warn">⚠ Work not done: ${parts.join(' and ')} went undone this week for lack of workers, so output is lower.</p>` : '';
}

// Warning when more people get less than half of their basic needs than in 2026 (feature going-without).
// Above 1% it is a famine (feature population), which costs lives.
function hardship(m) {
  const s = m.going_without_severe;
  if (!s || s.value == null) return '';
  if (s.value > 0.01) {
    const d = m.deaths_from_hardship;
    return `<p class="warn">⚠ Famine: ${pct(s.value)} of people get less than half of their basic needs (${pct(s.start || 0)} in 2026)`
      + (d && d.value != null ? `; deaths from hardship: ${people(d.value)} a year` : '') + '.</p>';
  }
  if (s.value <= (s.start || 0) + 0.01) return '';
  return `<p class="warn">⚠ Going without: ${pct(s.value)} of people get less than half of their basic needs (food, housing, energy, health care); ${pct(s.start || 0)} did in 2026.</p>`;
}
// Deaths from hardship since 2026 (feature population): a standing warning once they pass 0.5% of the 2026
// population, because fewer living people also makes unemployment and going without look smaller.
function deathsNote(m) {
  const t = m.hardship_deaths_total, s = m.hardship_deaths_share, pk = m.population_vs_peak;
  if (!t || t.value == null || !s || s.value == null || s.value < 0.005) return '';
  const fall = pk && pk.value != null && pk.value < 0.99 ? ` The population is ${pct(1 - pk.value)} below its peak.` : '';
  return `<p class="warn">⚠ ${people(t.value)} people have died from hardship since 2026 (${pct(s.value)} of the 2026 population).${fall}`
    + ` Unemployment and the going-without shares count only the people still alive.</p>`;
}
// Population tiles (feature population)
const peopleTiles = m => m.population ? [
  tile('Population', people(m.population.value), m.population.change_1y, null),
  tile('Life expectancy', m.life_expectancy.value.toFixed(1) + ' yrs', m.life_expectancy.change_1y, true),
  tile('Deaths from hardship', people(m.deaths_from_hardship.value) + ' <small>a year</small>', m.deaths_from_hardship.change_1y, false),
  m.hardship_deaths_total && m.hardship_deaths_total.value != null
    ? tile('Died from hardship since 2026', people(m.hardship_deaths_total.value)
      + ` <small>${pct(m.hardship_deaths_share.value)} of 2026 population</small>`, m.hardship_deaths_total.change_1y, false) : '',
].join('') : '';
const withoutTile = (m, wo, sv) => wo && wo.value != null
  ? tile('Going without basics', pct(wo.value) + (sv && sv.value != null ? ` <small>${pct(sv.value)} severely</small>` : ''), wo.change_1y, false) : '';

// Technology (feature research): each region has its own levels; the world shows the frontier.
function techSection(level, frontier, research, gap) {
  const names = { agent: 'Agent tech', robot: 'Robot tech', production: 'Production tech' };
  const tiles = Object.keys(names).map(k => tile(names[k], f2(level[k]),
    null, null).replace('</div>', frontier ? `<small>leader ${f2(frontier[k])}</small></div>` : (gap ? `<small>${gap[k] > 0.005 ? 'furthest behind −' + f2(gap[k]) : 'all regions level'}</small></div>` : '</div>'))).join('');
  const sp = research && research.split ? research.split : null;
  const cols = { agent: 'var(--agent)', robot: 'var(--robot)', production: '#7fb2ff' };
  const bar = sp ? hbar('Research goes to', Object.keys(names).map(k => ({ v: sp[k], c: cols[k], t: names[k].replace(' tech', '') + ' ' + pct(sp[k]) })), 1,
    research.share_of_investment != null ? pct(research.share_of_investment) + ' of investment' : '') : '';
  const done = research && research.units != null ? `<div class="tiles">${tile('Research done', f2(research.units) + '× <small>2026</small>', null, null)}${
    research.by_agents != null ? tile('Research done by agents', pct(research.by_agents), null, null) : ''}</div>` : '';
  const key = sp ? `<div class="keyrow">${Object.keys(names).map(k => `<span><i style="background:${cols[k]}"></i>${names[k].replace(' tech', '').toLowerCase()} ${pct(sp[k])}</span>`).join('')}</div>` : '';
  return `<div class="tiles">${tiles}</div>${done}${bar}${key}`;
}

// ---------------------------------------------------------------- map setup
const ICONS = { farm: '🌾', mine: '⛏️', power_plant: '⚡', chip_fab: '💽', data_centre: '🖥️', factory: '🏭',
                medical_centre: '🏥', service_hub: '🏬', construction_yard: '🏗️', house: '🏠', warehouse: '📦' };
const BUILDING_NAMES = { farm: 'Farms', mine: 'Mines', power_plant: 'Power plants', chip_fab: 'Chip fabs', data_centre: 'Data centres',
  factory: 'Factories', medical_centre: 'Medical centres', service_hub: 'Services', construction_yard: 'Construction', house: 'Housing',
  warehouse: 'Warehouses' };
const IND_COLORS = { farm: '#5fd08a', mine: '#c99a6b', power_plant: '#ffc14d', chip_fab: '#4fd1c5', data_centre: '#b98cff',
  factory: '#6fb3ff', medical_centre: '#ff7a8a', service_hub: '#e083c6', construction_yard: '#ff9f4d', house: '#9aa7b8',
  warehouse: '#c2a37a' };
const KIND_COLORS = { consumer: '#5fd08a', input: '#ffc14d', capital: '#b98cff' };
const KIND_NAMES = { consumer: 'consumer goods', input: 'inputs', capital: 'capital goods' };
const REGION_COLORS = ['#6fb3ff', '#3f7fd0', '#5fd08a', '#ffc14d', '#ff7a66', '#b98cff', '#e083c6'];
const POP_COLORS = { capitalists: '#5fd08a', knowledge_workers: '#6fb3ff', manual_workers: '#3f7fd0', service_workers: '#e083c6', artisans: '#ff9f4d', agents: '#b98cff', robots: '#ffc14d',
 };
// machine pops by role (agentic_<pop>, robotic_<pop>): shades of the agent and robot colors
const MACHINE_SHADES = { agentic_: ['#b98cff', '#dcc6ff', '#8a5ce6', '#c9a3ff'], robotic_: ['#ffc14d', '#ffe09e', '#d99a26', '#ffd070'] };
const POP_NAMES = { capitalists: 'Owners', knowledge_workers: 'Knowledge workers', manual_workers: 'Manual workers', agents: 'Agents', robots: 'Robots' };
const POP_PORTRAITS = {
  capitalists: '/static/pops/capitalists.webp',
  knowledge_workers: '/static/pops/knowledge_workers.webp',
  manual_workers: '/static/pops/manual_workers.webp',
  researchers: '/static/pops/researchers.webp',
  service_workers: '/static/pops/service_workers.webp',
  artisans: '/static/pops/artisans.webp',
  agentic_knowledge_workers: '/static/pops/agentic_knowledge_workers.webp',
  agentic_researchers: '/static/pops/agentic_researchers.webp',
  robotic_manual_workers: '/static/pops/robotic_manual_workers.webp',
  robotic_service_workers: '/static/pops/robotic_service_workers.webp',
  agents: '/static/pops/agentic_knowledge_workers.webp',
  robots: '/static/pops/robotic_manual_workers.webp',
};
function popPortrait(pop) {
  if (POP_PORTRAITS[pop]) return POP_PORTRAITS[pop];
  if (pop.startsWith('agentic_')) return POP_PORTRAITS.agents;
  if (pop.startsWith('robotic_')) return POP_PORTRAITS.robots;
  return null;
}
function popAvatar(pop, label, cls = 'popAv') {
  const src = popPortrait(pop), c = popColor(pop);
  return src
    ? `<span class="${cls}" style="--c:${c}"><img src="${src}" alt="${esc(label || popName(pop))}" loading="lazy"></span>`
    : `<span class="${cls} fallback" style="--c:${c}"></span>`;
}
const EXTRA_COLORS = ['#4fd1c5', '#e083c6', '#ff9f4d', '#9aa7b8'];
// Worker pops come from the game (feature worker-pops): each sells one kind of work, mental or physical.
const workerPops = () => (S.map && S.map.worker_pops) || [
  { pop: 'knowledge_workers', label: 'Knowledge workers', work: 'knowledge_work', kind: 'mental' },
  { pop: 'manual_workers', label: 'Manual workers', work: 'manual_work', kind: 'physical' }];
const humanPops = () => ['capitalists', ...workerPops().map(w => w.pop)];
function popColor(pop) {
  if (POP_COLORS[pop]) return POP_COLORS[pop];
  for (const [pre, shades] of Object.entries(MACHINE_SHADES)) if (pop.startsWith(pre)) {
    const same = workerPops().filter(w => (w.kind === 'mental') === (pre === 'agentic_')).map(w => w.pop);
    return shades[Math.max(0, same.indexOf(pop.slice(pre.length))) % shades.length];
  }
  const extra = workerPops().filter(w => !POP_COLORS[w.pop]).map(w => w.pop);
  return EXTRA_COLORS[Math.max(0, extra.indexOf(pop)) % EXTRA_COLORS.length];
}
const popName = pop => POP_NAMES[pop] || (workerPops().find(w => w.pop === pop) || {}).label || pretty(pop);
const workName = work => pretty(work.replace(/_work$/, ''));        // knowledge_work -> knowledge
const workColor = work => popColor((workerPops().find(w => w.work === work) || {}).pop);

const METRICS = {
  terrain:            { label: 'Terrain', title: 'World', terrain: true },
  unemployment_rate:  { label: 'Unemployment', fmt: pct, kind: 'bad', range: [0, 0.8] },
  automated_share:    { label: 'Automation', title: 'Agents + robots per human worker', fmt: f2, kind: 'auto', log: true },
  agents:             { label: 'Agents', title: 'Agents (owned in region)', fmt: v => people(v), kind: 'auto', log: true },
  robots:             { label: 'Robots', fmt: v => people(v), kind: 'auto', log: true },
  gdp_per_capita:     { label: 'GDP/person', title: 'GDP per person (credits/week)', fmt: v => num(v), kind: 'good', log: true },
  wellbeing:          { label: 'Wellbeing', fmt: f2, kind: 'good', range: [0.3, 1] },
  wage_share:         { label: 'Wage share', title: 'Wages as share of income', fmt: pct, kind: 'good', range: [0, 0.8] },
  owner_income_share: { label: 'Owners', title: "Owners' share of income", fmt: pct, kind: 'bad', range: [0.2, 0.9] },
  gini:               { label: 'Inequality', title: 'Inequality (Gini)', fmt: f2, kind: 'bad', range: [0.5, 0.95] },
  discontent:         { label: 'Discontent', fmt: f2, kind: 'bad', range: [0, 0.6] },
  debt_to_gdp:        { label: 'Debt', title: 'Government debt / annual GDP', fmt: pct, kind: 'bad', range: [0, 2] },
  hardship_deaths_share: { label: 'Deaths', title: 'Died from hardship since 2026 (share of the 2026 population)', fmt: pct, kind: 'bad', range: [0, 0.2] },
  life_expectancy:    { label: 'Life exp.', title: 'Life expectancy (years)', fmt: v => v == null ? '–' : Number(v).toFixed(1) + ' yrs', kind: 'good', range: [40, 85] },
};
const PALETTES = { bad: ['#26475a', '#e0b04a', '#e2533f'], good: ['#b8463d', '#c9a646', '#3fae74'], auto: ['#25324d', '#6a5bc0', '#d2a8ff'] };

function hex(h) { return [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)); }
function mixRgb(stops, t) {
  t = Math.max(0, Math.min(1, t));
  const seg = t * (stops.length - 1), i = Math.min(Math.floor(seg), stops.length - 2), u = seg - i;
  const a = hex(stops[i]), b = hex(stops[i + 1]);
  return a.map((x, k) => Math.round(x + (b[k] - x) * u));
}
const mixColor = (stops, t) => `rgb(${mixRgb(stops, t).join(',')})`;

// ---------------------------------------------------------------- state
const S = { region: null, tab: 'overview', metric: 'terrain', time: null, map: null, detail: null, levers: null, building: null };

async function api(path, body) {
  const r = await fetch(path, body !== undefined ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {});
  let j = null;
  try { j = await r.json(); } catch { /* not json */ }
  if (!r.ok) { const msg = (j && j.detail) || r.statusText; toast(msg); throw new Error(msg); }
  return j;
}
function toast(msg) {
  const t = $('#toast'); t.textContent = msg; t.classList.remove('hidden');
  clearTimeout(toast.h); toast.h = setTimeout(() => t.classList.add('hidden'), 2600);
}

// ---------------------------------------------------------------- top bar
function showTime(t) {
  S.time = { ...S.time, ...t };
  $('#date').textContent = t.date;
  const running = S.time.running;
  $('#play').textContent = running ? '❚❚' : '▶';
  document.querySelectorAll('#speeds button').forEach(b => b.classList.toggle('on', Number(b.dataset.s) === S.time.speed));
}
function renderKpis() {
  const w = S.map && S.map.world || {};
  const k = [['Agents', people(w.agents)], ['Robots', people(w.robots)], ['Unemployment', pct(w.unemployment_rate)],
             ['GDP / week', w.gdp != null ? num(w.gdp) + ' bn' : '–'], ['Wellbeing', f2(w.wellbeing)]];
  $('#kpis').innerHTML = k.map(([l, v]) => `<div class="kpi"><small>${l}</small><b>${v}</b></div>`).join('');
}

// ---------------------------------------------------------------- map
// The map itself is web/worldmap.js (WebGL): flat when zoomed in, a globe when zoomed out.
let worldMap = null;
function buildMap() {
  worldMap = new WorldMap($('#mapWrap'), {
    onHover: (id, e) => id && e ? showTip(id, e) : $('#tooltip').classList.add('hidden'),
    onClick: id => selectRegion(id),
  });
}

function renderMap() {
  if (!S.map || !worldMap) return;
  const M = METRICS[S.metric];
  $('#mapTitle').textContent = M.title || M.label;
  let lo, hi, tf;
  if (M.terrain) {
    // no stats: just the landscape
  } else if (M.log) {
    const pos = S.map.regions.map(r => r.metrics ? r.metrics[S.metric] : null).filter(v => v > 0);
    lo = Math.min(...pos); hi = Math.max(...pos);
    if (!(hi > lo)) { hi = lo * 10 || 1; }
    tf = v => v > 0 ? (Math.log(v) - Math.log(lo)) / (Math.log(hi) - Math.log(lo)) : 0;
  } else {
    [lo, hi] = M.range; tf = v => (v - lo) / (hi - lo);
  }
  const pal = PALETTES[M.kind], regions = {};
  for (const r of S.map.regions) {
    const v = !M.terrain && r.metrics ? r.metrics[S.metric] : null;
    const name = r.name.replace(' & North Africa', M.terrain ? ' & N. Africa' : '');
    regions[r.region] = { name: M.terrain ? name.toUpperCase() : name, value: v == null ? '' : M.fmt(v),
                          tint: v == null ? null : mixRgb(pal, tf(v)) };
  }
  worldMap.setView({ terrain: !!M.terrain, regions, selected: S.region });
  if (M.terrain) { $('#legend').innerHTML = ''; return; }
  const stops = pal.map((c, i) => `${c} ${i * 100 / (pal.length - 1)}%`).join(',');
  $('#legend').innerHTML = `<span>${M.fmt(lo)}</span><span class="bar" style="background:linear-gradient(90deg,${stops})"></span><span>${M.fmt(hi)}</span>`;
}

function showTip(id, e) {
  const r = S.map && S.map.regions.find(x => x.region === id);
  if (!r) return;
  const m = r.metrics || {}, p = r.people;
  const tip = $('#tooltip');
  tip.innerHTML = `<b>${esc(r.name)}</b><table>
    <tr><td>Population</td><td>${people(r.population_m)}${m.population_vs_peak != null && m.population_vs_peak < 0.99 ? ` <span class="muted">(${pct(1 - m.population_vs_peak)} below peak)</span>` : ''}</td></tr>
    ${m.hardship_deaths_total ? `<tr><td>Died from hardship</td><td>${people(m.hardship_deaths_total)} since 2026 (${pct(m.hardship_deaths_share)})</td></tr>` : ''}
    <tr><td>Life expectancy</td><td>${m.life_expectancy != null ? Number(m.life_expectancy).toFixed(1) + ' yrs' : '–'}</td></tr>
    <tr><td>With / without a job</td><td>${people(r.employed_m)} / ${people(r.unemployed_m)}</td></tr>
    <tr><td>Agents / robots</td><td>${people(r.agents_m)} / ${people(r.robots_m)}</td></tr>
    <tr><td>Unemployment</td><td>${pct(m.unemployment_rate)}</td></tr>
    <tr><td>GDP per person</td><td>${num(m.gdp_per_capita)} /wk</td></tr>
    <tr><td>Wellbeing</td><td>${f2(m.wellbeing)}</td></tr></table>
    <div class="muted" style="margin-top:4px">Click to open</div>`;
  const box = $('#mapWrap').getBoundingClientRect();
  let x = e.clientX - box.left + 14, y = e.clientY - box.top + 14;
  if (x > box.width - 220) x -= 240;
  if (y > box.height - 160) y -= 170;
  tip.style.left = x + 'px'; tip.style.top = y + 'px';
  tip.classList.remove('hidden');
}

function buildChips() {
  $('#metricChips').innerHTML = Object.entries(METRICS).map(([k, m]) =>
    `<button data-m="${k}" class="${k === S.metric ? 'on' : ''}">${m.label}</button>`).join('');
  $('#metricChips').querySelectorAll('button').forEach(b => b.onclick = () => {
    S.metric = b.dataset.m; buildChips(); renderMap();
  });
}

// ---------------------------------------------------------------- side panel
function selectRegion(id) {
  S.region = id;
  const r = id && S.map ? S.map.regions.find(x => x.region === id) : null;
  $('#sideTitle').textContent = r ? r.name : 'World';
  $('#sideEyebrow').textContent = r ? 'Region' : 'Overview';
  $('#worldBtn').classList.toggle('hidden', !id);
  renderMap();
  refreshTab(true);
}

function setTab(t) {
  S.tab = t;
  document.querySelectorAll('#tabs button').forEach(b => b.classList.toggle('on', b.dataset.tab === t));
  refreshTab(true);
}

let tabBusy = false, tabAgain = false;
async function refreshTab(force) {
  if (tabBusy) { tabAgain = true; return; }
  tabBusy = true;
  try {
    const fn = TABS[S.tab];
    const html = await fn(force);
    if (html !== undefined) {
      const body = $('#tabBody'), st = body.scrollTop;
      body.innerHTML = html;
      body.scrollTop = force ? 0 : st;
      (AFTER[S.tab] || (() => {}))();
    }
  } catch (e) { console.error(e); }
  tabBusy = false;
  if (tabAgain) { tabAgain = false; refreshTab(); }
}

const tile = (label, value, change, good) => {
  let ch = '';
  if (change != null && change !== 0 && isFinite(change)) {
    const cls = (change > 0) === good ? 'up' : 'down';
    ch = `<em class="${good == null ? 'muted' : cls}">${change > 0 ? '▲' : '▼'}</em>`;
  }
  return `<div class="tile"><small>${label}</small><b>${value}</b>${ch}</div>`;
};
const hbar = (label, segs, total, numTxt) => `<div class="hbar"><span>${label}</span><div class="track">${
  segs.map(s => `<span title="${esc(s.t || '')}" style="width:${total ? 100 * s.v / total : 0}%;background:${s.c}"></span>`).join('')}</div><span class="num">${numTxt}</span></div>`;

async function getDetail() {
  if (!S.region) return null;
  S.detail = await api(`/api/state/regions/${S.region}`);
  return S.detail;
}

const TABS = {
  async overview() {
    if (!S.region) {
      const o = await api('/api/state/overview');
      if (!o.metrics || !Object.keys(o.metrics).length) return `<p class="summary">${esc(o.summary)}</p><p class="muted">Press ▶ or +1w to start. Click a region on the map to inspect it.</p>`;
      const m = o.metrics;
      const regs = S.map.regions.filter(r => r.metrics).slice().sort((a, b) => b.metrics.automated_share - a.metrics.automated_share);
      const maxA = Math.max(...regs.map(r => r.metrics.automated_share), 1e-9);
      return `<p class="summary">${esc(o.summary)}</p>
        <div class="tiles">
          ${tile('Agents', people(m.agents.value), m.agents.change_1y, null)}
          ${tile('Robots', people(m.robots.value), m.robots.change_1y, null)}
          ${tile('Automation / worker', f2(m.automated_share.value), m.automated_share.change_1y, null)}
          ${tile('Unemployment', pct(m.unemployment_rate.value), m.unemployment_rate.change_1y, false)}
          ${tile('GDP / week', num(m.gdp.value) + ' bn', m.gdp.change_1y, true)}
          ${tile('Real GDP (2026 prices)', num(m.real_gdp.value) + ' bn', m.real_gdp.change_1y, true)}
          ${tile('Wellbeing', f2(m.wellbeing.value), m.wellbeing.change_1y, true)}
          ${withoutTile(m, m.going_without, m.going_without_severe)}
          ${peopleTiles(m)}
          ${tile('Wage share', pct(m.wage_share.value), m.wage_share.change_1y, true)}
          ${tile("Owners' share", pct(m.owner_income_share.value), m.owner_income_share.change_1y, false)}
          ${tile('Prices (2026=1)', f2(m.cpi.value), m.cpi.change_1y, null)}
          ${tile('Inflation / yr', (m.inflation.value >= 0 ? '+' : '') + pct(m.inflation.value), null, null)}
          ${tile('Public services / person', num(m.public_provision_per_person.value) + ' /wk', m.public_provision_per_person.change_1y, true)}
          ${tile('Debt / GDP', pct(m.debt_to_gdp.value), m.debt_to_gdp.change_1y, false)}
        </div>
        ${shortage(m)}${hardship(m)}${deathsNote(m)}
        <h4>Automation race</h4>
        ${regs.map(r => hbar(`<a href="#" data-sel="${r.region}" style="display:inline">${esc(r.name.replace(' & North Africa', ''))}</a>`,
          [{ v: r.metrics.automated_share, c: 'linear-gradient(90deg,#6a5bc0,#d2a8ff)' }], maxA, f2(r.metrics.automated_share))).join('')}
        <p class="muted" style="font-size:12px">Agents + robots per human worker. Above 1 means machines outnumber the human workforce.</p>
        <h4>Technology</h4>
        <p class="muted" style="font-size:12px">The leading region's levels; regions behind close 20% of the gap a year.</p>
        ${techSection(o.tech, null, o.research, o.tech_gap)}
        <div class="tiles">
          ${workerPops().map(w => tile(w.kind === 'mental' ? 'Agents can do' : 'Robots can do',
            pct(((o.capability.by_work || {})[w.work]) ?? (w.kind === 'mental' ? o.capability.agents : o.capability.robots)) + ` of ${workName(w.work)} work`)).join('')}
        </div>`;
    }
    const d = await getDetail();
    const m = d.overview || {};
    const L = d.labor, g = d.government;
    let labor = '';
    const works = Object.entries(L || {});
    if (works.length) {
      const bar = ([work, x]) => {
        const mc = x.machines === 'agents' ? 'var(--agent)' : 'var(--robot)';
        return hbar(pretty(work).replace(/^./, ch => ch.toUpperCase()), [{ v: x.machines_jobs_m, c: mc, t: x.machines },
          { v: x.humans_employed_m, c: 'var(--human)', t: 'humans employed' },
          { v: Math.max(0, x.humans_available_m - x.humans_employed_m), c: 'var(--unemp)', t: 'humans without work' }],
          x.machines_jobs_m + x.humans_available_m, num(x.demand_jobs_m));
      };
      labor = `<h4>Jobs (millions of worker-equivalents)</h4>
        ${works.map(bar).join('')}
        <div class="keyrow"><span><i style="background:var(--agent)"></i>agents</span><span><i style="background:var(--robot)"></i>robots</span><span><i style="background:var(--human)"></i>humans employed</span><span><i style="background:var(--unemp)"></i>being laid off</span></div>
        <div class="tiles" style="margin-top:8px">
          ${works.map(([work, x]) => tile(`${workName(work).replace(/^./, ch => ch.toUpperCase())} wage /wk`, num(x.wage_per_week), x.wage_index - 1, true)).join('')}
          ${tile('Wage index ' + works.map(([work]) => workName(work)[0].toUpperCase()).join(' / '), works.map(([, x]) => f2(x.wage_index)).join(' / '))}
        </div>`;
    }
    const val = (k, f) => m[k] ? f(m[k].value) : '–';
    const chg = k => m[k] ? m[k].change_1y : null;
    return `<p class="summary">${esc(d.summary)}</p>
      <div class="tiles">
        ${m.population ? '' : tile('Population', people(d.population_m))}
        ${tile('Unemployment', val('unemployment_rate', pct), chg('unemployment_rate'), false)}
        ${tile('Automation / worker', val('automated_share', f2), chg('automated_share'), null)}
        ${tile('GDP / person / wk', val('gdp_per_capita', num), chg('gdp_per_capita'), true)}
        ${tile('Wellbeing', val('wellbeing', f2), chg('wellbeing'), true)}
        ${withoutTile(m, m.going_without, m.going_without_severe)}
        ${peopleTiles(m)}
        ${tile('Discontent', val('discontent', f2), chg('discontent'), false)}
      </div>
      ${shortage(m)}${hardship(m)}${deathsNote(m)}
      ${labor}
      ${d.technology ? `<h4>Technology</h4>${techSection(d.technology.level, d.technology.frontier, d.technology.research)}
        <div class="tiles">${tile("This region's agents can do", pct(d.technology.capability.agents))}${tile("Its robots can do", pct(d.technology.capability.robots))}</div>` : ''}
      <h4>Government</h4>
      <div class="tiles">
        ${tile('Revenue / wk', num(g.revenue_week) + ' bn')}${tile('Transfers / wk', num(g.transfers_week) + ' bn')}
        ${g.public_services_per_person_week != null ? tile('Public services / person', num(g.public_services_per_person_week) + ' /wk') : ''}
        ${g.public_share_of_needs != null ? tile('Needs met publicly', pct(g.public_share_of_needs)) : ''}
        ${tile('Treasury cash', num(g.treasury_cash) + ' bn')}${tile('Debt', num(g.debt) + ' bn')}
      </div>`;
  },

  async budget() {
    const suffix = S.region ? `?region=${encodeURIComponent(S.region)}` : '';
    const b = await api('/api/state/budget' + suffix);
    const m = b.metrics;
    const amount = k => m[k] == null ? '–' : f2(m[k]);
    const rows = entries => entries.map(([label, key]) =>
      `<tr><td>${label}</td><td>${amount('gov_' + key)}</td></tr>`).join('');
    const spending = [
      ['Public services', 'public_services'], ['Public R&D', 'public_rd'],
      ['Unemployment benefits', 'unemployment_benefits'], ['Basic income', 'basic_income']
    ].map(([label, key]) =>
      `<tr><td>${label}</td><td>${amount('gov_requested.' + key)}</td><td>${amount('gov_actual.' + key)}</td></tr>`).join('');
    return `
      ${!b.itemized_flows_available ? '<p class="muted">Itemized flows appear after one simulated week.</p>' : ''}
      ${!b.financing_active ? '<p class="muted">This run uses the existing cash-balance rules. Bond and reserve-loan flows apply in financing trials.</p>' : ''}
      ${b.provisional ? '<p class="muted">Opening budget based on the 2026 calibration.</p>' : ''}
      ${m.gov_funding_reduction > 0 ? `<p class="summary">Available funding reduced primary spending orders by ${amount('gov_funding_reduction')} bn credits this week.</p>` : ''}
      <h4>Revenue <small>bn credits / week</small></h4>
      <table class="t"><tbody>${rows([
        ['Worker income tax', 'worker_tax'], ['Owner income tax', 'owner_tax'],
        ['Agent earnings tax', 'agent_tax'], ['Robot earnings tax', 'robot_tax'],
        ['Interest received on reserve loans', 'reserve_interest'], ['Total revenue', 'revenue']
      ])}</tbody></table>
      <h4>Spending <small>bn credits / week</small></h4>
      <table class="t"><thead><tr><th></th><th>Requested</th><th>Actual</th></tr></thead>
        <tbody>${spending}<tr><td>Interest</td><td>${amount('gov_interest_due')}</td><td>${amount('gov_interest_paid')}</td></tr></tbody></table>
      <h4>Balances and financing <small>bn credits / week</small></h4>
      <table class="t"><tbody>${rows([
        ['Primary balance', 'primary_balance'], ['Overall balance (including interest due)', 'balance'],
        ['New borrowing', 'borrowing'], ['Debt principal repaid', 'principal_repaid'],
        ['Reserve loans issued', 'reserve_lent'], ['Reserve loan principal repaid', 'reserve_principal_repaid']
      ])}</tbody></table>
      <h4>Treasury and debt <small>bn credits</small></h4>
      <table class="t"><tbody>${rows([
        ['Treasury cash', 'treasury_cash'], ['Public debt', 'debt'], ['Of which legacy debt', 'legacy_debt'],
        ['Borrowing headroom', 'borrowing_headroom'], ['Interest arrears', 'interest_arrears'],
        ['Outstanding reserve loans', 'reserve_loans'],
        ['Trailing annual GDP', 'annual_gdp']
      ])}<tr><td>Debt / trailing annual GDP</td><td>${m.debt_to_gdp == null ? '–' : pct(m.debt_to_gdp)}</td></tr></tbody></table>`;
  },

  async pops() { return popsTab(); },

  async buildings() {
    if (!S.region) return await worldBuildings();
    const d = await getDetail();
    if (S.building) {
      const rec = d.industries.find(i => i.building === S.building);
      if (rec) return buildingDetail(rec, d);
      S.building = null;
    }
    const made = d.industries.filter(i => i.output_value > 0).map(i => ({ building: i.building,
      goods: i.outputs.filter(o => o.output_value > 0).map(o => ({ good: o.good, output_value: o.output_value })) }));
    const totOp = d.industries.reduce((a, i) => a + (i.buildings || 0), 0);
    const totDer = d.industries.reduce((a, i) => a + (i.derelicts || 0), 0);
    const rows = d.industries.map(i => {
      const mf = i.maintenance_fill != null ? i.maintenance_fill : 1;
      const warn = mf < 0.995 ? ` <span class="${mf < 0.85 ? 'down' : ''}" style="${mf >= 0.85 ? 'color:var(--warn)' : ''}" title="Under-maintained (${pct(mf)})">⚠</span>` : '';
      const uc = i.under_construction || 0;
      return `<tr class="bldgRow" id="bldg-${i.building}" data-bldg="${i.building}" title="Click for details">
        <td>${ICONS[i.building]} ${BUILDING_NAMES[i.building]}${warn}</td>
        <td>${i.buildings}</td>
        <td class="${uc > 0.005 ? '' : 'muted'}">+${uc.toFixed(1)}</td>
        <td class="${i.derelicts > 0 ? 'down' : 'muted'}">${i.derelicts}</td>
        <td class="${i.storage > 0 ? '' : 'muted'}" title="${i.storage_kind} storage, bn units">${num(i.storage)}</td>
        <td class="muted" style="width:14px;text-align:right">›</td>
      </tr>`;
    }).join('');
    return `${outputTreemap(made, d.name)}
<p class="summary">${esc(d.name)} operates <b>${totOp}</b> building complexes${totDer > 0 ? ` (<span class="down">${totDer} derelict</span>)` : ''}. Click a building for details.</p>
      <table class="t"><tr><th>Building</th><th>Active</th><th>Building</th><th>Derelict</th><th>Storage</th><th></th></tr>${rows}</table>
      <p class="muted" style="font-size:12px">Storage in bn units of any storable good: houses hold households' pantries, every other building on-site commercial stock, warehouses only store (see Goods).</p>`;
  },

  async goods() { return S.region ? regionGoods(await getDetail()) : worldGoods(); },

  async industry() {
    if (!S.region) return await worldTrade() + `<p class="muted">Select a region on the map to see its trade.</p>` + await worldIndustry();
    const d = await getDetail();
    return `${d.trade ? tradeSection(d.trade) : ''}`;
  },

  async charts() {
    const CHARTS = S.chartDefs = chartDefs();
    const ms = [...new Set(CHARTS.flatMap(ch => ch.series.map(x => x.m)))];
    const h = await api(`/api/history/multi?metrics=${ms.join(',')}&points=160${S.region ? '&region=' + S.region : ''}`);
    if (!h.dates.length) return `<p class="muted">No history yet. Run the simulation for a while.</p>`;
    S.charts = h;
    return CHARTS.map((c, i) => `<div class="chartBox"><div class="ct">${c.title}</div>
      <div class="cl">${c.series.map(s => `<span><i style="background:${s.c}"></i>${s.n}</span>`).join('')}</div>
      <svg class="chart" data-chart="${i}" viewBox="0 0 440 150" preserveAspectRatio="none"></svg></div>`).join('');
  },

  async markets() {
    const mk = await api('/api/state/markets');
    const reg = S.region;
    const rows = mk.goods.map(g => {
      const price = g.price != null ? g.price : (reg ? g.price_by_region[reg] : avg(Object.values(g.price_by_region)));
      const ratio = g.supply ? g.demand / g.supply : 1;
      const w = Math.min(100, 50 * ratio);
      const col = ratio > 1.02 ? 'var(--bad)' : ratio < 0.95 ? 'var(--warn)' : 'var(--good)';
      return `<tr><td>${pretty(g.good)} <span class="muted" style="font-size:11px">${g.scope === 'global' ? '🌐' : '📍'}</span></td>
        <td>${f3(price)}</td><td>${num(g.supply)}</td><td>${num(g.demand)}</td>
        <td class="${g.storable ? '' : 'muted'}" title="${g.storable ? 'commercial + household stock, in weeks of use' : 'not storable'}">${g.stock_weeks != null ? f2(g.stock_weeks) : '–'}</td>
        <td style="width:90px"><div class="meter"><span style="width:${w}%;background:${col}"></span></div></td></tr>`;
    }).join('');
    return `<p class="summary">${esc(mk.summary)}</p>
      <table class="t"><tr><th>Good</th><th>Price${reg ? '' : ' (avg)'}</th><th>Supply</th><th>Demand</th><th>Stock (wks)</th><th>Demand / supply</th></tr>${rows}</table>
      <p class="muted" style="font-size:12px">Prices: 2026 = 1. 🌐 one world market (importers pay a distance surcharge), 📍 one market per region${reg ? ', showing the selected region' : ', showing the average'}. Supply and demand are in bn units per week; supply includes stock sold. Stock: world commercial and household stocks of a storable good in weeks of use (see Goods). Bar at the middle = balanced.</p>`;
  },

  async policy() {
    const ls = await api('/api/levers');
    S.levers = ls;
    const reg = S.region;
    const regName = reg ? S.map.regions.find(r => r.region === reg).name : null;
    const itax = ls.find(l => l.lever === 'income_tax');
    const taxAuto = itax && itax.tax_auto ? (reg ? itax.tax_auto[reg] : Object.values(itax.tax_auto).some(Boolean)) : false;
    const taxScale = itax && itax.tax_scale ? (reg ? itax.tax_scale[reg] : avg(Object.values(itax.tax_scale))) : 1;
    const taxBar = itax && itax.tax_auto ? `<div class="lever" style="margin-bottom:8px;padding-bottom:8px;border-bottom:1px solid var(--border)">
      <div class="ln"><b>Income taxation mode${reg ? ' · ' + esc(regName) : ' (all regions)'}</b>
        <small>${taxAuto ? `Automatic balanced-budget scaling (×${f2(taxScale)})` : 'Manual fixed rates (×1.00)'}</small></div>
      <span style="grid-column:span 3;text-align:right">
        <button class="${taxAuto ? 'primary' : 'ghost'} small" data-tax-auto="true">Automatic</button>
        <button class="${!taxAuto ? 'primary' : 'ghost'} small" data-tax-auto="false">Manual</button>
      </span></div>` : '';
    const rows = ls.flatMap(l => (l.keys || [null]).map(k => {
      const gv = k ? l.global[k] : l.global;
      const ov = reg && l.overrides[reg] != null ? (k ? l.overrides[reg][k] : l.overrides[reg]) : undefined;
      let effNote = '';
      if (l.lever === 'income_tax' && l.effective && k) {
        const ev = reg ? l.effective[reg][k] : avg(Object.values(l.effective).map(m => m[k]));
        effNote = ` · <b>effective${reg ? '' : ' avg'}: ${(100 * ev).toFixed(1)}%</b>`;
      }
      return `<div class="lever" title="${esc(l.description)}">
        <div class="ln"><b>${pretty(l.lever)}${k ? ' · ' + pretty(k) : ''}</b><small>${esc(l.unit)}, ${l.min}–${l.max}${effNote}</small></div>
        <input type="number" step="0.01" min="${l.min}" max="${l.max}" value="${gv}" data-l="${l.lever}" data-k="${k || ''}">
        ${reg ? `<input type="number" step="0.01" min="${l.min}" max="${l.max}" value="${ov ?? ''}" placeholder="${gv}" class="${ov != null ? 'ovr' : ''}" data-l="${l.lever}" data-k="${k || ''}" data-r="${reg}">
          <button class="ghost small" title="remove override" data-clear="${l.lever}|${k || ''}" ${ov == null ? 'disabled style="opacity:.3"' : ''}>✕</button>` : '<span></span><span></span>'}
      </div>`;
    })).join('');
    return `<p class="summary">Levers apply worldwide. ${reg ? `Values in the second column override them for ${esc(regName)} only.` : 'Select a region on the map to set regional overrides.'} Changes take effect at the next week.</p>
      ${taxBar}
      <div class="leverHead"><span>Lever</span><span style="text-align:right">World</span><span style="text-align:right">${reg ? 'Region' : ''}</span><span></span></div>${rows}`;
  },

  async events() {
    const ev = await api('/api/events?limit=500');
    const reg = S.region;
    const list = ev.filter(e => !reg || e.region === reg || e.region == null).reverse();
    const colors = { automation_share: 'var(--agent)', unemployment_high: 'var(--unemp)', wellbeing_low: 'var(--warn)', debt_high: 'var(--warn)', wage_collapse: 'var(--bad)', manual_wage_collapse: 'var(--bad)', famine: 'var(--bad)', hardship_deaths: 'var(--bad)', population_fall: 'var(--bad)' };
    if (!list.length) return `<p class="muted">No events yet${reg ? ' for this region' : ''}.</p>`;
    return list.map(e => `<div class="event"><span>${e.date}</span><div><i class="dot" style="background:${colors[e.id] || 'var(--accent)'}"></i>${esc(e.message)}</div></div>`).join('');
  },
};

const avg = a => a.reduce((x, y) => x + y, 0) / a.length;

async function worldPops() {
  const rows = S.map.regions;
  const mx = Math.max(...rows.map(r => r.population_m));
  return `<h4>Humans by region</h4>
    ${rows.map(r => {
      const p = r.people;
      return hbar(`<a href="#" data-sel="${r.region}" style="display:inline">${esc(r.name.replace(' & North Africa', ''))}</a>`,
        humanPops().map(k => ({ v: p[k], c: popColor(k), t: popName(k) })), mx, people(r.population_m));
    }).join('')}
    <div class="keyrow">${humanPops().map(k => `<span><i style="background:${popColor(k)}"></i>${popName(k)}</span>`).join('')}</div>
    <h4>Agents and robots by owner region</h4>
    ${(() => { const m2 = Math.max(...rows.map(r => r.agents_m + r.robots_m), 1e-9); return rows.map(r => hbar(esc(r.name.replace(' & North Africa', '')),
      [{ v: r.agents_m, c: 'var(--agent)', t: 'agents' }, { v: r.robots_m, c: 'var(--robot)', t: 'robots' }], m2, people(r.agents_m + r.robots_m))).join(''); })()}`;
}

// ---------------------------------------------------------------- industry and trade treemaps (feature industry-and-trade-view)
// groups: [{name, color, items: [{v, label, sub, color, title, attr}]}]; two levels, squarified
function boxTreemap(groups, aspect = 2.6, H = 230) {
  const W = H * aspect;
  const total = groups.reduce((t, g) => t + g.items.reduce((a, it) => a + it.v, 0), 0);
  if (!(total > 0)) return '';
  const gs = groups.map(g => ({ ...g, a: g.items.reduce((a, it) => a + it.v, 0) / total * W * H })).filter(g => g.a > 0);
  let html = '';
  for (const g of squarify(gs, 0, 0, W, H)) {
    for (const t of squarify(g.items.filter(it => it.v > 0).map(it => ({ ...it, a: it.v / total * W * H })), g.x, g.y, g.w, g.h)) {
      const big = t.w > 0.24 * H && t.h > 0.15 * H;
      html += `<div class="tm" ${t.attr || ''} title="${esc(t.title || t.label)}"
        style="left:${100 * t.x / W}%;top:${100 * t.y / H}%;width:${100 * t.w / W}%;height:${100 * t.h / H}%;background:${t.color || g.color}">
        ${big ? `${esc(t.label)}${t.sub ? `<small>${t.sub}</small>` : ''}` : ''}</div>`;
    }
    if (g.name && g.w > 0.3 * H && g.h > 0.12 * H) html += `<div class="grp" style="left:${100 * g.x / W}%;top:${100 * g.y / H}%">${esc(g.name)}</div>`;
  }
  return `<div class="treemap" style="height:auto;aspect-ratio:${aspect}">${html}</div>`;
}

// made: [{building, goods: [{good, output_value}]}]
function outputTreemap(made, where) {
  const total = made.reduce((t, b) => t + b.goods.reduce((a, g) => a + g.output_value, 0), 0);
  if (!(total > 0)) return `<p class="muted">Nothing made yet: run the game for a week.</p>`;
  const groups = made.map(b => ({ name: BUILDING_NAMES[b.building], color: IND_COLORS[b.building],
    items: b.goods.map(g => ({ v: g.output_value, label: pretty(g.good), sub: pct(g.output_value / total),
      title: `${BUILDING_NAMES[b.building]}: ${pretty(g.good)}, ${num(g.output_value)} bn / week (${pct(g.output_value / total)})`,
      attr: `data-ind="${b.building}"` })) }));
  return `<h4>What ${esc(where)} makes · ${num(total)} bn / week</h4>${boxTreemap(groups)}
    <p class="muted" style="font-size:12px">Output by value at this week's prices, grouped by building. Click a tile for details.</p>`;
}

function kindKey() {
  return `<div class="keyrow">${Object.keys(KIND_COLORS).map(k => `<span><i style="background:${KIND_COLORS[k]}"></i>${KIND_NAMES[k]}</span>`).join('')}</div>`;
}

// one region's exports and imports, a tile per good
function tradeSection(t) {
  const side = dir => {
    const gs = t.goods.filter(g => g.direction === dir);
    const tot = gs.reduce((a, g) => a + g.value, 0);
    const title = dir === 'export' ? 'Exports' : 'Imports';
    if (!gs.length) return `<div><h5>${title}</h5><p class="muted">No net ${dir}s.</p></div>`;
    const items = gs.map(g => ({ v: g.value, label: pretty(g.good), sub: num(g.value), color: KIND_COLORS[g.kind],
      title: `${pretty(g.good)}: ${num(g.value)} bn credits / week, ${num(g.quantity)} bn units; ` + (dir === 'export'
        ? `${pct(g.share_of_production)} of what the region makes`
        : `${pct(g.share_of_use)} of what the region uses; ${num(g.value_with_surcharge)} with the import surcharge`) }));
    return `<div><h5>${title} · ${num(tot)} bn / week</h5>${boxTreemap([{ items }], 1.5, 200)}</div>`;
  };
  const bal = t.balance;
  return `<h4>Trade</h4><p class="summary">Exports ${num(t.exports)} bn / week, imports ${num(t.imports)} bn / week,
      ${bal >= 0 ? 'surplus' : 'deficit'} ${num(Math.abs(bal))} bn / week.</p>
    <div class="tmPair">${side('export')}${side('import')}</div>${kindKey()}
    <p class="muted" style="font-size:12px">Net trade in the ten goods traded on the world market, at world prices: what the region sells to the market minus what it receives. The game knows only net trade, so a region either exports or imports each good.</p>`;
}

// the world: who exports and imports what
async function worldTrade() {
  const t = await api('/api/state/trade');
  if (!t.regions.length) return '';
  const side = dir => {
    const key = dir === 'export' ? 'exports' : 'imports';
    const groups = t.regions.map((r, i) => ({ name: r.name.replace(' & North Africa', ''), color: REGION_COLORS[i],
      items: r.goods.filter(g => g.direction === dir).map(g => ({ v: g.value, label: pretty(g.good), sub: num(g.value), color: KIND_COLORS[g.kind],
        title: `${r.name} ${dir}s ${pretty(g.good)}: ${num(g.value)} bn credits / week` })) }));
    const tot = t.regions.reduce((a, r) => a + r[key], 0);
    return `<div><h5>Who ${dir}s what · ${num(tot)} bn / week</h5>${boxTreemap(groups, 1.5, 200)}</div>`;
  };
  const bal = t.regions.map((r, i) => `<span><i style="background:${REGION_COLORS[i]}"></i>${esc(r.name.replace(' & North Africa', ''))} ${r.balance >= 0 ? '+' : '−'}${num(Math.abs(r.balance))}</span>`).join('');
  return `<h4>Trade</h4><p class="summary">${esc(t.summary)}</p>
    <div class="tmPair">${side('export')}${side('import')}</div>${kindKey()}
    <div class="keyrow">Trade balance (bn / week): ${bal}</div>
    <p class="muted" style="font-size:12px">Blocks are regions, tiles are goods (colored by kind). Net trade at world prices.</p>`;
}

// capital goods owners hold (robot bodies for now; stockpiles of other goods later, feature stockpiling)
function buildingDetail(i, d) {
  if (!i.outputs.length) return storeDetail(i, d);
  const util = i.utilization || 0;
  const out = i.outputs;
  const m = out.length === 1 && out[0].margin != null ? out[0] : null;
  const prog = Math.min(1, Math.max(0, i.under_construction || 0));
  const rep = Math.min(1, Math.max(0, i.repair_progress || 0));
  const mf = i.maintenance_fill != null ? i.maintenance_fill : 1;
  const eff = i.building_efficiency != null ? i.building_efficiency : 1;
  const mixColors = ['#6fb3ff', '#b98cff', '#5fd08a', '#ffc14d', '#ff7a66'];
  const capDelta = i.capacity_change_1y != null
    ? ` <small class="${i.capacity_change_1y >= 0 ? 'up' : 'down'}">${i.capacity_change_1y >= 0 ? '+' : ''}${(100 * i.capacity_change_1y).toFixed(0)}% 1y</small>`
    : '';
  const tiles = [
    tile('Operational', `${i.buildings}`),
    tile('Utilization', pct(util)),
    tile('Effective capacity / wk', `${num(i.capacity)}${capDelta}`),
    tile('Base capacity / building', `${num(i.unit_capacity)}`),
    tile('Output value / wk', `${num(i.output_value)} bn`),
    tile('Maintenance', pct(mf)),
    eff > 1.005 ? tile('Tech efficiency', `${eff.toFixed(2)}×`) : '',
    i.throughput && i.throughput > 1.005 ? tile('Automation throughput', `${i.throughput.toFixed(2)}×`) : '',
    tile(`Jobs (${Object.keys(i.jobs_m).map(w => workName(w)[0].toUpperCase()).join(' / ')})`, Object.values(i.jobs_m).map(people).join(' / ')),
    m ? tile('Margin (normal)', `<span class="${m.margin >= m.normal_margin ? 'up' : 'down'}">${pct(m.margin)}</span> <small>(${pct(m.normal_margin)})</small>`) : '',
    i.storage_per_building > 0 ? tile(i.storage_kind === 'household' ? 'Household storage' : 'On-site storage', `${num(i.storage)} <small>(${num(i.storage_per_building)} each)</small>`) : '',
  ].filter(Boolean);
  const maintWarn = mf < 0.995
    ? `<div class="bwarn${mf < 0.85 ? ' bad' : ''}">⚠ Under-maintained (${pct(mf)}): buildings accumulate wear and become derelict when maintenance falls short.</div>`
    : '';
  const repBar = i.derelicts > 0
    ? `<div class="bprog"><div class="blab"><span>Derelict complexes: <b class="down">${i.derelicts}</b></span><span>${rep > 0.005 ? `repairing next (${pct(rep)})` : 'unrepaired'}</span></div>
        <div class="meter" title="repair progress toward restoring a derelict building (30% of build cost)"><span style="width:${100 * rep}%;background:var(--warn)"></span></div></div>`
    : '';
  const mixSection = out.length > 1
    ? `<h4>Output mix</h4>
      <div class="mixbar">${out.map((o, k) => `<span title="${pretty(o.good)} ${pct(o.mix)}" style="width:${100 * o.mix}%;background:${mixColors[k % 5]}"></span>`).join('')}</div>
      <div class="keyrow">${out.map((o, k) => `<span><i style="background:${mixColors[k % 5]}"></i>${pretty(o.good)}</span>`).join('')}</div>
      <table class="t" style="margin-top:8px"><tr><th>Good</th><th>Mix</th><th>Output</th><th>Value</th><th>Margin</th></tr>
        ${out.map(o => `<tr><td>${pretty(o.good)}</td><td>${pct(o.mix)}</td><td>${num(o.output)}</td><td>${num(o.output_value)}</td>
          <td class="${o.margin != null && o.normal_margin != null ? (o.margin >= o.normal_margin ? 'up' : 'down') : ''}">${o.margin != null ? `${pct(o.margin)} <span class="muted">(${pct(o.normal_margin)})</span>` : '–'}</td></tr>`).join('')}
      </table>`
    : '';
  return `<div class="bldgDetail">
    <div class="popHead"><button class="ghost small" data-bldgback>← All buildings</button>
      <span style="font-size:24px">${ICONS[i.building]}</span>
      <div><div class="pt">${BUILDING_NAMES[i.building]}</div>
      <div class="muted">${esc(d.name)} · ${out.map(o => pretty(o.good)).join(', ')}</div></div>
    </div>
    <div class="bprog">
      <div class="blab"><span>Under construction (next complex)</span><span>${pct(prog)}</span></div>
      <div class="meter" title="construction progress toward the next building"><span style="width:${100 * prog}%;background:var(--accent)"></span></div>
    </div>
    ${repBar}${maintWarn}
    <div class="tiles">${tiles.join('')}</div>
    ${mixSection}
  </div>`;
}

// Warehouses (feature stockpiling): no output, only storage; built through the same construction, maintenance and repair.
function storeDetail(i, d) {
  const prog = Math.min(1, Math.max(0, i.under_construction || 0));
  const rep = Math.min(1, Math.max(0, i.repair_progress || 0));
  const mf = i.maintenance_fill != null ? i.maintenance_fill : 1;
  const st = d.storage && d.storage.commercial;
  return `<div class="bldgDetail">
    <div class="popHead"><button class="ghost small" data-bldgback>← All buildings</button>
      <span style="font-size:24px">${ICONS[i.building]}</span>
      <div><div class="pt">${BUILDING_NAMES[i.building] || pretty(i.building)}</div>
      <div class="muted">${esc(d.name)} · commercial storage</div></div>
    </div>
    <div class="bprog">
      <div class="blab"><span>Under construction (next complex)</span><span>${pct(prog)}</span></div>
      <div class="meter"><span style="width:${100 * prog}%;background:var(--accent)"></span></div>
    </div>
    ${i.derelicts > 0 ? `<div class="bprog"><div class="blab"><span>Derelict complexes: <b class="down">${i.derelicts}</b></span><span>${rep > 0.005 ? `repairing next (${pct(rep)})` : 'unrepaired'}</span></div>
      <div class="meter"><span style="width:${100 * rep}%;background:var(--warn)"></span></div></div>` : ''}
    ${mf < 0.995 ? `<div class="bwarn${mf < 0.85 ? ' bad' : ''}">⚠ Under-maintained (${pct(mf)}).</div>` : ''}
    <div class="tiles">
      ${tile('Operational', `${i.buildings}`)}
      ${tile('Storage provided', `${num(i.storage)} <small>bn units</small>`)}
      ${tile('Storage / warehouse', num(i.storage_per_building))}
      ${tile('Maintenance', pct(mf))}
      ${st ? tile('Commercial storage full', pct(st.fill)) : ''}
    </div>
    <p class="muted" style="font-size:12px">Owners build warehouses when commercial storage is fuller than their target and stop when it is emptier. See the Goods tab for what is stored.</p>
  </div>`;
}

function worldBuildingDetail(b) {
  const rows = S.map.regions;
  const tot = rows.reduce((a, r) => a + (r.buildings ? r.buildings[b] : 0), 0);
  const uc = rows.reduce((a, r) => a + (r.under_construction ? r.under_construction[b] : 0), 0);
  const der = rows.reduce((a, r) => a + (r.derelicts ? r.derelicts[b] : 0), 0);
  const cap = rows.reduce((a, r) => a + (r.capacity ? r.capacity[b] : 0), 0);
  const tiles = [
    tile('Operational', `${tot}`),
    tile('Under construction', `+${uc.toFixed(1)}`),
    tile('Derelict', der > 0 ? `<span class="down">${der}</span>` : '0'),
    b === 'warehouse' ? tile('Storage', num(rows.reduce((a, r) => a + ((r.storage || {})[b] || 0), 0)) + ' bn units') : tile('Effective capacity / wk', num(cap)),
  ];
  const regRows = rows.map(r => {
    const rOp = r.buildings ? r.buildings[b] : 0;
    const rUc = r.under_construction ? r.under_construction[b] : 0;
    const rDer = r.derelicts ? r.derelicts[b] : 0;
    const rCap = r.capacity ? r.capacity[b] : 0;
    return `<tr class="bldgRow" data-sel="${r.region}" title="Inspect ${esc(r.name)}">
      <td>${esc(r.name.replace(' & North Africa', ''))}</td>
      <td>${rOp}</td>
      <td class="${rUc > 0.005 ? '' : 'muted'}">+${rUc.toFixed(1)}</td>
      <td class="${rDer > 0 ? 'down' : 'muted'}">${rDer}</td>
      <td>${b === 'warehouse' ? '–' : num(rCap)}</td>
      <td>${num((r.storage || {})[b] || 0)}</td>
    </tr>`;
  }).join('');
  return `<div class="bldgDetail">
    <div class="popHead"><button class="ghost small" data-bldgback>← All buildings</button>
      <span style="font-size:24px">${ICONS[b]}</span>
      <div><div class="pt">${BUILDING_NAMES[b]}</div>
      <div class="muted">World · click a region for local details</div></div>
    </div>
    <div class="tiles">${tiles.join('')}</div>
    <h4>By region</h4>
    <table class="t"><tr><th>Region</th><th>Active</th><th>Building</th><th>Derelict</th><th>Capacity / wk</th><th>Storage</th></tr>${regRows}</table>
  </div>`;
}

async function worldBuildings() {
  const rows = S.map.regions;
  const bs = Object.keys(rows[0].buildings || rows[0].capacity);
  if (S.building && bs.includes(S.building)) return worldBuildingDetail(S.building);
  S.building = null;
  const t = await api('/api/state/trade');
  let tmHtml = '';
  if (t.regions && t.regions.length) {
    const made = {};
    for (const r of t.regions) for (const b of r.output) for (const g of b.goods) {
      made[b.building] = made[b.building] || {};
      made[b.building][g.good] = (made[b.building][g.good] || 0) + g.output_value;
    }
    const world = Object.entries(made).map(([building, gs]) => ({ building, goods: Object.entries(gs).map(([good, output_value]) => ({ good, output_value })) }));
    tmHtml = outputTreemap(world, 'the world');
  }
  const totAll = bs.reduce((a, b) => a + rows.reduce((s, r) => s + (r.buildings ? r.buildings[b] : 0), 0), 0);
  const totDer = bs.reduce((a, b) => a + rows.reduce((s, r) => s + (r.derelicts ? r.derelicts[b] : 0), 0), 0);
  const tableRows = bs.map(b => {
    const tot = rows.reduce((a, r) => a + (r.buildings ? r.buildings[b] : 0), 0);
    const uc = rows.reduce((a, r) => a + (r.under_construction ? r.under_construction[b] : 0), 0);
    const der = rows.reduce((a, r) => a + (r.derelicts ? r.derelicts[b] : 0), 0);
    const st = rows.reduce((a, r) => a + ((r.storage || {})[b] || 0), 0);
    return `<tr class="bldgRow" data-bldg="${b}" title="Click for details">
      <td>${ICONS[b]} ${BUILDING_NAMES[b]}</td>
      <td>${tot}</td>
      <td class="${uc > 0.05 ? '' : 'muted'}">+${uc.toFixed(1)}</td>
      <td class="${der > 0 ? 'down' : 'muted'}">${der}</td>
      <td class="${st > 0 ? '' : 'muted'}">${num(st)}</td>
      <td class="muted" style="width:14px;text-align:right">›</td>
    </tr>`;
  }).join('');
  return `${tmHtml}<p class="summary">World total: <b>${totAll}</b> operational building complexes${totDer > 0 ? ` (<span class="down">${totDer} derelict</span>)` : ''}. Click a building for details.</p>
    <table class="t"><tr><th>Building</th><th>Active</th><th>Building</th><th>Derelict</th><th>Storage</th><th></th></tr>${tableRows}</table>`;
}

// ---------------------------------------------------------------- goods (feature stockpiling)
const GOOD_ICONS = { food: '🍞', clothing: '👕', household_goods: '🧺', luxury_goods: '💎', raw_materials: '🪨', chips: '💾', machines: '⚙️', robot_bodies: '🦾' };
const GOOD_GROUPS = [['consumer', 'Consumer goods'], ['input', 'Inputs'], ['capital', 'Capital goods']];
const weeks = v => v == null ? '–' : v > 999 ? '999+' : Number(v).toFixed(1);

function storageBar(label, x, parts) {
  if (!x || !x.capacity) return '';
  const fill = Math.min(1.2, x.fill || 0);
  const col = fill > 0.95 ? 'var(--bad)' : fill > 0.8 ? 'var(--warn)' : 'var(--good)';
  return `<div class="bprog" style="margin-top:8px"><div class="blab"><span><b>${label}</b> ${num(x.used)} of ${num(x.capacity)} bn units</span><span>${pct(x.fill)} full</span></div>
    <div class="meter" title="${label}: used / capacity"><span style="width:${Math.min(100, 100 * fill)}%;background:${col}"></span></div>
    ${parts ? `<div class="mixbar" style="margin-top:3px;height:6px">${parts.map(p => `<span title="${esc(p.t)} ${num(p.v)}" style="width:${100 * p.v / x.capacity}%;background:${p.c}"></span>`).join('')}</div>
      <div class="keyrow">${parts.map(p => `<span><i style="background:${p.c}"></i>${esc(p.t)} ${num(p.v)}</span>`).join('')}</div>` : ''}</div>`;
}

function storagePanel(st) {
  if (!st) return '';
  const c = st.commercial;
  return storageBar('Commercial', c, [{ t: `warehouses (${c.warehouse_buildings})`, v: c.warehouses, c: IND_COLORS.warehouse },
    { t: 'on-site at other buildings', v: c.on_site, c: '#6fb3ff' }]) + storageBar('Household pantries', st.household);
}

const GOOD_COLOR = '#ffc14d';
const coverTarget = g => (g.target_weeks_commercial || 0) + (g.target_weeks_household || 0);
const signed = v => v == null ? '–' : (v >= 0 ? '+' : '−') + num(Math.abs(v));

// one row per storable good, grouped like the trade treemaps; click opens the good (like pops)
function goodsTable(list) {
  return GOOD_GROUPS.map(([k, label]) => {
    const gs = list.filter(g => g.kind === k);
    if (!gs.length) return '';
    return `<h4>${label}</h4><table class="t"><tr><th>Good</th><th>Owners</th><th>Households</th><th>Weeks of cover</th><th>Net / wk</th><th></th></tr>
      ${gs.map(g => {
        const net = (g.flows_week || {}).net, tw = coverTarget(g);
        const low = tw && g.weeks_of_cover != null && g.weeks_of_cover < 0.5 * tw;
        return `<tr class="bldgRow" data-good="${g.good}" title="Click for details">
          <td>${GOOD_ICONS[g.good] || '📦'} ${pretty(g.good)}${g.robots ? ' <small class="muted">idle bodies</small>' : ''}</td>
          <td>${num(g.commercial)}</td>
          <td class="${g.household != null ? '' : 'muted'}">${g.household != null ? num(g.household) : '–'}</td>
          <td class="${low ? 'down' : ''}">${weeks(g.weeks_of_cover)}${tw ? ` <small class="muted">/ ${weeks(tw)}</small>` : ''}</td>
          <td class="${net == null || Math.abs(net) < 1e-6 ? 'muted' : net > 0 ? 'up' : 'down'}">${signed(net)}</td>
          <td class="muted" style="width:14px;text-align:right">›</td></tr>`;
      }).join('')}</table>`;
  }).join('');
}

const GOODS_NOTE = `<p class="muted" style="font-size:12px">Stocks in bn units (1 unit = 1 credit at 2026 prices). Weeks of cover: owners' and households' stock over the normal weekly use (target after the slash). Owners restock towards their targets and sell stock when the world market is short; households fill pantries out of their budgets and draw on them when shops run short or incomes fall. Click a good for details.</p>`;

function regionGoods(d) {
  if (S.good) {
    const g = d.goods_stock.find(x => x.good === S.good);
    if (g) return goodDetail(g, d.name);
    S.good = null;
  }
  const st = d.storage;
  return `<p class="summary">${esc(d.name)}: commercial storage ${pct(st.commercial.fill)} full, household pantries ${pct(st.household.fill)} full.${st.enabled ? '' : ' Stockpiling is switched off: only idle robot bodies are held.'}</p>
    ${storagePanel(st)}
    ${goodsTable(d.goods_stock)}
    ${GOODS_NOTE}`;
}

async function worldGoods() {
  const g = await api('/api/state/goods');
  if (S.good) {
    const rec = g.goods.find(x => x.good === S.good);
    if (rec) return goodDetail(rec, 'the world', g.regions);
    S.good = null;
  }
  const rows = g.regions.map(r => `<tr class="bldgRow" data-sel="${r.region}" title="Inspect ${esc(r.name)}">
      <td>${esc(r.name.replace(' & North Africa', ''))}</td>
      <td>${num(Object.values(r.goods).reduce((a, x) => a + (x.commercial || 0) + (x.household || 0), 0))}</td>
      <td>${pct(r.storage.commercial.fill)}</td><td>${r.storage.commercial.warehouse_buildings}</td><td>${pct(r.storage.household.fill)}</td>
      <td>${weeks((r.goods.food || {}).weeks_of_cover)}</td></tr>`).join('');
  return `<p class="summary">${esc(g.summary)}</p>
    ${storagePanel(g.storage)}
    ${goodsTable(g.goods)}
    <h4>By region</h4>
    <table class="t"><tr><th>Region</th><th>Reserves</th><th>Commercial full</th><th>Warehouses</th><th>Pantries full</th><th>Food (wks)</th></tr>${rows}</table>
    ${GOODS_NOTE.replace('Click a good for details.', 'Click a good for details, or a region for its goods.')}`;
}

// a page per good (feature stockpiling): stocks, this week's flows, pantries by pop, regions (world), history
function goodDetail(g, where, regions) {
  const fl = g.flows_week || {}, rb = g.robots, tw = coverTarget(g);
  const group = (GOOD_GROUPS.find(([k]) => k === g.kind) || [, ''])[1];
  let h = `<div class="popHead" style="--c:${GOOD_COLOR}"><button class="ghost small" data-goodback>← All goods</button>
    <span style="font-size:30px;line-height:1">${GOOD_ICONS[g.good] || '📦'}</span><div><div class="pt">${pretty(g.good)}</div>
    <div class="muted">${esc(group)} · stocks in ${esc(where)}</div></div></div>`;
  const tiles = [
    tile(rb ? 'Idle bodies held' : "Owners' stock", num(g.commercial) + ' bn'),
    g.household != null ? tile('Household pantries', num(g.household) + ' bn') : '',
    tile('Weeks of cover', weeks(g.weeks_of_cover) + (tw ? ` <small>target ${weeks(tw)}</small>` : '')),
    tile('Spoils / week', g.spoilage_per_week ? pct(g.spoilage_per_week) : 'nothing'),
    fl.net != null ? tile('Net change / week', signed(fl.net) + ' bn') : '',
    rb ? tile('Robots in service / idle', `${people(rb.active_m)} / ${people(rb.idle_m)}`) : '',
    rb && rb.unhoused_m ? tile('Robots without storage', people(rb.unhoused_m)) : '',
  ];
  h += `<div class="tiles">${tiles.join('')}</div>`;
  if (rb && rb.total_m) h += `<div class="meter" style="margin:4px 0 8px" title="share of robot bodies at work"><span style="width:${100 * (rb.active_m || 0) / rb.total_m}%;background:var(--robot)"></span></div>`;
  const flows = [['Unsold output stored', fl.stored], ['Bought to restock', fl.restocked], ['Sold from stock', -(fl.sold || 0)],
    ['Owners\' stock spoiled', -(fl.spoiled || 0)], ['Pantries refilled', fl.household_restocked],
    ['Drawn from pantries', -(fl.household_drawn || 0)], ['Pantries spoiled', -(fl.household_spoiled || 0)]]
    .filter(([, v]) => v != null && Math.abs(v) > 1e-9);
  if (flows.length) {
    const mx = Math.max(...flows.map(([, v]) => Math.abs(v)), 1e-9);
    h += `<h4>This week (bn units)</h4><div class="flow">${flows.map(([t, v]) => `<span>${t}</span>
      <div class="fb" style="width:${100 * Math.abs(v) / mx}%;background:${v >= 0 ? 'var(--good)' : 'var(--bad)'}"></div>
      <span class="fv">${signed(v)}</span>`).join('')}
      <span class="tot">Net change</span><span class="tot"></span><span class="fv tot">${signed(fl.net)}</span></div>`;
  }
  const pops = g.household_by_pop ? Object.entries(g.household_by_pop).filter(([, v]) => v > 1e-9) : [];
  if (pops.length) {
    const mx = Math.max(...pops.map(([, v]) => v), 1e-9);
    h += `<h4>Pantries by pop (bn units)</h4><div class="flow">${pops.map(([p, v]) => `<span>${esc(popName(p))}</span>
      <div class="fb" style="width:${100 * v / mx}%;background:${popColor(p)}"></div><span class="fv">${num(v)}</span>`).join('')}</div>`;
  }
  if (regions) {
    const rs = regions.map(r => ({ r, x: r.goods[g.good] || {} }));
    const tot = rs.reduce((a, { x }) => a + (x.commercial || 0) + (x.household || 0), 0);
    h += `<h4>By region</h4><table class="t"><tr><th>Region</th><th>Owners</th><th>Households</th><th>Share</th><th>Weeks of cover</th></tr>
      ${rs.map(({ r, x }) => `<tr class="bldgRow" data-sel="${r.region}" title="${esc(r.name)}: ${pretty(g.good)}">
        <td>${esc(r.name.replace(' & North Africa', ''))}</td><td>${num(x.commercial)}</td>
        <td class="${x.household != null ? '' : 'muted'}">${x.household != null ? num(x.household) : '–'}</td>
        <td>${pct(tot ? ((x.commercial || 0) + (x.household || 0)) / tot : 0)}</td><td>${weeks(x.weeks_of_cover)}</td></tr>`).join('')}</table>`;
  }
  h += `<p class="muted" style="font-size:12px">${rb ? 'Robot bodies without work are switched off and held as owners\' stock (in units at this week\'s body cost); they take commercial storage and don\'t wear out. Robots at work are pops.'
    : g.household != null ? 'Held by owners (warehouses and on-site storage) and by households (pantries in their homes).' : 'Held by owners, in warehouses and on-site storage.'}
    ${regions ? ' Click a region to see this good there.' : ''}</p>`;
  const series = [[`stock_comm.${g.good}`, rb ? 'Idle robot bodies (bn units)' : "Owners' stock (bn units)", num]];
  if (g.household != null) series.push([`stock_hh.${g.good}`, 'Household pantries (bn units)', num]);
  series.push([`stock_weeks.${g.good}`, 'Weeks of cover', f2], [`price.${g.good}`, S.region ? 'Price paid here (with import surcharge)' : 'World price', f2]);
  S.goodCharts = series;
  h += series.map(([, title], i) => `<div class="chartBox"><div class="ct">${title}</div><svg class="chart" data-goodchart="${i}" viewBox="0 0 440 150" preserveAspectRatio="none"></svg></div>`).join('');
  return h;
}

async function drawGoodCharts() {
  if (!S.good || !S.goodCharts || !S.goodCharts.length) return;
  const h = await api(`/api/history/multi?metrics=${S.goodCharts.map(s => s[0]).join(',')}&points=160${S.region ? '&region=' + S.region : ''}`);
  if (!h.dates.length) return;
  document.querySelectorAll('svg[data-goodchart]').forEach(svg => {
    const [mtr, , fmt] = S.goodCharts[Number(svg.dataset.goodchart)];
    drawChart(svg, { fmt, log: false, series: [{ m: mtr, c: GOOD_COLOR }] }, h);
  });
}

async function worldIndustry() {
  const rows = S.map.regions;
  const bs = Object.keys(rows[0].capacity).filter(b => b !== 'house');     // warehouses have no output capacity
  const colors = ['#6fb3ff', '#3f7fd0', '#5fd08a', '#ffc14d', '#ff7a66', '#b98cff', '#e083c6'];
  return `<h4>Where things are made (share of world capacity)</h4>
    ${bs.map(b => {
      const tot = rows.reduce((a, r) => a + r.capacity[b], 0);
      return hbar(`${ICONS[b]} ${BUILDING_NAMES[b]}`, rows.map((r, i) => ({ v: r.capacity[b], c: colors[i], t: r.name })), tot, num(tot));
    }).join('')}
    <div class="keyrow">${rows.map((r, i) => `<span><i style="background:${colors[i]}"></i>${esc(r.name.replace(' & North Africa', ''))}</span>`).join('')}</div>`;
}

// ---------------------------------------------------------------- charts
// Charts per worker pop and kind of work follow the game's list (feature worker-pops).
const chartDefs = () => { const wp = workerPops(); return [
  { title: 'People and machines (log scale)', log: true, fmt: people, series: [
    ...wp.map(w => ({ m: `workers.${w.pop}`, n: w.label.toLowerCase(), c: popColor(w.pop) })),
    { m: 'unemployed', n: 'without a job', c: '#ff7a66' }, { m: 'agents', n: 'agents', c: '#b98cff' }, { m: 'robots', n: 'robot bodies', c: '#ffc14d' }, { m: 'robots_deployed', n: 'robots at work', c: '#d99a26' }] },
  { title: 'Employment rate', fmt: pct, series: [...wp.map(w => ({ m: `employment_rate.${w.pop}`, n: w.label.toLowerCase(), c: popColor(w.pop) })),
    { m: 'unemployment_rate', n: 'unemployment (all)', c: '#ff7a66' }] },
  { title: 'Wages (2026 = 1)', fmt: f2, series: wp.map(w => ({ m: `wage_index.${w.work}`, n: workName(w.work), c: popColor(w.pop) })) },
  { title: 'GDP and real output (bn credits / week)', fmt: num, series: [{ m: 'gdp', n: 'GDP (current prices)', c: '#5ab0ff' },
    { m: 'real_gdp', n: 'real GDP (2026 prices)', c: '#5fd08a' }, { m: 'real_consumption', n: 'real household consumption', c: '#ffc14d' }] },
  { title: 'Income shares', fmt: pct, series: [{ m: 'wage_share', n: 'wages', c: '#6fb3ff' }, { m: 'owner_income_share', n: 'owners', c: '#5fd08a' }] },
  { title: 'Wellbeing by pop', fmt: f2, series: [{ m: 'wellbeing.capitalists', n: 'owners', c: '#5fd08a' },
    ...wp.map(w => ({ m: `wellbeing.${w.pop}`, n: workName(w.work), c: popColor(w.pop) }))] },
  { title: "Can't afford all basic needs", fmt: pct, series: [{ m: 'going_without', n: 'everyone', c: '#ffffff' },
    { m: 'going_without.employed', n: 'households with a job', c: '#5fd08a' }, { m: 'going_without.jobless', n: 'without a job', c: '#ff7a66' },
    { m: 'going_without_severe', n: 'less than half of them (everyone)', c: '#ffc14d' }] },
  { title: 'Income per person: with and without a job (credits / week)', fmt: num, series: [
    { m: 'income_per_person.employed', n: 'with a job', c: '#5fd08a' }, { m: 'income_per_person.jobless', n: 'without a job', c: '#ff7a66' }] },
  { title: 'Population by age (log scale)', log: true, fmt: people, series: [{ m: 'population', n: 'everyone', c: '#ffffff' },
    { m: 'children', n: 'children (0–19)', c: '#5fd08a' }, { m: 'working_age', n: 'working age (20–64)', c: '#6fb3ff' }, { m: 'retired', n: 'retired (65+)', c: '#e083c6' }] },
  { title: 'Births and deaths (millions a year)', fmt: people, series: [{ m: 'births', n: 'births', c: '#5fd08a' },
    { m: 'deaths', n: 'deaths', c: '#ffffff' }, { m: 'deaths_from_hardship', n: 'of which from hardship', c: '#ff7a66' }] },
  { title: 'Life expectancy (years)', fmt: f2, series: [{ m: 'life_expectancy', n: 'life expectancy', c: '#ffc14d' }] },
  { title: 'Deaths from hardship since 2026 (millions)', fmt: people, series: [{ m: 'hardship_deaths_total', n: 'died from hardship since 2026', c: '#ff7a66' }] },
  { title: 'Research done (2026 = 1, log scale)', log: true, fmt: f2, series: [{ m: 'research_units', n: 'research vs. 2026', c: '#7fb2ff' }] },
  { title: 'Share of work done by machines', fmt: pct, series: wp.map(w => ({ m: `machine_share.${w.work}`,
    n: `${workName(w.work)} work by ${w.kind === 'mental' ? 'agents' : 'robots'}`, c: popColor(w.pop) })) },
  { title: 'Prices (2026 = 1, log scale)', log: true, fmt: f2, series: [{ m: 'cpi', n: 'consumer prices', c: '#ffffff' },
    { m: 'price.food', n: 'food', c: '#5fd08a' }, { m: 'price.housing', n: 'housing', c: '#e083c6' }, { m: 'price.services', n: 'services', c: '#6fb3ff' },
    { m: 'price.luxury_goods', n: 'luxury goods', c: '#ffc14d' }, { m: 'price.compute', n: 'compute', c: '#b98cff' }] },
  { title: 'Inflation (yearly; below 0 = deflation)', fmt: v => (v >= 0 ? '+' : '') + (100 * v).toFixed(0) + '%', zero: true,
    series: [{ m: 'inflation', n: 'consumer prices vs. a year ago', c: '#ffc14d' }] },
]; };

function drawChart(svg, cfg, h) {
  const W = 440, H = 150, L = 44, B = 18, T = 6, Rm = 6;
  const all = cfg.series.flatMap(s => (h.series[s.m] || []).filter(v => v != null && (!cfg.log || v > 0)));
  if (!all.length) { svg.innerHTML = ''; return; }
  let lo = Math.min(...all), hi = Math.max(...all);
  if (!cfg.log) { if (lo > 0 && lo < hi * 0.6) lo = 0; if (cfg.zero) { lo = Math.min(lo, 0); hi = Math.max(hi, 0); } }
  if (hi === lo) { hi = hi * 1.1 + 1e-9; lo = lo * 0.9; }
  const ty = cfg.log ? v => Math.log10(v) : v => v;
  const yl = ty(lo), yh = ty(hi);
  const n = h.dates.length;
  const X = i => L + (W - L - Rm) * (n === 1 ? 0.5 : i / (n - 1));
  const Y = v => T + (H - T - B) * (1 - (ty(v) - yl) / (yh - yl || 1));
  let g = '';
  const ticks = cfg.log ? logTicks(lo, hi) : [0, 1, 2, 3].map(k => lo + (hi - lo) * k / 3);
  for (const t of ticks) g += `<line x1="${L}" x2="${W - Rm}" y1="${Y(t)}" y2="${Y(t)}" stroke="#263041" stroke-width="1"/><text x="${L - 4}" y="${Y(t) + 3}" text-anchor="end" font-size="10" fill="#8b96a8">${cfg.fmt(t)}</text>`;
  let lastYear = null;
  const span = (Number(h.dates[n - 1].slice(0, 4)) - Number(h.dates[0].slice(0, 4)));
  const every = span > 12 ? 5 : span > 5 ? 2 : 1;
  h.dates.forEach((d, i) => {
    const y = Number(d.slice(0, 4));
    if (y !== lastYear && y % every === 0 && (lastYear !== null || i === 0)) g += `<text x="${X(i)}" y="${H - 4}" text-anchor="middle" font-size="10" fill="#8b96a8">${y}</text>`;
    lastYear = y;
  });
  if (cfg.zero && lo < 0 && hi > 0) g += `<line x1="${L}" x2="${W - Rm}" y1="${Y(0)}" y2="${Y(0)}" stroke="#8b96a8" stroke-width="1" stroke-dasharray="3 3"/>`;
  for (const s of cfg.series) {
    const vals = h.series[s.m] || [];
    const pts = vals.map((v, i) => v == null || (cfg.log && v <= 0) ? null : `${X(i).toFixed(1)},${Y(v).toFixed(1)}`).filter(Boolean);
    if (pts.length) g += `<polyline points="${pts.join(' ')}" fill="none" stroke="${s.c}" stroke-width="2" vector-effect="non-scaling-stroke"/>`;
  }
  svg.innerHTML = g;
}
function logTicks(lo, hi) {
  const out = [];
  for (let e = Math.floor(Math.log10(lo)); e <= Math.ceil(Math.log10(hi)); e++) { const v = 10 ** e; if (v >= lo * 0.999 && v <= hi * 1.001) out.push(v); }
  if (out.length < 2) return [lo, hi];
  return out;
}

const AFTER = {
  pops() { drawPopCharts(); },
  goods() { drawGoodCharts(); },
  charts() { document.querySelectorAll('svg[data-chart]').forEach(svg => drawChart(svg, S.chartDefs[Number(svg.dataset.chart)], S.charts)); },
  policy() {
    document.querySelectorAll('#tabBody .lever input').forEach(inp => inp.addEventListener('change', async () => {
      const ch = { lever: inp.dataset.l, value: inp.value === '' ? null : Number(inp.value) };
      if (inp.dataset.k) ch.key = inp.dataset.k;
      if (inp.dataset.r) ch.region = inp.dataset.r;
      if (ch.value === null && !ch.region) return;
      try { await api('/api/levers', { changes: [ch] }); toast(`${pretty(ch.lever)}${ch.key ? ' · ' + pretty(ch.key) : ''} ${ch.region ? '(' + ch.region.replace('_', ' ') + ')' : ''} → ${ch.value ?? 'world value'}`); }
      catch { /* toast shown */ }
      refreshTab();
    }));
    document.querySelectorAll('#tabBody [data-tax-auto]').forEach(b => b.onclick = async () => {
      const auto = b.dataset.taxAuto === 'true';
      await api('/api/tax_mode', { auto, region: S.region || null });
      toast(`Income taxation ${S.region ? '(' + S.region.replace('_', ' ') + ') ' : ''}→ ${auto ? 'Automatic' : 'Manual'}`);
      refreshTab();
    });
    document.querySelectorAll('#tabBody [data-clear]').forEach(b => b.onclick = async () => {
      const [lever, key] = b.dataset.clear.split('|');
      const ch = { lever, value: null, region: S.region };
      if (key) ch.key = key;
      await api('/api/levers', { changes: [ch] });
      refreshTab();
    });
  },
};

// ---------------------------------------------------------------- investment tab (feature owner-investment)
const INV_NAME = id => id === 'robots' ? 'Robots' : BUILDING_NAMES[id] || pretty(id);
const INV_ICON = id => id === 'robots' ? '🤖' : ICONS[id] || '';
const INV_USE = [
  { m: 'invest_use.rd', n: 'research', c: '#7fb2ff' }, { m: 'invest_use.maintenance', n: 'maintenance', c: '#b98cff' },
  { m: 'invest_use.buildings', n: 'new buildings', c: '#5fd08a' }, { m: 'invest_use.robots', n: 'robots', c: '#ffc14d' },
  { m: 'invest_use.unspent', n: 'unspent (kept as cash)', c: '#5d6878' }];
function invTip(e, html) {
  let t = $('#invTip');
  if (!t) { t = document.createElement('div'); t.id = 'invTip'; t.className = 'invTip'; document.body.appendChild(t); }
  if (!html) { t.style.display = 'none'; return; }
  t.innerHTML = html; t.style.display = 'block';
  t.style.left = Math.min(e.clientX + 12, innerWidth - t.offsetWidth - 8) + 'px'; t.style.top = (e.clientY + 12) + 'px';
}
function invLadder(d) {
  const rows = d.funding_order;
  let cum = 0;
  rows.forEach(o => { o.start = cum; cum += o.want || 0; });
  const maxX = Math.max(cum, d.budget || 0, 1e-9) * 1.04;
  const x = v => (100 * v / maxX).toFixed(3) + '%';
  const body = rows.map(o => {
    const roiTxt = o.first ? 'first' : o.roi == null ? '–' : pct(o.roi);
    const below = !o.first && o.roi != null && o.hurdle != null && o.roi < o.hurdle && !(o.want > 0);
    const hurdleTxt = o.first || o.hurdle == null ? '–' : pct(o.hurdle);
    const nogap = !(o.gap > 1e-9);
    let bar = '';
    if (o.want > 0) {
      if (o.funded > 0) bar += `<span class="seg" style="left:${x(o.start)};width:max(2px,${x(o.funded)});background:var(--accent)"></span>`;
      if (o.want - o.funded > 1e-12) bar += `<span class="seg unf" style="left:${x(o.start + o.funded)};width:max(2px,${x(o.want - o.funded)})"></span>`;
    } else bar = `<span class="muted" style="font-size:11px">${nogap ? 'no gap' : below ? 'below hurdle' : '–'}</span>`;
    const share = o.want > 0 ? pct(o.funded / o.want) : '–';
    const head = o.first ? 'built first, after maintenance: the storage the stocks need' : `return ${roiTxt} a year (hurdle ${hurdleTxt})`;
    const tip = `<b>${INV_NAME(o.id)}</b><br>${head}<br>stock ${num(o.stock)} · target ${num(o.target)} · gap ${num(o.gap)}${o.id === 'robots' ? ' (millions)' : ' buildings'}<br>wanted ${num(o.want)} · funded ${num(o.funded)} bn credits / week`;
    return `<div class="ladRow" data-tip="${esc(tip)}"><span>${INV_ICON(o.id)} ${INV_NAME(o.id)}</span><span class="num">${roiTxt} <span class="muted">· ${hurdleTxt}</span></span><div class="ladTrack">${bar}</div><span class="num muted">${share}</span></div>`;
  }).join('');
  return `<div class="ladder"><div class="ladRow ladHead"><span>Option</span><span class="num">Return · hurdle</span><span></span><span class="num">Funded</span></div>
    <div class="ladBody">${body}<div class="ladBudget" style="--bx:${(d.budget || 0) / maxX}"><em>budget ${num(d.budget)}</em></div></div></div>
    <div class="cl invLegend"><span><i style="background:var(--accent)"></i>funded</span><span><i class="unf"></i>wanted, unfunded</span><span>│ money for new capital (bn credits / week)</span></div>`;
}
function invHeat(d) {
  const ids = d.options;
  const head = ids.map(id => `<th class="col" title="${INV_NAME(id)}">${INV_ICON(id)}</th>`).join('');
  const rows = d.regions.map(rw => `<tr><th><a href="#" data-sel="${rw.region}">${esc(rw.name)}</a></th>${rw.funded_share.map((v, k) => {
    const tip = `<b>${esc(rw.name)} · ${INV_NAME(ids[k])}</b><br>${v == null ? 'no gap, or below its hurdle' : pct(v) + ' of wanted spending funded'}`;
    if (v == null) return `<td class="none" data-tip="${esc(tip)}">·</td>`;
    return `<td data-tip="${esc(tip)}" style="background:color-mix(in srgb, var(--accent) ${Math.round(10 + 85 * v)}%, var(--bg2));color:${v > 0.55 ? '#0e1116' : 'var(--text)'}">${Math.round(100 * v)}</td>`;
  }).join('')}</tr>`).join('');
  return `<table class="heat"><tr><th></th>${head}</tr>${rows}</table>
    <p class="muted" style="font-size:12px">Share of each gap's wanted spending that was funded this week (darker = more). · = no gap, or a return below its hurdle. Click a region for its funding ladder.</p>`;
}
const invMetrics = () => [...(S.map && S.map.buildings || Object.keys(BUILDING_NAMES)).flatMap(b => [`buildings.${b}`, `target.${b}`]), 'robots', 'target.robots', ...INV_USE.map(u => u.m)];
TABS.investment = async function () {
  const reg = S.region;
  const d = await api(`/api/state/investment${reg ? '?region=' + reg : ''}`);
  let h = null;
  try { h = await api(`/api/history/multi?metrics=${invMetrics().join(',')}&points=160${reg ? '&region=' + reg : ''}`); } catch { /* old save */ }
  S.invHist = h;
  const ids = d.options || [];
  S.invIds = ids;
  const top = !d.available ? `<p class="muted">${esc(d.summary)}</p>`
    : reg ? `<p class="summary">${esc(d.summary)}</p><h4>Funding ladder <small>this week, best return first</small></h4>${invLadder(d)}`
      : `<p class="summary">${esc(d.summary)}</p><h4>Share of each gap funded <small>this week</small></h4>${invHeat(d)}`;
  const minis = ids.map((id, k) => `<div class="invMini"><div class="ct">${INV_ICON(id)} ${INV_NAME(id)}</div><svg data-mini="${k}" viewBox="0 0 220 90" preserveAspectRatio="none"></svg></div>`).join('');
  return `${top}
    <h4>Target vs. stock <small>solid = stock, dashed = target, shaded = gap${reg ? '' : ', all regions'}</small></h4>
    <div class="invMinis">${minis}</div>
    <div class="chartBox"><div class="ct">Investment money by use <small class="muted">share of owners' investment each week</small></div>
      <div class="cl">${INV_USE.map(u => `<span><i style="background:${u.c}"></i>${u.n}</span>`).join('')}</div>
      <svg class="chart" id="invStack" viewBox="0 0 440 150" preserveAspectRatio="none"></svg></div>`;
};
function invDrawMini(svg, id, h) {
  const W = 220, H = 90, L = 34, B = 14, T = 4;
  const st = h.series[id === 'robots' ? 'robots' : `buildings.${id}`] || [], tg = h.series[`target.${id}`] || [];
  const n = h.dates.length;
  const vals = [...st, ...tg].filter(v => v != null && isFinite(v));
  if (!vals.length || n < 2) { svg.innerHTML = ''; return; }
  const hi = Math.max(...vals) * 1.05 || 1;
  const X = i => L + (W - L - 4) * i / (n - 1), Y = v => T + (H - T - B) * (1 - v / hi);
  const line = arr => arr.map((v, i) => v == null ? null : `${X(i).toFixed(1)},${Y(v).toFixed(1)}`).filter(Boolean).join(' ');
  let area = '';
  const idx = [...Array(n).keys()].filter(i => st[i] != null && tg[i] != null);
  if (idx.length > 1) area = `<polygon points="${idx.map(i => `${X(i)},${Y(Math.max(st[i], tg[i]))}`).join(' ')} ${idx.slice().reverse().map(i => `${X(i)},${Y(Math.min(st[i], tg[i]))}`).join(' ')}" fill="var(--accent)" opacity=".25"/>`;
  const y0 = h.dates[0].slice(0, 4), y1 = h.dates[n - 1].slice(0, 4);
  svg.innerHTML = `<line x1="${L}" x2="${W - 4}" y1="${H - B}" y2="${H - B}" stroke="#263041"/>
    <text x="${L - 4}" y="${Y(hi / 1.05) + 3}" text-anchor="end" font-size="9" fill="#8b96a8">${num(hi / 1.05)}</text>
    <text x="${L - 4}" y="${H - B}" text-anchor="end" font-size="9" fill="#8b96a8">0</text>
    <text x="${L}" y="${H - 2}" font-size="9" fill="#8b96a8">${y0}</text><text x="${W - 4}" y="${H - 2}" text-anchor="end" font-size="9" fill="#8b96a8">${y1}</text>
    ${area}<polyline points="${line(tg)}" fill="none" stroke="var(--accent)" stroke-width="1.5" stroke-dasharray="4 3" vector-effect="non-scaling-stroke"/>
    <polyline points="${line(st)}" fill="none" stroke="var(--accent)" stroke-width="2" vector-effect="non-scaling-stroke"/>
    <line class="cross" y1="${T}" y2="${H - B}" stroke="#8b96a8" opacity="0"/>`;
  svg.onmousemove = e => {
    const r = svg.getBoundingClientRect(), vx = (e.clientX - r.left) * W / r.width;
    const i = Math.max(0, Math.min(n - 1, Math.round((vx - L) / (W - L - 4) * (n - 1))));
    const c = svg.querySelector('.cross'); c.setAttribute('x1', X(i)); c.setAttribute('x2', X(i)); c.setAttribute('opacity', 0.7);
    invTip(e, `<b>${INV_NAME(id)}</b> · ${h.dates[i]}<br>stock ${num(st[i])}<br>target ${num(tg[i])}<br>gap ${num(Math.max((tg[i] || 0) - (st[i] || 0), 0))}`);
  };
  svg.onmouseleave = () => { svg.querySelector('.cross').setAttribute('opacity', 0); invTip(null); };
}
function invDrawStack(svg, h) {
  const W = 440, H = 150, L = 44, B = 18, T = 6, Rm = 6;
  const n = h.dates.length;
  if (n < 2) { svg.innerHTML = ''; return; }
  const tot = [...Array(n).keys()].map(i => INV_USE.reduce((a, u) => a + Math.max((h.series[u.m] || [])[i] || 0, 0), 0));
  const X = i => L + (W - L - Rm) * i / (n - 1), Y = v => T + (H - T - B) * (1 - v);
  let g = '';
  for (const t of [0, 0.25, 0.5, 0.75, 1]) g += `<line x1="${L}" x2="${W - Rm}" y1="${Y(t)}" y2="${Y(t)}" stroke="#263041"/><text x="${L - 4}" y="${Y(t) + 3}" text-anchor="end" font-size="10" fill="#8b96a8">${100 * t}%</text>`;
  let base = new Array(n).fill(0);
  for (const u of INV_USE) {
    const s = h.series[u.m] || [];
    const top = base.map((b, i) => b + (tot[i] > 0 ? Math.max(s[i] || 0, 0) / tot[i] : 0));
    g += `<polygon points="${top.map((v, i) => `${X(i)},${Y(v)}`).join(' ')} ${base.map((v, i) => `${X(i)},${Y(v)}`).reverse().join(' ')}" fill="${u.c}" stroke="#181e28" stroke-width="1" vector-effect="non-scaling-stroke"/>`;
    base = top;
  }
  let last = null;
  h.dates.forEach((d, i) => { const y = Number(d.slice(0, 4)); if (y !== last && y % 5 === 0) g += `<text x="${X(i)}" y="${H - 4}" text-anchor="middle" font-size="10" fill="#8b96a8">${y}</text>`; last = y; });
  g += `<line class="cross" y1="${T}" y2="${H - B}" stroke="#e7ebf1" opacity="0" vector-effect="non-scaling-stroke"/>`;
  svg.innerHTML = g;
  svg.onmousemove = e => {
    const r = svg.getBoundingClientRect(), vx = (e.clientX - r.left) * W / r.width;
    const i = Math.max(0, Math.min(n - 1, Math.round((vx - L) / (W - L - Rm) * (n - 1))));
    const c = svg.querySelector('.cross'); c.setAttribute('x1', X(i)); c.setAttribute('x2', X(i)); c.setAttribute('opacity', 0.6);
    invTip(e, `<b>${h.dates[i]}</b> · ${num(tot[i])} bn credits / week<br>` + INV_USE.slice().reverse().map(u => `<i class="sw" style="background:${u.c}"></i>${u.n} ${tot[i] > 0 ? pct(((h.series[u.m] || [])[i] || 0) / tot[i]) : '–'}`).join('<br>'));
  };
  svg.onmouseleave = () => { svg.querySelector('.cross').setAttribute('opacity', 0); invTip(null); };
}
AFTER.investment = () => {
  const h = S.invHist;
  if (h && h.dates && h.dates.length) {
    document.querySelectorAll('#tabBody svg[data-mini]').forEach(svg => invDrawMini(svg, S.invIds[Number(svg.dataset.mini)], h));
    const st = $('#invStack'); if (st) invDrawStack(st, h);
  }
  document.querySelectorAll('#tabBody [data-tip]').forEach(el => {
    el.onmousemove = e => invTip(e, el.dataset.tip);
    el.onmouseleave = () => invTip(null);
  });
  invTip(null);
};

// links inside the panel that select a region
$('#tabBody').addEventListener('mouseover', e => {
  const pp = e.target.closest('[data-pop]');
  document.querySelectorAll('#tabBody [data-pop]').forEach(el => el.classList.toggle('hot', !!pp && el.dataset.pop === pp.dataset.pop));
});
$('#tabBody').addEventListener('click', e => {
  const pp = e.target.closest('[data-pop]');
  if (pp) { S.pop = pp.dataset.pop; refreshTab(true); return; }
  if (e.target.closest('[data-popback]')) { S.pop = null; refreshTab(true); return; }
  const bl = e.target.closest('[data-bldg]');
  if (bl) { S.building = bl.dataset.bldg; refreshTab(true); return; }
  if (e.target.closest('[data-bldgback]')) { S.building = null; refreshTab(true); return; }
  const gd = e.target.closest('[data-good]');
  if (gd) { S.good = gd.dataset.good; refreshTab(true); return; }
  if (e.target.closest('[data-goodback]')) { S.good = null; refreshTab(true); return; }
  const ind = e.target.closest('[data-ind]');       // output treemap tile -> its building detail
  if (ind) {
    S.building = ind.dataset.ind;
    setTab('buildings');
    return;
  }
  const a = e.target.closest('[data-sel]');
  if (a) { e.preventDefault(); selectRegion(a.dataset.sel); }
});

// ---------------------------------------------------------------- refresh loop
let mapBusy = false;
async function refreshMap() {
  if (mapBusy) return;
  mapBusy = true;
  try { S.map = await api('/api/state/map'); renderMap(); renderKpis(); } catch (e) { console.error(e); }
  mapBusy = false;
}
let pendingRefresh = null;
function scheduleRefresh() {
  if (pendingRefresh) return;
  const delay = S.tab === 'charts' || (S.tab === 'pops' && S.pop) || (S.tab === 'goods' && S.good) ? 1500 : 500;
  pendingRefresh = setTimeout(async () => { pendingRefresh = null; await refreshMap(); refreshTab(); }, delay);
}

function connect() {
  const ws = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws');
  ws.onmessage = ev => {
    const m = JSON.parse(ev.data);
    if (m.running !== undefined) showTime(m); else if (m.date) { $('#date').textContent = m.date; }
    if (m.type === 'restarting') { waitForRestart(); return; }
    if (m.type === 'new_game') { refreshMap().then(() => refreshTab(true)); return; }
    if (m.type === 'tick' && m.new_events && m.new_events.length) toast(m.new_events[m.new_events.length - 1].message);
    scheduleRefresh();
  };
  ws.onclose = () => setTimeout(connect, 2000);
}

// ---------------------------------------------------------------- controls & menu
function bindControls() {
  $('#speeds').innerHTML = [1, 2, 3, 4, 5].map(s => `<button data-s="${s}" title="${['1 s', '0.5 s', '0.25 s', '0.1 s', 'max'][s - 1]} per week">${'›'.repeat(s)}</button>`).join('');
  document.querySelectorAll('#speeds button').forEach(b => b.onclick = () => api('/api/time', { action: 'speed', value: Number(b.dataset.s) }).then(showTime));
  const toggle = () => api('/api/time', { action: S.time && S.time.running ? 'pause' : 'resume' }).then(showTime);
  $('#play').onclick = toggle;
  $('#step').onclick = () => api('/api/time', { action: 'advance', value: 1 }).then(showTime);
  $('#step52').onclick = () => api('/api/time', { action: 'advance', value: 52 }).then(showTime);
  document.addEventListener('keydown', e => {
    if (e.target.tagName === 'INPUT') return;
    if (e.code === 'Space') { e.preventDefault(); toggle(); }
    if (e.key === 'Escape') { $('#modal').classList.add('hidden'); selectRegion(null); }
  });
  document.querySelectorAll('#tabs button').forEach(b => b.onclick = () => setTab(b.dataset.tab));
  $('#worldBtn').onclick = () => selectRegion(null);

  $('#menuBtn').onclick = () => {           // start-of-game scenarios (feature owner-spending)
    const sel = $('#scenario');
    if (sel && S.map && S.map.scenarios && sel.options.length === 1)
      S.map.scenarios.forEach(s => { const o = document.createElement('option'); o.value = s.id; o.textContent = s.label; o.title = s.description; sel.appendChild(o); });
    if (sel && S.map) sel.value = S.map.scenario || '';
    openMenu();
  };
  $('#closeModal').onclick = () => $('#modal').classList.add('hidden');
  $('#modal').addEventListener('click', e => { if (e.target.id === 'modal') $('#modal').classList.add('hidden'); });
  $('#newGame').onclick = async () => {
    if (!confirm('Restart the simulation from 2026? The current game is lost.')) return;
    $('#menuMsg').textContent = 'Starting a new game…';
    await api('/api/new', { seed: Number($('#seed').value) || 1, scenario: $('#scenario').value || null });
    $('#menuMsg').textContent = '';
    $('#modal').classList.add('hidden');
    selectRegion(null);
    toast('New game started');
  };
  $('#restartServer').onclick = async () => {
    if (!confirm('Restart the server? It loads the code now on disk and starts a new game from 2026. The current game is lost.')) return;
    await api('/api/restart', {});
    waitForRestart();
  };
}
// ---------------------------------------------------------------- version & server restart
function showVersion(v) {
  S.version = v;
  const date = v.date ? ` · ${v.date}` : '';
  $('#version').textContent = v.label + date;
  $('#version').title = `Code version: git commit ${v.label}${date}. Server started ${new Date(v.started_at).toLocaleString()}.`;
  $('#menuVersion').textContent = v.label + date;
  $('#menuStarted').textContent = new Date(v.started_at).toLocaleString();
}
// After a restart the server comes back with a new start time; then reload the page so the
// dashboard's own files are the new version too.
async function waitForRestart() {
  if (waitForRestart.busy) return;
  waitForRestart.busy = true;
  S.time = { ...S.time, running: false };
  $('#menuMsg').textContent = 'Restarting the server…';
  toast('Restarting the server…');
  const before = S.version && S.version.started_at;
  for (let i = 0; i < 90; i++) {
    await new Promise(r => setTimeout(r, 1000));
    try {
      const r = await fetch('/api/version', { cache: 'no-store' });
      if (r.ok && (await r.json()).started_at !== before) { location.reload(); return; }
    } catch { /* still down */ }
  }
  waitForRestart.busy = false;
  $('#menuMsg').textContent = '';
  toast('The server did not come back within 90 s');
}
function openMenu() {
  $('#modal').classList.remove('hidden');
}

// ---------------------------------------------------------------- population: treemap, pop list, pop detail
function squarify(items, x, y, w, h) {
  const out = [];
  let rest = items.filter(it => it.a > 0).sort((p, q) => q.a - p.a);
  while (rest.length) {
    const short = Math.min(w, h);
    const worst = row => {
      const s = row.reduce((t, r) => t + r.a, 0), mx = Math.max(...row.map(r => r.a)), mn = Math.min(...row.map(r => r.a));
      return Math.max(short * short * mx / (s * s), s * s / (short * short * mn));
    };
    const row = [rest[0]];
    let i = 1;
    while (i < rest.length && worst([...row, rest[i]]) <= worst(row)) row.push(rest[i++]);
    const s = row.reduce((t, r) => t + r.a, 0);
    if (w >= h) { const cw = s / h; let cy = y; for (const r of row) { const rh = r.a / cw; out.push({ ...r, x, y: cy, w: cw, h: rh }); cy += rh; } x += cw; w -= cw; }
    else { const ch = s / w; let cx = x; for (const r of row) { const rw = r.a / ch; out.push({ ...r, x: cx, y, w: rw, h: ch }); cx += rw; } y += ch; h -= ch; }
    rest = rest.slice(i);
  }
  return out;
}

const MIN_SHARE = 0.005;   // pops below 0.5% of the population get no tile (no slivers); the list still shows them

function treemap(d) {
  const W = Math.max(280, $('#tabBody').clientWidth - 30), H = 230;
  const total = d.pops.reduce((t, p) => t + p.people_m, 0) || 1;
  // true sizes; pops below MIN_SHARE are left out so the treemap has no slivers (the list shows every pop)
  const sized = d.pops.filter(p => p.people_m / total >= MIN_SHARE).map(p => ({ pop: p, v: p.people_m / total }));
  const vt = sized.reduce((t, s) => t + s.v, 0);
  const groups = [['Humans', sized.filter(s => s.pop.kind === 'human')], ['Machines', sized.filter(s => s.pop.kind !== 'human')]]
    .map(([name, items]) => ({ name, items, a: items.reduce((t, s) => t + s.v, 0) / vt * W * H }));
  let html = '';
  for (const g of squarify(groups, 0, 0, W, H)) {
    const tiles = squarify(g.items.map(s => ({ ...s, a: s.v / vt * W * H })), g.x, g.y, g.w, g.h);
    for (const t of tiles) {
      const p = t.pop, big = t.w > 74 && t.h > 34;
      html += `<div class="tm" data-pop="${p.pop}" title="${esc(p.label)}: ${people(p.people_m)} (${pct(p.share)})"
        style="left:${100 * t.x / W}%;top:${100 * t.y / H}%;width:${100 * t.w / W}%;height:${100 * t.h / H}%;background:${popColor(p.pop)}">
        ${big ? `${esc(p.label)}<small>${pct(p.share)}</small>` : ''}</div>`;
    }
    if (g.w > 60) html += `<div class="grp" style="left:${100 * g.x / W}%;top:${100 * g.y / H}%">${g.name}</div>`;
  }
  return `<div class="treemap">${html}</div>`;
}

function popList(d) {
  const row = p => `<div class="pr" data-pop="${p.pop}">${popAvatar(p.pop, p.label)}<b>${esc(p.label)}</b>
    <span class="pc">${pct(p.share)}${p.machine && p.machine.working_share != null && p.machine.working_share < 0.995 ? ` <small class="muted" title="share at work">${pct(p.machine.working_share)} working</small>` : ''}</span><span class="pn">${people(p.people_m)}</span><span class="chev">›</span></div>`;
  const by = kind => d.pops.filter(p => kind ? p.kind === 'human' : p.kind !== 'human').sort((a, b) => b.people_m - a.people_m).map(row).join('');
  return `<div class="popList"><div class="sep">Humans · ${people(d.humans_m)}</div>${by(true)}
    <div class="sep">Machines · ${people(d.population_m - d.humans_m)}</div>${by(false)}
    ${d.idle_robot_bodies_m > 0 ? `<div class="muted" style="font-size:12px;padding:4px 0">+ ${people(d.idle_robot_bodies_m)} idle robot bodies: switched off, capital rather than a pop (see Industry)</div>` : ''}</div>`;
}

async function popsTab() {
  const d = await api(`/api/state/pops${S.region ? '?region=' + S.region : ''}`);
  S.popsData = d;
  if (S.pop) {
    const rec = d.pops.find(p => p.pop === S.pop);
    if (rec) return popDetail(rec, d);
    S.pop = null;
  }
  return `<h4>Population · ${people(d.population_m)}</h4>${treemap(d)}${popList(d)}
    <p class="muted" style="font-size:12px">Agents and robots are counted per unit, where their owners live, by the work they do this week
    (machines switch work freely). Idle agents stay in the role they last had, as a reserve their owners pay for; idle robot bodies are capital, shown in the Industry tab. One agent does
    ${f2(d.pops.find(p => p.kind === 'agent').machine.worker_equivalent)} of a human's mental work, one robot
    ${f2(d.pops.find(p => p.kind === 'robot').machine.worker_equivalent)} of a human's physical work. Pops under 0.5% of the population are left out of the map but listed below it. Click a pop for details.</p>
    ${S.region ? '' : await worldPops()}`;
}

function popDetail(p, d) {
  const human = p.kind === 'human', m = p.machine || {};
  const per = human ? 'person' : p.kind;
  let h = `<div class="popHead" style="--c:${popColor(p.pop)}"><button class="ghost small" data-popback>← All pops</button>
    ${popAvatar(p.pop, p.label, 'popAv lg')}<div><div class="pt">${esc(p.label)}</div>
    <div class="muted">${people(p.people_m)} · ${pct(p.share)} of ${esc(d.name)}'s population</div></div></div>`;
  if (!d.details_available) h += `<p class="muted">Income and spending details appear after the next simulated week.</p>`;
  const tiles = human ? [
    tile(`Income / ${per} / wk`, num(p.income_per_person_week)), tile(`Spending / ${per} / wk`, num(p.spending_per_person_week)),
    tile('Wellbeing', f2(p.wellbeing)), tile(`Savings / ${per}`, num(p.savings_per_person)),
    p.investment_per_person_week != null ? tile(`Invests / ${per} / wk`, num(p.investment_per_person_week)) : '',
    p.employment_rate != null ? tile('Have a job', pct(p.employment_rate)) : '',
    p.with_job_m != null ? tile('Workers with / without job', people(p.with_job_m) + ' / ' + people(p.without_job_m)) : '',
    p.age_groups ? tile('Children / working age / retired', [p.age_groups.children_m, p.age_groups.working_age_m, p.age_groups.retired_m].map(people).join(' / ')) : '',
    p.going_without != null ? tile('Going without basics', pct(p.going_without) + ` <small>${pct(p.going_without_severe)} severely</small>`) : '',
  ] : [
    tile(`Earns / ${per} / wk`, num(p.income_per_person_week)), tile(`Running cost / wk`, num(p.spending_per_person_week)),
    tile('Does of a human job', pct(m.worker_equivalent)), ...Object.entries(m.capability_by_work || {}).map(([work, v]) => tile('Can do', pct(v) + ` of ${workName(work)} work`)),
    m.working_share != null ? tile('Working / idle (reserve)', pct(m.working_share) + ` <small>${people(m.working_m)} / ${people(p.people_m - m.working_m)}</small>`) : '',
  ];
  h += `<div class="tiles">${tiles.join('')}</div>`;
  if (p.households) {           // households with and without a job (feature going-without)
    const e = p.households.employed, j = p.households.jobless;
    const cell = (x, f) => x != null ? f(x) : '–';
    h += `<h4>Households with and without a job</h4>
      <table class="hh"><tr><th></th><th>With a job</th><th>Without a job</th></tr>
      <tr><td>People (with dependents)</td><td>${people(e.people_m)}</td><td>${people(j.people_m)}</td></tr>
      <tr><td>Income / person / wk</td><td>${cell(e.income_per_person_week, num)}</td><td>${cell(j.income_per_person_week, num)}</td></tr>
      <tr><td>Can't afford all basic needs</td><td>${cell(e.going_without, pct)}</td><td>${cell(j.going_without, pct)}</td></tr>
      <tr><td>Less than half of them</td><td>${cell(e.going_without_severe, pct)}</td><td>${cell(j.going_without_severe, pct)}</td></tr></table>
      <p class="muted" style="font-size:12px">With a job: wages after tax. Without: unemployment benefit. Both get any basic income, and savings are shared per head. Incomes vary within each group; the shares count the people below what their basic needs cost after public services.</p>`;
  }
  if (p.income) {
    const mx = Math.max(...p.income.map(i => Math.abs(i.per_person_week || 0)), 1e-9);
    h += `<h4>Where the money comes from (per ${per} / week)</h4><div class="flow">${p.income.map(i => `<span>${esc(i.source)}</span>
      <div class="fb" style="width:${100 * Math.abs(i.per_person_week) / mx}%;background:${i.per_person_week >= 0 ? 'var(--good)' : 'var(--bad)'}"></div>
      <span class="fv">${i.per_person_week >= 0 ? '' : '−'}${num(Math.abs(i.per_person_week))}</span>`).join('')}
      <span class="tot">Net income</span><span class="tot"></span><span class="fv tot">${num(p.income_per_person_week)}</span></div>`;
  }
  if (p.needs) {
    const labels = { basic: 'Basic', everyday: 'Everyday', luxury: 'Luxury', running: 'Running' };
    h += `<h4>${human ? 'Needs met' : 'Able to run (compute available)'}</h4>${Object.entries(p.needs).map(([k, v]) => `<div class="needRow"><span>${labels[k]}</span>
      <div class="meter"><span style="width:${100 * v}%;background:${mixColor(PALETTES.good, v)}"></span></div><span>${pct(v)}</span></div>`).join('')}`;
    if (human) h += `<p class="muted" style="font-size:12px">Basic: food, housing, health care, energy, clothing. Everyday: household goods, services, compute. Comfort: up to twice the needs again, on more and better ordinary things. Luxury: whatever is left, on luxury goods, services and housing.</p>`;
  }
  if (p.goods) {
    const mx = Math.max(...p.goods.map(g => Math.max((g.bought_per_person || 0) + (g.provided_per_person || 0), g.need_per_person || 0)), 1e-9);
    h += `<h4>${human ? 'What they buy' : 'What it uses'} (units per ${per} / week)</h4>
      <div class="goodRow muted" style="font-size:11px"><span>Good</span><span>bought${human ? ' · <span style="color:#9fb3c8">public</span>' : ''} · <span style="color:#fff">|</span> ${human ? 'basic + everyday need' : 'full need'}</span><span>Spent</span><span>Short</span></div>
      ${p.goods.map(g => `<div class="goodRow"><span>${pretty(g.good)}<span class="tag">${g.tier}</span></span>
        <div class="gb"><span style="width:${100 * (g.bought_per_person || 0) / mx}%;background:${popColor(p.pop)}"></span>${g.provided_per_person ? `<span class="prov" style="left:${100 * (g.bought_per_person || 0) / mx}%;width:${100 * g.provided_per_person / mx}%" title="public services"></span>` : ''}${g.need_per_person ? `<em style="left:${100 * g.need_per_person / mx}%"></em>` : ''}</div>
        <span>${num(g.spend_per_person)}</span><span class="${g.shortage > 0.005 ? 'down' : 'muted'}">${g.shortage > 0.005 ? pct(g.shortage) : '–'}</span></div>`).join('')}`;
  }
  if (!human) h += `<p class="muted" style="font-size:12px">${p.kind === 'agent' && p.role ? `The agents doing ${workName(p.role)} work, and the idle ones that last did it: a reserve owners keep and pay for in full, ready to work again (a share of the reserve is retired each week). Agents switch to other work whenever it pays more.`
    : p.role ? `The robots doing ${workName(p.role)} work this week; they switch to other work they can do whenever it pays more. Idle robot bodies are switched off and shown as capital in the Industry tab.` : ''}
    ${esc(m.note || '')}</p>`;
  const series = human ? [[`income_per_person.${p.pop}`, 'Income per person / week', num], [`wellbeing.${p.pop}`, 'Wellbeing', f2]] : [];
  if (p.employment_rate != null) series.unshift([`employment_rate.${p.pop}`, 'Share with a job', pct]);
  if (p.pop !== 'capitalists') series.unshift([p.headcount_metric || p.pop, 'Headcount', people]);
  S.popCharts = series;
  h += series.map(([mtr, title], i) => `<div class="chartBox"><div class="ct">${title}</div><svg class="chart" data-popchart="${i}" viewBox="0 0 440 150" preserveAspectRatio="none"></svg></div>`).join('');
  return h;
}

async function drawPopCharts() {
  if (!S.pop || !S.popCharts || !S.popCharts.length) return;
  const h = await api(`/api/history/multi?metrics=${S.popCharts.map(s => s[0]).join(',')}&points=160${S.region ? '&region=' + S.region : ''}`);
  if (!h.dates.length) return;
  document.querySelectorAll('svg[data-popchart]').forEach(svg => {
    const [mtr, , fmt] = S.popCharts[Number(svg.dataset.popchart)];
    drawChart(svg, { fmt, log: false, series: [{ m: mtr, c: popColor(S.pop) }] }, h);
  });
}


// ---------------------------------------------------------------- boot
(async function boot() {
  buildMap(); buildChips(); bindControls();
  showTime(await api('/api/time'));
  api('/api/version').then(showVersion).catch(console.error);
  await refreshMap();
  refreshTab(true);
  connect();
})();
