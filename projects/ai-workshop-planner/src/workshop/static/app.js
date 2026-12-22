const $ = id => document.getElementById(id);
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
const post = async (url, body) => {
  const r = await fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  if (!r.ok) throw new Error('Request failed: ' + r.status);
  return r.json();
};
const fields = ['id', 'team', 'name', 'need', 'people', 'per_week', 'minutes', 'effort', 'sensitivity', 'output'];
const plain = u => Object.fromEntries(fields.filter(f => u[f] !== undefined).map(f => [f, u[f]]));
const gateWord = {open: 'Ready', care: 'With care', hold: 'Hold for review'};
let cases = [];

function options(select, entries) {
  select.replaceChildren(...entries.map(([v, t]) => { const o = el('option', t); o.value = v; return o; }));
}

function showCases() {
  const chosen = $('case').value;
  $('cases').replaceChildren(...cases.map(u => {
    const tr = el('tr');
    const task = el('td');
    task.append(el('strong', u.name), el('div', u.need, 'muted'));
    const rule = el('td');
    rule.append(el('span', gateWord[u.gate], 'tag ' + u.gate), el('div', u.rule, 'muted'));
    const pick = el('button', 'Plan session');
    pick.onclick = () => { $('case').value = u.id; build(); $('session').scrollIntoView(); };
    const cell = el('td');
    cell.append(pick);
    tr.append(el('td', u.rank), task, el('td', u.team), el('td', u.hours_saved), el('td', u.effort), rule, cell);
    return tr;
  }));
  options($('case'), cases.map(u => [u.id, u.name]));
  if (cases.some(u => u.id === chosen)) $('case').value = chosen;
}

function list(tag, items) {
  const l = el(tag);
  l.append(...items.map(i => el('li', i)));
  return l;
}

async function build() {
  const u = cases.find(c => c.id === $('case').value);
  const k = await post('/api/kit', {use_case: plain(u), audience: $('audience').value, tool: $('tool').value});
  const rule = el('p');
  rule.append(el('span', gateWord[k.gate], 'tag ' + k.gate), ' ' + k.rule);
  const agenda = list('ul', k.agenda.map(s => `${s.start} min, ${s.minutes} min long: ${s.title}`));
  const dl = el('button', 'Download handout');
  dl.onclick = () => {
    const a = el('a');
    a.href = URL.createObjectURL(new Blob([k.handout], {type: 'text/markdown'}));
    a.download = 'handout.md';
    a.click();
  };
  const use = el('button', 'Check this prompt');
  use.onclick = () => { $('prompt').value = k.prompt; check(); $('practice').scrollIntoView(); };
  const row = el('div', undefined, 'row');
  row.append(dl, use);
  $('kit').replaceChildren(el('h3', `${k.title} (${k.tool}, ${k.minutes} minutes)`), rule, el('h3', 'Agenda'), agenda,
    el('h3', 'Practice prompt'), el('pre', k.prompt), el('h3', 'Job aid'), list('ol', k.job_aid), el('h3', 'Responsible use'), list('ul', k.safeguards), row);
}

async function check() {
  const text = $('prompt').value;
  if (!text.trim()) return;
  const r = await post('/api/check-prompt', {text});
  const cls = r.findings.some(f => f.blocking) ? 'hold' : r.findings.length ? 'care' : 'open';
  const head = el('p');
  head.append(el('span', r.verdict, 'tag ' + cls));
  const out = [head];
  if (r.findings.length) out.push(list('ul', r.findings.map(f => `${f.type} (${f.count})`)), el('h3', 'Safer version'), el('pre', r.redacted));
  out.push(el('h3', `Prompt habits: ${r.score} of ${r.parts.length}`), list('ul', r.parts.map(p => p.present ? `${p.name}: yes` : `${p.name}: missing. ${p.tip}`)));
  $('result').replaceChildren(...out);
}

function teamRow(t) {
  const tr = el('tr');
  const input = el('input');
  Object.assign(input, {type: 'number', min: 0, max: t.seats, value: t.week4});
  input.setAttribute('aria-label', 'Active users week 4, ' + t.team);
  input.onchange = async () => {
    const week4 = Math.min(t.seats, Math.max(0, Math.round(Number(input.value) || 0)));
    const {adoption_pct, change, status, action, ...base} = t;
    tr.replaceWith(teamRow(await post('/api/follow-up', {...base, week4})));
  };
  const active = el('td');
  active.append(input, ` of ${t.seats}`);
  const next = el('td');
  next.append(el('strong', t.status), el('div', t.action));
  tr.append(el('td', t.team), active, el('td', t.adoption_pct + '%'), el('td', t.hours_saved), el('td', t.wrong_answers), el('td', t.confidence + ' / 5'), next);
  return tr;
}

$('add').onsubmit = async e => {
  e.preventDefault();
  const f = Object.fromEntries(new FormData(e.target));
  for (const n of ['people', 'per_week', 'minutes']) f[n] = Number(f[n]);
  const added = {...f, id: 'added-' + cases.length, output: 'a short draft'};
  cases = await post('/api/rank', {use_cases: [...cases.map(plain), added]});
  showCases();
  $('case').value = added.id;
  e.target.reset();
};
$('build').onclick = build;
$('check').onclick = check;

(async () => {
  const s = await (await fetch('/api/sample')).json();
  $('client').textContent = s.client + '.';
  cases = s.use_cases;
  options($('audience'), Object.entries(s.audiences));
  options($('tool'), Object.entries(s.tools));
  options($('sens'), Object.entries(s.sensitivity));
  $('sens').value = 'internal';
  $('audience').value = 'team';
  $('prompt').value = s.sample_prompt;
  showCases();
  $('teams').replaceChildren(...s.teams.map(teamRow));
  await build();
})();
