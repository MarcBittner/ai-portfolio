type Hit = { product: string; productVersion: string; component: string; version: string; path: string[] };
type State = {
  stats: { queued: number; processing: number; done: number; dead: number; queueLimit: number; parseP95: number; writeP50: number; writeP95: number };
  load: null | { requested: number; accepted: number; pushedBack: number; running: boolean; seconds: number; sboms: number; components: number };
  products: { name: string; version: string; format: string; components: number; synthetic: boolean; advisories: { id: string; severity: string }[] }[];
  advisories: { _id: string; component: string; fixedIn: string; severity: string; summary: string; affected: number; hits: Hit[] }[];
  models: { product: string; name: string; version: string; supplier: string; license: string; weights: string }[];
  jobs: { id: string; label: string; state: string; attempts: number; history: string[] }[];
};

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
const esc = (v: unknown) => String(v).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const rows = new Map<string, string>();
const paint = (id: string, html: string) => {
  if (rows.get(id) === html) return;
  rows.set(id, html);
  $(id).innerHTML = html;
};

const hitTable = (hits: Hit[]) =>
  `<table><thead><tr><th>Product</th><th>Ships</th><th>How it gets in</th></tr></thead><tbody>${hits
    .map((h) => `<tr><td>${esc(h.product)} ${esc(h.productVersion)}</td><td>${esc(h.component)} ${esc(h.version)}</td><td class="path">${esc(h.path.join(' → '))}</td></tr>`)
    .join('')}</tbody></table>`;

function render(s: State) {
  paint(
    'advisories',
    s.advisories
      .map(
        (a) =>
          `<div class="advisory ${esc(a.severity)}"><b>${esc(a._id)}</b> <span class="pill ${esc(a.severity)}">${esc(a.severity)}</span> ${esc(a.component)} before ${esc(a.fixedIn)}. ${esc(a.summary)}<p><b>${a.affected} affected product${a.affected === 1 ? '' : 's'}</b>${a.affected > a.hits.length ? `, first ${a.hits.length} shown` : ''}</p>${a.hits.length ? hitTable(a.hits) : ''}</div>`,
      )
      .join(''),
  );
  $<HTMLButtonElement>('advisory').disabled = s.advisories.some((a) => a.component === 'parsekit');
  const t = s.stats;
  const tiles: [string, string | number][] = [
    [`queued (limit ${t.queueLimit})`, t.queued],
    ['processing', t.processing],
    ['ingested', t.done],
    ['dead letter', t.dead],
    ['write p50, ms', Math.round(t.writeP50)],
    ['write p95, ms', Math.round(t.writeP95)],
  ];
  paint('tiles', tiles.map(([label, v]) => `<div class="tile"><b>${v}</b><span>${esc(label)}</span></div>`).join(''));
  const l = s.load;
  if (l) {
    $('loadline').textContent = `${l.running ? 'Running' : 'Finished'}: ${l.sboms} of ${l.requested} SBOMs, ${l.components.toLocaleString('en-US')} components in ${l.seconds.toFixed(1)} s = ${Math.round(l.components / l.seconds).toLocaleString('en-US')} components per second.${l.pushedBack ? ` The full queue told the sender to wait ${l.pushedBack} times.` : ''}`;
  } else {
    $('loadline').textContent = 'Press Send 500 SBOMs to measure throughput on this instance.';
  }
  $<HTMLButtonElement>('load').disabled = Boolean(l?.running);
  paint(
    'jobs',
    s.jobs
      .map(
        (j) =>
          `<li><span class="pill ${esc(j.state)}">${j.state === 'dead' ? 'dead letter' : esc(j.state)}</span> ${esc(j.label)}, attempt ${j.attempts}${j.state === 'dead' ? ` <button class="quiet" data-replay="${esc(j.id)}">Replay</button>` : ''}<small>${j.history.slice(1).map(esc).join(' · ')}</small></li>`,
      )
      .join(''),
  );
  const named = s.products.filter((p) => !p.synthetic);
  paint(
    'products',
    named
      .map(
        (p) =>
          `<tr><td>${esc(p.name)}</td><td>${esc(p.version)}</td><td>${esc(p.format)}</td><td>${p.components}</td><td>${p.advisories.map((a) => `<span class="pill ${esc(a.severity)}">${esc(a.id)}</span>`).join('') || '<span class="clean">none</span>'}</td></tr>`,
      )
      .join(''),
  );
  const extra = s.products.length - named.length;
  $('synthetic').textContent = extra ? `Plus ${extra} load test services, left out of this table.` : '';
  paint(
    'models',
    s.models
      .map(
        (m) =>
          `<tr><td>${esc(m.product)}</td><td>${esc(m.name)} ${esc(m.version)}</td><td>${esc(m.supplier)}</td><td class="${m.license === 'not stated' ? 'risky' : ''}">${esc(m.license)}</td><td class="${m.weights === 'pickle' ? 'risky' : 'clean'}">${esc(m.weights)}${m.weights === 'pickle' ? ' (can run code when loaded)' : ''}</td></tr>`,
      )
      .join(''),
  );
}

async function post(url: string): Promise<{ duplicate?: boolean }> {
  const res = await fetch(url, { method: 'POST' });
  const body = await res.json();
  if (!res.ok) $('flash').textContent = body.error;
  return body;
}

async function refresh() {
  const res = await fetch('/api/state');
  if (res.ok) render((await res.json()) as State);
}

async function search() {
  const name = $<HTMLInputElement>('component').value.trim();
  if (!name) return;
  const res = await fetch(`/api/exposure?component=${encodeURIComponent(name)}`);
  const body = (await res.json()) as { affected: number; hits: Hit[] };
  paint('results', `<p><b>${esc(name)}</b> ships in ${body.affected} product${body.affected === 1 ? '' : 's'}.</p>${body.hits.length ? hitTable(body.hits) : ''}`);
}

$('search').addEventListener('submit', (e) => {
  e.preventDefault();
  void search();
});

document.addEventListener('click', async (e) => {
  const button = (e.target as HTMLElement).closest('button');
  if (!button || button.closest('form')) return;
  const { fault, replay } = button.dataset;
  if (button.id === 'reset') {
    rows.delete('results');
    $('results').innerHTML = '';
    $('flash').textContent = '';
    await post('/api/demo/reset');
  } else if (button.id === 'advisory') await post('/api/demo/advisory');
  else if (button.id === 'load') await post('/api/demo/load');
  else if (fault) {
    const res = await post(`/api/demo/fault/${fault}`);
    $('flash').textContent = res.duplicate ? 'Already ingested: same content hash, nothing queued.' : 'Queued.';
  } else if (replay) await post(`/api/jobs/${replay}/replay`);
  await refresh();
});

const tick = async () => {
  await refresh().catch(() => {});
  setTimeout(tick, 700);
};
void tick();
