import { drawBoard } from './board.js';

const indexURL = '/data/cases/index.json';
let catalog;
const cache = new Map();
const browserRuns = new WeakMap();

async function json(url) {
  if (!cache.has(url)) {
    const load = fetch(url).then(response => {
      if (!response.ok) throw new Error('Recorded cases are temporarily unavailable.');
      return response.json();
    }).catch(error => {
      cache.delete(url);
      throw error;
    });
    cache.set(url, load);
  }
  return cache.get(url);
}

async function index() {
  catalog ??= await json(indexURL);
  return catalog;
}

async function caseSource(section, edition) {
  const archive = (await index())[section]?.[edition];
  if (archive) return {count: archive.count, page: i => json('/data/cases/' + archive.pages[i])};
  if (section !== 'benchmarks' || !/^[0-9a-f]{64}$/.test(edition)) return null;
  const page = i => json(`/api/benchmarks/${edition}/cases?page=${i}`);
  const first = await page(0);
  return {count:first.count, page:async i => (await page(i)).records};
}

export async function loadCase(section, edition, position) {
  const entry = await caseSource(section, edition);
  if (!entry || !Number.isInteger(position) || position < 0 || position >= entry.count) return null;
  const group = await entry.page(Math.floor(position / 32));
  return group[position % 32];
}

export async function attachCaseBrowser(host, { section, edition, name, safe, onOpen, value }) {
  if (!host) return;
  const owner = Symbol(edition);
  browserRuns.set(host, owner);
  host.hidden = false;
  host.textContent = 'Loading recorded problems…';
  const isCurrent = () => host.isConnected && browserRuns.get(host) === owner;
  const entry = await caseSource(section, edition);
  if (!isCurrent()) return;
  if (!entry) {
    host.hidden = true;
    return;
  }
  const pageLimit = Math.ceil(entry.count / 32);
  let page = Math.floor((value ?? 0) / 32);
  let generation = 0;
  async function show() {
    const request = ++generation;
    host.textContent = 'Loading recorded problems…';
    const records = await entry.page(page);
    if (generation !== request || !isCurrent()) return;
    host.innerHTML = `<div class="case-toolbar">
      <p>${entry.count} recorded problems · ${page * 32 + 1}–${page * 32 + records.length}</p>
      <div class="actions"><button data-case-page="prev" ${page ? '' : 'disabled'}>Previous</button>
      <button data-case-page="next" ${page + 1 < pageLimit ? '' : 'disabled'}>Next</button></div>
      </div><div class="scroll"><table><thead><tr><th>Problem</th><th>Workload</th><th>Observed outcome</th></tr></thead>
      <tbody>${records.map((record, offset) => `<tr>
      <td><button class="table-button" data-case="${offset}">Row ${record.row} · ${safe(record.puzzle)}</button></td>
      <td>${safe((record.family || 'dataset').replaceAll('_', ' '))}</td>
      <td>${record.arena
        ? record.arena.map(arm => `${name(arm.model)} · ${safe(arm.reason.replaceAll('_',' '))}`).join('<br>')
        : `${name(record.assigned)} → ${name(record.served)}`}</td></tr>`).join('')}</tbody></table></div>`;
    host.querySelector('[data-case-page="prev"]').onclick = () => { page--; void show(); };
    host.querySelector('[data-case-page="next"]').onclick = () => { page++; void show(); };
    for (const button of host.querySelectorAll('[data-case]')) {
      button.onclick = () => {
        const offset = Number(button.dataset.case);
        onOpen(records[offset], page * 32 + offset);
      };
    }
  }
  await show();
}

export function drawServingCase(canvas, record) {
  drawBoard(canvas, record.grid, record.path, record.assigned === record.served ? '#d5fa6d' : '#ffc787');
}
