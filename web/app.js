import { drawBoard } from './board.js';
import { attachCaseBrowser, loadCase, drawServingCase } from './cases.js';

const view = document.querySelector('#view');
const notice = document.querySelector('#notice');
const dialog = document.querySelector('#dialog');
const body = document.querySelector('#dialog-body');
const repo = 'https://github.com/LE-TAPU-KOKO/maze-relay/blob/main/evidence/';
const colors = ['#b5aafa', '#d5fa6d'];
const $ = (selector, root = document) => root.querySelector(selector);
const escapeHTML = value => String(value ?? '—').replace(/[&<>"']/g, char =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);
const safe = escapeHTML;
const number = (value, digits = 0) => Number.isFinite(value)
  ? value.toLocaleString('en-US', { maximumFractionDigits: digits }) : '—';
const pct = (value, digits = 1) => Number.isFinite(value) ? number(100 * value, digits) + '%' : '—';
const ms = value => Number.isFinite(value) ? number(value) + ' ms' : '—';
const human = value => safe(String(value ?? 'unassigned').replaceAll('_', ' '));
const state = {
  page: 'overview', data: null, live: false, user: null, runs: [], follow: true, filter: 'all',
  phase: 'ab', edition: 'reference-v1', arena: null, frame: 0, playing: false
};

const name = key => safe(state.data?.models?.[key]?.label ?? (key === 'rescue' ? 'Verified rescue' : '—'));
const badge = (label, color = '') => `<span class="badge ${color}"><i></i>${safe(label)}</span>`;
const title = (heading, subtitle, extra = '') => `<header class="headline"><div><h1>${heading}</h1><p>${subtitle}</p></div>${extra}</header>`;
const stat = (value, label) => `<article class="card stat"><b>${value}</b><p>${label}</p></article>`;
const summary = slug => state.data.studies.find(study => study.id === slug).result;
let feed;
let animation;

async function api(path, payload) {
  const result = await fetch(path, {
    headers: payload ? { 'Content-Type': 'application/json' } : {},
    method: payload ? 'POST' : 'GET',
    body: payload ? JSON.stringify(payload) : undefined,
    signal: AbortSignal.timeout(payload && path === '/api/solve' ? 95_000 : 6_000)
  });
  if (!result.headers.get('content-type')?.includes('application/json')) {
    throw new Error('The relay API is unavailable.');
  }
  const data = await result.json();
  if (!result.ok) {
    const detail = data.detail;
    throw new Error(typeof detail === 'string' ? detail : detail?.[0]?.msg ?? 'The request did not complete.');
  }
  return data;
}

function message(text = '') {
  notice.textContent = text;
  notice.hidden = !text;
}

function pop(markup) {
  body.innerHTML = markup;
  if (!dialog.open) dialog.showModal();
}

function openPage() {
  if (!state.data || location.hash === '#content') return;
  const [hash, selection, casePosition] = location.hash.slice(1).split('/');
  const page = hash === 'history' ? 'monitor' : hash;
  state.page = (['overview', 'monitor', 'arena', 'experiments', 'evaluation', 'research'].includes(page) ? page : 'overview');
  if (state.page === 'experiments' && state.data.studies.some(study => study.id === selection)) state.phase = selection;
  if (state.page === 'evaluation' && state.data.editions.some(edition => edition.id === selection)) state.edition = selection;
  document.querySelectorAll('nav a').forEach(link => {
    if (link.hash === '#' + state.page) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  });
  if (state.page !== 'arena') halt();
  message();
  if (state.page === 'arena' && selection && casePosition !== undefined) {
    const hashAtLoad = location.hash;
    halt();
    void loadCase('benchmarks', selection, Number(casePosition)).then(record => {
      if (record && location.hash === hashAtLoad) {
        state.arena = record;
        state.frame = maxFrame(record);
        render();
      }
    }).catch(error => message(error.message));
  }
  render();
}

function overview() {
  const result = summary('ab');
  const calibrated = summary('aa');
  return `<section class="card hero">
    <div class="hero-copy"><h1>Put model releases<br> <span class="word">to the test.</span></h1>
      <p>Run head-to-head matches, benchmark both models on sealed inputs, and release the winner through Flagsmith with verified outcomes and per-segment safety rules.</p>
      <div class="actions"><a class="button primary" href="#arena">Enter the Arena →</a><a class="button" href="#experiments/ab">View release results</a></div>
    </div>
    <div class="hero-diagram"><canvas id="hero-maze" width="660" height="660" aria-label="A verified model path on the archived faceoff board"></canvas>${badge('30 × 30 · verified replay')}</div>
  </section>
  <div class="stats">
    ${stat(number(result.identities), 'Release study exposures')}
    ${stat('+' + pct(result.native_lift, 2), 'Flagsmith estimated relative lift')}
    ${stat(number(calibrated.identities), 'Calibration exposures')}
    ${stat(number(state.data.tokens), 'Tokens for a projected agent read')}
  </div>
  <div class="section-title"><h2>Workspace</h2></div>
  <div class="feature-grid">
    ${feature('monitor','Run monitor','Inspect what Flagsmith assigned, what actually served, and how a request reached fallback.')}
    ${feature('arena','1v1 arena','Run two models on the same puzzle or replay a verified match step by step.')}
    ${feature('experiments','Native experiments','Follow enrollment, scorecards, Bayesian inference, and release decisions for each study.')}
    ${feature('evaluation','Benchmark editions','Rank pinned adapters on matched evaluation workloads and inspect verified results by difficulty.')}
  </div>`;
}

const feature = (key, label, copy) => `<a class="card feature" href="#${key}" aria-label="${label}"><h3>${label}</h3><p>${copy}</p><span class="link positive" aria-hidden="true">↗</span></a>`;

function monitor() {
  const local = state.live && state.user;
  return title('Run monitor', 'Follow serving decisions from Flagsmith assignment through model verification and fallback.',
      local ? `<button id="follow" class="button">${state.follow ? 'Pause stream' : 'Resume stream'}</button>` : badge('Archived serving receipts')) +
    `<div class="two-col"><div class="stack"><article class="card">
      <div class="card-header"><div><h2>Serving activity</h2><p>${local ? 'Server-sent request receipts · most recent first' : 'Selected receipts from the recorded release'}</p></div></div>
      <div id="monitor-stats" class="metrics-line"></div>
      <div class="filters" aria-label="Filter request receipts">
        ${[['all','All requests'],['hrm','HRM'],['wsp','LoopedWSP'],['rescue','Fallback']].map(([id,label]) =>
          `<button data-filter="${id}" aria-pressed="${state.filter === id}">${label}</button>`).join('')}
      </div>
      <div class="scroll"><table><thead><tr><th>Request</th><th>Assigned</th><th>Served</th><th>Latency</th><th>Result</th></tr></thead><tbody id="run-rows"></tbody></table></div>
      <p id="no-runs" class="empty" hidden>No receipts match this filter.</p>
    </article></div><div class="stack">
      <article class="card"><div class="card-header"><h2>Release policy archive</h2>${badge('Flagsmith', 'good')}</div><dl class="rule-list">
        <div><dt>Standard traffic</dt><dd>LoopedWSP · 100% after release</dd></div>
        <div><dt>Strict latency · below 1.5 s</dt><dd>Sapient HRM · segment override</dd></div>
        <div><dt>Failure or emergency stop</dt><dd>Verified solver · excluded from primary conversions</dd></div>
      </dl></article>
      ${local ? `<article class="card"><div class="card-header"><h2>Dispatch request</h2></div>
        <form id="dispatch" class="settings">
          <label>Fixture<select name="fixture"><option value="1">Training maze 01</option><option value="2">Training maze 02</option><option value="weighted">Weighted terrain · safety probe</option><option value="custom">Custom maze</option></select></label>
          <label>Requested SLA<select name="sla"><option value="20000">Standard · 20 s</option><option value="1250">Strict · 1.25 s</option><option value="1499">Threshold · 1,499 ms</option><option value="1500">Threshold · 1,500 ms</option></select></label>
          <label>Execution<select name="mode"><option value="serve">One serving assignment</option><option value="shadow">Serve + isolated shadow</option></select></label>
          <button class="primary" type="submit">Send inference →</button>
        </form></article>` : state.live
          ? '<button data-join class="button primary">Join local session to dispatch</button>'
          : '<p class="hint">This deployment shows the release archive. The Docker relay provides live dispatch and an event stream backed by your Flagsmith environment.</p>'}
    </div></div>`;
}

function updateMonitor() {
  const rows = $('#run-rows');
  if (!rows) return;
  const records = (state.live && state.user ? state.runs : state.data.runs).filter(run => run.mode !== 'arena');
  const visible = records.filter(run => state.filter === 'all' || run.served === state.filter);
  rows.innerHTML = visible.map((run, i) =>
    `<tr><td><button class="table-button" data-receipt="${i}">${safe(run.profile ?? run.id?.slice(0, 10))}</button><small>${safe(run.puzzle)}</small></td>
    <td>${name(run.assigned)}<small>${safe(run.variant)}</small></td><td>${name(run.served)}</td>
    <td>${ms(run.ms)}</td><td class="${run.served === 'rescue' ? 'warn-text' : 'positive'}">${human(run.reason ?? run.status)}</td></tr>`).join('');
  $('#no-runs').hidden = visible.length > 0;
  const rescues = records.filter(run => run.served === 'rescue').length;
  const timings = records.filter(run => Number.isFinite(run.ms)).map(run => run.ms).sort((a, b) => a - b);
  $('#monitor-stats').innerHTML = `<div><b>${records.length}</b><span>Visible receipts</span></div>
    <div><b>${rescues}</b><span>Fallbacks in sample</span></div><div><b>${ms(timings[Math.ceil(timings.length * .95) - 1])}</b><span>Sample p95</span></div>`;
  rows.querySelectorAll('[data-receipt]').forEach(button => button.onclick = () => inspectReceipt(visible[Number(button.dataset.receipt)]));
}

function inspectReceipt(run) {
  const details = [
    ['Flagsmith identity', run.identity], ['Traits', run.traits && JSON.stringify(run.traits)],
    ['Experiment', run.experiment], ['Assigned', state.data.models[run.assigned]?.label],
    ['Variant key', run.variant], ['Served', state.data.models[run.served]?.label ?? run.served],
    ['Latency', ms(run.ms)], ['Process boot', run.boot], ['Verifier', run.reason],
    ['Shadow verifier', run.shadow?.reason], ['Shadow latency', run.shadow && ms(run.shadow.model_ms)]
  ].filter(([, value]) => value != null);
  pop(`<h2>Request receipt</h2><div class="dialog-stack">
    <dl class="rule-list card">${details.map(([key, value]) => `<div><dt>${key}</dt><dd class="code-wrap">${safe(value)}</dd></div>`).join('')}</dl>
    ${run.grid ? '<canvas id="receipt-maze" width="600" height="600" aria-label="Verified serving path"></canvas>' : ''}</div>`);
  if (run.grid) drawBoard($('#receipt-maze'), run.grid, run.path, run.served === 'rescue' ? '#ffc787' : colors[1]);
}

function join() {
  pop(`<h2>Join the local lab</h2><form id="join" class="dialog-stack">
    <p>A lab invitation activates the Flagsmith participant segment.</p>
    <label>Invitation code<input name="invite" aria-label="Invitation code" type="password" autocomplete="off"></label>
    <button type="submit" class="primary">Join lab</button><p id="join-result" aria-live="polite"></p>
  </form>`);
  $('#join').onsubmit = async event => {
    event.preventDefault();
    const form = event.currentTarget;
    try {
      state.user = await api('/api/join', { invite: new FormData(form).get('invite') });
      dialog.close();
      await Promise.all([listen(), updateRules(), updateEditions()]);
      render();
    } catch (error) {
      $('#join-result').textContent = error.message;
    }
  };
}

function remember(run) {
  state.runs = [run, ...state.runs.filter(item => item.id !== run.id)].slice(0, 40);
  if (state.page === 'monitor') updateMonitor();
}

async function listen() {
  feed?.close();
  if (!state.user) return;
  try {
    state.runs = await api('/api/runs');
    if (state.page === 'monitor') updateMonitor();
  } catch (error) {
    message(error.message);
  }
  $('#connection').innerHTML = '<i></i> Relay connected';
  $('#connection').classList.add('good');
  if (!state.follow) return;
  feed = new EventSource('/api/stream');
  feed.onmessage = event => remember(JSON.parse(event.data));
  feed.onerror = () => { $('#connection').textContent = 'Stream reconnecting'; };
  feed.onopen = () => { $('#connection').innerHTML = '<i></i> Relay connected'; };
}

async function infer(payload) {
  const request_id = crypto.randomUUID();
  for (let attempt = 0; attempt < 10; attempt++) {
    const result = await api('/api/solve', { ...payload, request_id });
    if (result.status !== 'running') return result;
    await new Promise(resolve => setTimeout(resolve, 750));
  }
  throw new Error('The request is still running. Inspect the activity stream.');
}

async function dispatch(values, customGrid) {
  const fixture = values.fixture;
  const grid = customGrid ?? (fixture === 'weighted' ? 'S9G   ###' : (await api('/api/puzzle/' + fixture)).grid);
  const run = await infer({ grid, mode: values.mode, sla_ms: Number(values.sla) });
  remember(run);
  if (state.page === 'monitor') inspectReceipt(run);
}

function archiveEdition() {
  return state.archiveEdition ?? location.hash.split('/')[1] ?? 'reference-v1';
}

function arena() {
  const match = state.arena ?? state.data.replay;
  const roster = state.rules?.models ?? [];
  const options = (side) => roster.map(model =>
    `<option value="${safe(model.id)}" ${state.choices?.[side] === model.id ? 'selected' : ''}>${safe(model.label)}</option>`).join('');
  const stage = match.arena.length ? match.arena : state.choices.map(model => ({ model, path: [] }));
  return title('1v1 arena', 'One puzzle. Two model runtimes. The verifier determines which paths count.',
    state.user ? `<button id="archived-match" class="button">Load recorded match</button>` : badge('Recorded model runs', 'good')) +
    `<div class="stack">
      <section class="card"><div class="card-header"><div><h2>Recorded match library</h2><p>Every recorded problem from either paired benchmark.</p></div>
        <select id="archive-edition" aria-label="Recorded benchmark edition">
          ${state.data.editions.map(entry => `<option value="${entry.id}" ${entry.id === archiveEdition() ? 'selected' : ''}>${safe(entry.title)}</option>`).join('')}
        </select></div>
        <details id="archive-cases"><summary>Browse recorded matches</summary><div id="arena-case-browser"></div></details>
      </section>
      ${state.live && !state.user ? '<button data-join class="button primary">Join local session to run a match</button>' : ''}
      ${state.user && state.rules?.enabled ? `<form id="match-form" class="card arena-controls">
        <label>Left model<select name="left">${options(0)}</select></label>
        <label>Right model<select name="right">${options(1)}</select></label>
        <label>Board profile<select name="profile"><option value="long" ${state.profile === 'long' ? 'selected' : ''}>Long paths</option><option value="short" ${state.profile === 'short' ? 'selected' : ''}>Short paths</option></select></label>
        <label>Maze seed<input name="seed" type="number" required min="0" max="2147483647" value="${safe(state.seed)}"></label>
        <button type="submit" class="primary">${state.running ? 'Running…' : 'Start faceoff →'}</button>
      </form>` : state.user ? '<p class="hint">Flagsmith has disabled the local Arena or its policy could not be read.</p>' : ''}
      <div class="arena-grid">${stage.map((outcome, i) => `<article class="card competitor">
        <header><h3><i class="model-mark ${i ? 'right' : ''}"></i>${name(outcome.model)}</h3>
          ${outcome.reason ? badge(human(outcome.reason), outcome.reason === 'verified' ? 'good' : 'warn') : badge('Awaiting result')}</header>
        <canvas id="board-${i}" width="690" height="690" aria-label="${name(outcome.model)} paths on the same maze"></canvas>
        <div class="scores"><div><label>Model runtime</label><b>${ms(outcome.model_ms)}</b></div>
          <div><label>Verified moves</label><b>${outcome.path.length ? outcome.path.length - 1 : '—'}</b></div>
          <div><label>Model iterations</label><b>${number(outcome.iterations)}</b></div></div>
      </article>`).join('')}</div>
      <section class="card">
        <div class="playbar"><button id="play" aria-label="${state.playing ? 'Pause paths' : 'Play paths'}">${state.playing ? 'Pause' : 'Play paths'}</button>
          <input id="scrubber" type="range" min="0" max="${maxFrame(match)}" value="${state.frame}" aria-label="Path step">
          <span id="step" class="mono">0 / ${maxFrame(match)}</span>
        </div>
        <div class="arena-bottom"><div class="winner">${match.winner ? `Winner · <strong>${name(match.winner)}</strong> <span class="muted">${human(match.winner_reason ?? 'fastest verified')}</span>` :
          match.arena.length ? 'No winner' : 'Inference in progress'}</div>
          <code>Board ${safe(match.puzzle)} · ${match.mode === 'arena' ? 'Flagsmith-managed match' : 'verified archive'}</code></div>
      </section>
      <p class="muted small">Path playback traces the verified output. The winner uses measured model runtime when both models solve. Arena matches are isolated from experiment exposure and serving metrics.</p>
    </div>`;
}

function maxFrame(match) {
  return Math.max(0, ...match.arena.map(outcome => outcome.path.length - 1));
}

function drawArena() {
  const match = state.arena ?? state.data.replay;
  const outcomes = match.arena.length ? match.arena : state.choices.map(model => ({ model, path: [] }));
  for (let i = 0; i < outcomes.length; i++) {
    drawBoard($('#board-' + i), match.grid, outcomes[i].path.slice(0, state.frame + 1), colors[i]);
  }
  $('#scrubber').value = state.frame;
  $('#step').textContent = state.frame + ' / ' + maxFrame(match);
}

function halt() {
  cancelAnimationFrame(animation);
  state.playing = false;
  if ($('#play')) {
    $('#play').textContent = 'Play paths';
    $('#play').setAttribute('aria-label', 'Play paths');
  }
}

function play() {
  const match = state.arena ?? state.data.replay;
  if (state.playing) { halt(); return; }
  const total = maxFrame(match);
  if (!total) return;
  if (state.frame >= total) state.frame = 0;
  const initial = state.frame;
  const start = performance.now();
  state.playing = true;
  $('#play').textContent = 'Pause';
  $('#play').setAttribute('aria-label', 'Pause paths');
  const tick = now => {
    if (state.page !== 'arena' || !state.playing) return;
    state.frame = Math.min(total, initial + Math.floor((now - start) * total / 3800));
    drawArena();
    if (state.frame < total) animation = requestAnimationFrame(tick);
    else halt();
  };
  animation = requestAnimationFrame(tick);
}

async function updateRules() {
  state.rules = await api('/api/arena/rules');
  if (state.rules.enabled) {
    const roster = state.rules.models.map(model => model.id);
    if (!state.choices?.every(model => roster.includes(model))) state.choices = roster.slice(0, 2);
  }
}

async function playMatch(values) {
  if (values.left === values.right) throw new Error('Pick two different models.');
  state.choices = [values.left, values.right];
  state.profile = values.profile;
  state.seed = values.seed;
  await updateRules();
  if (!state.rules.enabled) throw new Error('The Arena has been disabled in Flagsmith.');
  halt();
  const board = await api('/api/arena/board?' + new URLSearchParams({ seed: values.seed, profile: values.profile }));
  state.arena = { ...board, arena: [], mode: 'arena' };
  state.frame = 0;
  if (state.page === 'arena') render();
  const result = await infer({ grid: board.grid, mode: 'arena', arena_models: [values.left, values.right] });
  state.arena = result;
  if (state.page === 'arena') render();
  if (state.page === 'arena' && !matchMedia('(prefers-reduced-motion: reduce)').matches) play();
}

function experiment() {
  const study = state.data.studies.find(record => record.id === state.phase);
  const result = study.result;
  const rca = {
    aa: 'Calibration used the same LoopedWSP runtime in both arms.',
    ab: 'The local rollout sent standard traffic to LoopedWSP. Strict-latency requests continued to use HRM.',
    'iteration-budget': 'The cap evaluated inference compute on the same checkpoint. Short and long generated paths were recorded separately.',
    'paper-traffic': 'A seeded simulated participant arrives once within each real 15-minute window.',
    'wall-shift': 'Each held-out input received eight seeded wall openings before native allocation.'
  };
  const interpretation = {
    aa: 'Calibrated at control',
    ab: 'Released to standard traffic',
    'iteration-budget': 'Kept the original iteration policy',
    'wall-shift': 'Research evidence only',
    'paper-traffic': 'Research evidence only'
  };
  return title('Experiments', 'Study outcomes come from native Flagsmith scorecards and independently reconciled request receipts.', badge('Flagsmith Bayesian engine', 'good')) +
    `<div class="experiment-layout"><div class="study-select" aria-label="Select a study">${state.data.studies.map(record =>
      `<button data-phase="${record.id}" aria-pressed="${record.id === study.id}">${safe(record.title)}<small>${safe(record.flag)}</small><small>${record.count} identities · ${safe(record.id === 'paper-traffic' && state.research?.arrivals?.counts?.queued ? 'Collecting' : record.status)}</small></button>`).join('')}</div>
      <div class="stack"><section class="card study-summary"><h2>${safe(study.title)}</h2>
        <p>${safe(study.hypothesis)}</p><p>${rca[study.id]}</p>
        <div class="study-side">${badge(study.status, result ? 'good' : '')}${badge(study.population)}${badge('seed ' + study.seed)}</div>
      </section>${study.id === 'paper-traffic' ? arrivalsPanel() : ''}${result ? scorecard(study, result, interpretation[study.id]) : '<p class="hint">This study has a registered horizon. The scorecard appears after measurements and Flagsmith counts reconcile.</p>'}</div>
    </div>`;
}

function scorecard(study, result, decision) {
  const strata = Object.keys(result.arms[0].strata ?? {});
  return `<article class="card">
    <div class="card-header"><div><h2>Verified solves within budget</h2><p>${result.identities} simulated identities · experiment #${result.experiment}</p></div>${badge(result.counts_reconciled ? 'Counts reconciled' : 'Counts pending', result.counts_reconciled ? 'good' : 'warn')}</div>
    <div class="verification">${result.arms.map(arm => `<div class="arm">
      <small>${arm.variant === 'control' ? 'Control' : 'Candidate'}</small>
      <h3>${name(arm.adapter ?? (arm.variant === 'control' ? study.control : study.candidate))}</h3>
      <b>${pct(arm.conversions / arm.exposures)}</b>
      <meter class="bar" min="0" max="${arm.exposures}" value="${arm.conversions}" aria-label="Verified solves"></meter>
      <p class="small">${arm.conversions} / ${arm.exposures} · p95 ${ms(arm.p95_ms)}<br>${arm.rescues} fallbacks</p>
    </div>`).join('')}</div>
    <div class="metrics-line"><div><b>${pct(result.native_lift, 2)}</b><span>Native relative lift</span></div>
      <div><b>${pct(result.probability, 2)}</b><span>Chance candidate wins</span></div>
      <div><b>${number(result.absolute_gain_pp, 2)} pp</b><span>Observed change</span></div></div>
    <dl class="rule-list"><div><dt>Native relative-lift credible interval</dt><dd>${result.ci.map(v => pct(v, 2)).join(' to ')}</dd></div>
      <div><dt>Decision</dt><dd>${decision}</dd></div></dl>
    ${strata.length ? `<div class="scroll"><table><thead><tr><th>Input cohort</th>${result.arms.map(arm => `<th>${name(arm.adapter)}</th>`).join('')}</tr></thead><tbody>
      ${strata.map(group => `<tr><td>${human(group)}</td>${result.arms.map(arm => `<td>${arm.strata[group].conversions} / ${arm.strata[group].exposures} verified<small>p95 ${ms(arm.strata[group].p95_ms)}</small></td>`).join('')}</tr>`).join('')}</tbody></table></div>` : ''}
    <details><summary>Evidence and reconciliation</summary><div class="dialog-stack"><p>${safe(result.summary)}</p>
      <p>Schedule: ${result.schedule_reconciled ? 'reconciled' : 'pending'} · excluded identities: ${result.excluded} · split check p = ${number(result.split_check_p, 4)}.</p>
      <div class="actions"><a class="button" href="${repo}${study.id}-native-results.json">Native scorecard ↗</a>
      <a class="button" href="${repo}${study.id}-receipts.csv">Inference receipts ↗</a></div></div></details>
    <details id="study-cases"><summary>Browse recorded serving problems</summary><div id="study-case-browser"></div></details>
  </article>`;
}

function evaluation() {
  const edition = state.data.editions.find(item => item.id === state.edition);
  const models = edition.scores.map(score => score.model);
  return title('Benchmarks', 'Compare models on identical inputs under a sealed evaluation contract. The ranks use verified solves across the full edition.',
    badge('Paired evaluation', 'good')) +
    `<div class="stack"><div class="tabs" aria-label="Select a benchmark edition">${state.data.editions.map(item =>
      `<button class="tab" aria-pressed="${item.id === edition.id}" data-edition="${safe(item.id)}">${safe(item.title)}</button>`).join('')}</div>
    <div class="two-col"><article class="card"><div class="card-header"><div><h2>${safe(edition.title)}</h2>
        <p>${edition.scores[0].total} paired cases · ${ms(edition.budget_ms)} per match</p></div></div>
      <div class="scroll"><table><thead><tr><th>Rank</th><th>Model</th><th>Verified solves</th>${Object.keys(edition.paired).map(key => `<th>${human(key)} p95*</th>`).join('')}</tr></thead>
      <tbody>${edition.scores.map(score => `<tr><td class="rank">${score.rank}</td><td>${name(score.model)}</td>
      <td><strong>${score.verified} / ${score.total}</strong></td>${Object.values(edition.paired).map(group => `<td>${ms(group.verified_latency_p95_ms[score.model])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
      <p class="card-pad small">* Model runtime for paths verified on that family. Failed paths never reduce the measured latency.</p>
    </article><article class="card"><div class="card-header"><h2>Edition contract</h2></div><dl class="rule-list">
      <div><dt>Reproducible seed</dt><dd>${edition.seed}</dd></div><div><dt>Manifest SHA-256</dt><dd class="code-wrap"><code>${safe(edition.seal)}</code></dd></div>
      <div><dt>Release impact</dt><dd>Benchmark runs produce zero experiment exposures.</dd></div></dl>
    </article></div>
    <article class="card"><div class="card-header"><div><h2>Paired breakdown</h2><p>Discordant cases record only one verified model. These small editions are diagnostic.</p></div></div>
      <div class="scroll"><table><thead><tr><th>Workload</th><th>Pairs</th>${models.map(model => `<th>${name(model)}</th>`).join('')}<th>Exact McNemar p</th></tr></thead><tbody>
      ${Object.entries(edition.paired).map(([key, group]) => `<tr><td>${human(key)}</td><td>${group.pairs}</td>
        ${models.map(model => `<td>${group.verified[model]} verified<small>${group.discordant[model]} sole solves</small></td>`).join('')}
        <td>${number(group.exact_mcnemar_p, 4)}</td></tr>`).join('')}</tbody></table></div>
      <details><summary>Runtime safety probes</summary><div class="safeguards">${edition.safeguards.map(item => badge(item.case.replaceAll('_', ' '), item.pass ? 'good' : 'warn')).join('')}</div></details>
    </article><section class="card"><div class="card-header"><div><h2>Problem-by-problem results</h2><p>Open an exact input and inspect both model outputs.</p></div></div>
      <div id="edition-case-browser"></div></section><div>${edition.source ? `<a class="button" href="${repo}${safe(edition.source)}">Download benchmark evidence ↗</a>` : ''}</div></div>`;
}

function activateMonitor() {
  updateMonitor();
  document.querySelectorAll('[data-filter]').forEach(button => button.onclick = () => {
    state.filter = button.dataset.filter;
    document.querySelectorAll('[data-filter]').forEach(target =>
      target.setAttribute('aria-pressed', String(target === button)));
    updateMonitor();
  });
  if ($('#follow')) $('#follow').onclick = async () => {
    state.follow = !state.follow;
    await listen();
    render();
  };
  if (!$('#dispatch')) return;
  $('#dispatch').onsubmit = async event => {
    event.preventDefault();
    const form = event.currentTarget;
    const values = Object.fromEntries(new FormData(form));
    const send = async grid => {
      const button = $('button[type="submit"]', form);
      button.disabled = true;
      message();
      try {
        await dispatch(values, grid);
      } catch (error) {
        message(error.message);
      } finally {
        button.disabled = false;
      }
    };
    if (values.fixture !== 'custom') { await send(); return; }
    pop(`<h2>Custom maze</h2><form id="custom" class="dialog-stack">
      <p>Paste a 3–40 square grid using # walls, blank cells, one start S and one goal G. Digits 1–9 are weighted terrain.</p>
      <textarea name="grid" rows="14" spellcheck="false" maxlength="1800" aria-label="Maze grid" required></textarea>
      <button type="submit" class="primary">Dispatch custom maze</button></form>`);
    $('#custom').onsubmit = async custom => {
      custom.preventDefault();
      const grid = new FormData(custom.currentTarget).get('grid');
      dialog.close();
      await send(grid);
    };
  };
}

function activateArena() {
  const archive = $('#archive-cases');
  function showArchive() {
    if (archive.open) attachArchive($('#arena-case-browser'), 'benchmarks', archiveEdition());
  }
  archive.ontoggle = showArchive;
  $('#archive-edition').onchange = event => {
    state.archiveEdition = event.target.value;
    if (archive.open) showArchive();
    else archive.open = true;
  };
  const match = state.arena ?? state.data.replay;
  drawArena();
  $('#play').disabled = maxFrame(match) === 0;
  $('#play').onclick = play;
  $('#scrubber').oninput = event => {
    halt();
    state.frame = Number(event.target.value);
    drawArena();
  };
  if ($('#archived-match')) $('#archived-match').onclick = () => {
    halt();
    state.arena = null;
    state.frame = 0;
    render();
  };
  if (!$('#match-form')) return;
  const button = $('#match-form button');
  button.disabled = state.running ?? false;
  if ($('#archived-match')) $('#archived-match').disabled = state.running ?? false;
  $('#match-form').onsubmit = async event => {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    const previous = state.arena;
    state.running = true;
    button.disabled = true;
    message();
    try {
      await playMatch(values);
    } catch (error) {
      state.arena = previous;
      if (state.page === 'arena') message(error.message);
    } finally {
      state.running = false;
      if (state.page === 'arena') render();
    }
  };
}

function arrivalsPanel() {
  const traffic = state.research?.arrivals;
  if (!traffic) return '<section class="card card-pad" data-traffic><p>Loading traffic receipt…</p></section>';
  const received = traffic.counts.accepted ?? 0;
  const queued = traffic.counts.queued ?? 0;
  const when = value => value ? safe(new Date(value * 1000).toLocaleString()) : '—';
  return `<section class="card" data-traffic><div class="card-header"><div><h2>Simulated arrivals</h2>
  <p>One benchmark input per real 15-minute window, with a seeded arrival offset.</p></div>${badge(traffic.live ? 'Live relay' : 'Recorded snapshot')}</div>
  <div class="metrics-line"><div><b>${received}</b><span>Scored arrivals</span></div><div><b>${queued}</b><span>Queued windows</span></div>
  <div><b>${(traffic.counts.missed ?? 0) + (traffic.counts.unscored ?? 0) + (traffic.counts.rejected ?? 0)}</b><span>Missed or unscored</span></div></div>
  <dl class="rule-list"><div><dt>Snapshot</dt><dd>${when(traffic.snapshot_at)}</dd></div>${traffic.live ? `<div><dt>Next scheduled arrival</dt><dd>${when(traffic.next_at)}</dd></div>` : ''}</dl>
  ${traffic.recent.length ? `<div class="scroll"><table><thead><tr><th>Window</th><th>Arrival</th><th>Assignment</th><th>Outcome</th></tr></thead><tbody>
    ${traffic.recent.map(row => `<tr><td>${row.position + 1}</td><td>${when(row.arrived_at)}</td><td>${name(row.assigned)}</td><td>${human(row.reason ?? row.state)} · ${ms(row.ms)}</td></tr>`).join('')}
    </tbody></table></div>` : ''}</section>`;
}

function research() {
  if (!state.research) return title('Research', 'Trace the measured evidence back to the paper.') + '<p class="loading">Loading research claims…</p>';
  const observations = entry => entry.observations.length ? `<p>${entry.observations.map(row =>
    row.size ? `<button class="table-button" data-paper-board="${safe(row.puzzle)}">${row.size} × ${row.size} · ${human(row.verdict)}</button>` : row.disks
      ? `${row.disks} disks · ${row.moves} moves · ${row.verified ? 'verified' : 'failed'}`
      : human(row.verdict)).join(' · ')}</p>` : '';
  return title('Research', 'Trace each paper claim to a native rollout, a paired benchmark, an independent sample, or the original source.',
    '<a class="button" href="https://mbzuai-oryx.github.io/LoopedWSP/">Read the paper ↗</a>') +
    `<div class="stack">${arrivalsPanel()}<section class="card"><div class="card-header"><h2>Claim and evidence register</h2></div>
    <div class="claim-register">${state.research.claims.map(entry => `<article>
      <div>${badge(entry.label,entry.evidence.length ? 'good' : '')}</div><h3>${safe(entry.title)}</h3><p>${safe(entry.claim)}</p>
      <p>${safe(entry.scope)}</p>${observations(entry)}<div class="actions">${entry.evidence.map(file =>
        `<a class="button" href="${repo}${safe(file)}">${safe(file.replace('.json',''))} ↗</a>`).join('')}</div></article>`).join('')}
    </div></section></div>`;
}

let researchLoad;
async function refreshResearch() {
  if (!researchLoad) {
    researchLoad = api('/data/research.json').then(report => { state.research = report; return report; });
    researchLoad.then(() => {
      if (state.page === 'research' || state.phase === 'paper-traffic') render();
    }).catch(error => message(error.message));
  }
  if (state.live) {
    try {
      await researchLoad;
      const live = await api('/api/research/arrivals');
      if (Object.keys(live.counts).length && state.research.arrivals?.snapshot_at !== live.snapshot_at) {
        state.research.arrivals = { ...live, live: true };
        const panel = $('[data-traffic]');
        if (panel) panel.outerHTML = arrivalsPanel();
      }
    } catch { /* Keep the archived receipt during a relay outage. */ }
  }
}

async function openPaperBoard(puzzle) {
  try {
    const boards = await api('/data/paper-boards.json');
    const record = boards.find(board => board.puzzle === puzzle);
    if (!record) return;
    pop(`<h2>Recorded paper probe</h2><div class="dialog-stack"><p>${record.size} × ${record.size} · ${human(record.verdict)} · ${ms(record.ms)}</p>
      <canvas id="paper-board" width="700" height="700" aria-label="Maze and recorded verified path"></canvas></div>`);
    drawBoard($('#paper-board'),record.grid,record.path);
  } catch (error) { message(error.message); }
}

function render() {
  if (!state.data) return;
  view.innerHTML = { overview, monitor, arena, experiments: experiment, evaluation, research }[state.page]();
  view.setAttribute('aria-busy', 'false');
  for (const button of view.querySelectorAll('[data-join]')) button.onclick = join;
  for (const button of view.querySelectorAll('[data-phase]')) button.onclick = () => { location.hash = 'experiments/' + button.dataset.phase; };
  for (const button of view.querySelectorAll('[data-edition]')) button.onclick = () => { location.hash = 'evaluation/' + button.dataset.edition; };
  if (state.page === 'overview') {
    const demo = state.data.replay;
    drawBoard($('#hero-maze'), demo.grid, demo.arena[1].path);
  }
  if (state.page === 'arena') activateArena();
  if (state.page === 'monitor') activateMonitor();
  if (state.page === 'research' || (state.page === 'experiments' && state.phase === 'paper-traffic')) void refreshResearch();
  for (const button of view.querySelectorAll('[data-paper-board]')) button.onclick = () => void openPaperBoard(button.dataset.paperBoard);
  if (state.page === 'evaluation') attachArchive($('#edition-case-browser'), 'benchmarks', state.edition);
  if (state.page === 'experiments' && $('#study-cases')) {
    $('#study-cases').ontoggle = () => {
      if ($('#study-cases').open) attachArchive($('#study-case-browser'), 'studies', state.phase);
    };
  }
}

function attachArchive(host, section, edition) {
  void attachCaseBrowser(host, {section, edition, name, safe, onOpen(record, position) {
    if (section === 'benchmarks') {
      state.archiveEdition = edition;
      location.hash = `arena/${edition}/${position}`;
      return;
    }
    pop(`<h2>Recorded serving problem</h2><div class="dialog-stack">
      <p>Dataset row ${record.row} · ${safe(record.puzzle)} · one assigned model per exposure</p>
      <p>${name(record.assigned)} → ${name(record.served)} · ${human(record.reason)} · ${ms(record.ms)}</p>
      <canvas id="archived-serving-maze" width="600" height="600" aria-label="Recorded served path"></canvas></div>`);
    drawServingCase($('#archived-serving-maze'), record);
  }}).catch(error => { if (host?.isConnected) host.textContent = error.message; });
}

async function updateEditions() {
  try {
    const published = new Set(state.data.editions.map(edition => edition.seal));
    const local = await api('/api/benchmarks');
    state.data.editions.push(...local.filter(edition => !published.has(edition.seal)));
  } catch { /* The published benchmark editions remain available. */ }
}

async function sync() {
  let hasSession = false;
  try {
    const config = await api('/runtime.json');
    if (config.execution !== 'relay') return;
    hasSession = config.session_present;
    const health = await api('/api/health');
    if (!health.ready) return;
    state.live = true;
    $('#connection').innerHTML = '<i></i> Local relay';
    if (health.dashboard_url && /^https?:\/\//.test(health.dashboard_url)) $('#dashboard').href = health.dashboard_url;
  } catch { return; }
  try {
    if (hasSession) state.user = await api('/api/session');
    if (state.user) await Promise.all([listen(), updateRules(), updateEditions()]);
  } catch { /* The session join control handles access. */ }
  for (const study of state.data.studies.filter(item => ['iteration-budget', 'wall-shift', 'paper-traffic'].includes(item.id))) {
    try {
      const report = await api('/api/research/' + study.id);
      if (report.counts_reconciled && (!study.result || report.as_of > study.result.as_of)) {
        study.result = report;
        study.status = 'Reported';
      }
    } catch { /* Use the last published evidence. */ }
  }
  openPage();
}

async function boot() {
  try {
    const response = await fetch('/data/lab.json');
    if (!response.ok) throw new Error('The public research catalog did not load. Reload to retry.');
    const data = await response.json();
    if (data.schema !== 1) throw new Error('The research catalog uses an unsupported schema.');
    state.data = data;
    state.seed = 2601130;
    state.profile = 'long';
    openPage();
    await sync();
  } catch (error) {
    view.setAttribute('aria-busy', 'false');
    view.textContent = error.message;
  }
}

window.addEventListener('hashchange', openPage);
setInterval(() => {
  if (state.live && (state.page === 'research' || (state.page === 'experiments' && state.phase === 'paper-traffic'))) void refreshResearch();
}, 10000);
window.addEventListener('pagehide', () => feed?.close());
void boot();
