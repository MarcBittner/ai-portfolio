const $ = (id) => document.getElementById(id);
let data;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function api(path, body) {
  const res = await fetch(path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
  const out = await res.json().catch(() => ({ error: `The server answered ${res.status}. Try again.` }));
  if (!res.ok) throw new Error(out.error);
  return out;
}

const options = () => (data ? { robots: $('robots').value, serverRender: $('ssr').checked } : {});

async function run(body) {
  $('error').textContent = '';
  try {
    data = await api('/api/audit', body);
  } catch (e) {
    $('error').textContent = e.message;
    return;
  }
  $('briefbox').hidden = true;
  $('robots').value = data.robots;
  $('ssr').checked = data.serverRender;
  tiles();
  rows();
  access();
  share();
  pages();
}

function tiles() {
  const s = data.summary;
  $('tiles').replaceChildren(...[
    [`${s.answerable} of ${s.questions}`, 'questions whose answer every answer engine can read'],
    [s.technical, 'lost to a robots.txt rule or JavaScript rendering'],
    [`${s.cited} of ${s.slots}`, 'AI answer citations that are yours'],
  ].map(([n, label]) => {
    const tile = el('div', undefined, 'tile');
    tile.append(el('strong', String(n)), el('span', label));
    return tile;
  }));
}

function rows() {
  const want = $('intent').value;
  const table = $('rows');
  const head = el('tr');
  head.append(...['Question', 'Action', 'Intent', 'Landing page', ...data.engines, ''].map((h) => el('th', h)));
  table.replaceChildren(head);
  for (const r of data.rows.filter((x) => want === 'All' || x.intent === want)) {
    const tr = el('tr');
    const action = el('td');
    const tag = el('span', data.actions[r.action].label, `tag ${r.action}`);
    tag.title = data.actions[r.action].why;
    action.append(tag);
    if (r.blocked.length) action.append(el('small', r.blocked.join(', ')));
    const button = el('button', 'Write brief', 'plain');
    button.type = 'button';
    button.addEventListener('click', () => writeBrief(r.id));
    const last = el('td');
    last.append(button);
    tr.append(el('td', r.q, 'q'), action, el('td', r.intent), el('td', r.path || 'none'),
      ...r.cited.map((c) => el('td', c === 'us' ? 'You' : c, c === 'us' ? 'you' : '')), last);
    table.append(tr);
  }
}

async function writeBrief(id) {
  try {
    $('brief').textContent = (await api('/api/brief', { id, ...options() })).text;
    $('briefbox').hidden = false;
    $('copy').textContent = 'Copy brief';
    $('briefbox').scrollIntoView({ behavior: 'smooth' });
  } catch (e) {
    $('error').textContent = e.message;
  }
}

function access() {
  const head = el('tr');
  head.append(el('th', 'Page'), ...data.bots.map((b) => {
    const th = el('th', b.agent);
    th.title = b.engine;
    return th;
  }), el('th', 'Words without JavaScript'), el('th', 'JSON-LD'));
  $('access').replaceChildren(head, ...data.pages.map((p) => {
    const tr = el('tr');
    tr.append(el('td', p.path), ...data.bots.map((b) => {
      const a = p.access[b.agent];
      const td = el('td', a.allowed ? 'Allowed' : 'Blocked', a.allowed ? 'ok' : 'bad');
      if (a.rule) td.title = a.rule;
      return td;
    }), el('td', `${p.rawWords} of ${p.renderedWords}`, p.rawWords < p.renderedWords ? 'bad' : 'ok'),
    el('td', p.check.ok ? 'Valid' : 'Problem', p.check.ok ? 'ok' : 'bad'));
    return tr;
  }));
}

function share() {
  $('share').replaceChildren(...data.summary.shareOfCitations.map((s) => {
    const li = el('li', undefined, s.you ? 'you' : '');
    const bar = el('i');
    bar.style.width = `${s.pct}%`;
    li.append(el('span', s.name), bar, el('b', `${s.pct}%`));
    return li;
  }));
}

function pages() {
  if (!$('page').options.length) {
    $('page').replaceChildren(...data.pages.map((p) => new Option(p.path, p.path)));
    showPage();
  }
}

function showPage() {
  const p = data.pages.find((x) => x.path === $('page').value);
  $('ld').value = p.jsonld;
  result(p.check);
}

function result(check) {
  const lines = check.ok ? [`Valid ${check.type || 'JSON-LD'}: no problems found.`] : check.problems;
  $('ldresult').replaceChildren(...lines.map((t) => el('li', t, check.ok ? 'ok' : 'bad')));
}

$('run').addEventListener('click', () => run(options()));
$('reset').addEventListener('click', () => run({}));
$('intent').addEventListener('change', rows);
$('page').addEventListener('change', showPage);
$('validate').addEventListener('click', async () => {
  try {
    result(await api('/api/jsonld', { text: $('ld').value }));
  } catch (e) {
    result({ ok: false, problems: [e.message] });
  }
});
$('copy').addEventListener('click', async () => {
  await navigator.clipboard.writeText($('brief').textContent);
  $('copy').textContent = 'Copied';
});

run({});
