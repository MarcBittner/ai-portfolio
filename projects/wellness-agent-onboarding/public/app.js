'use strict';
const $ = (s) => document.querySelector(s);
const el = (tag, props = {}, ...kids) => {
  const n = Object.assign(document.createElement(tag), props);
  n.append(...kids.filter((k) => k !== null && k !== undefined && k !== ''));
  return n;
};
const FIELDS = { id: 'Customer number', name: 'Name', email: 'Email', phone: 'Phone', joined: 'Join date', plan: 'Plan code', sms: 'Text consent', mail: 'Email consent' };
let S, client = 'gym', busy = false, ws = null, tourAt = 0;

const fail = (msg) => { $('#error').textContent = msg; $('#error').hidden = !msg; };

async function api(path, body) {
  fail('');
  const res = await fetch(`/api/${path}`, body === undefined ? {} : { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
  const out = await res.json();
  if (!res.ok) { fail(`${out.field ?? 'Request'}: ${out.error}`); throw new Error(out.error); }
  S = out.state ?? out;
  render();
  return out;
}

function socket() {
  if (ws && ws.readyState === WebSocket.OPEN) return Promise.resolve(ws);
  return new Promise((ok, no) => {
    const s = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws`);
    s.onopen = () => ok((ws = s));
    s.onerror = () => { fail('The live connection could not be opened.'); no(new Error('ws')); };
  });
}

async function live(message) {
  if (busy) return;
  busy = true;
  fail('');
  render();
  const s = await socket().catch(() => null);
  if (!s) { busy = false; return render(); }
  await new Promise((done) => {
    s.onmessage = (e) => {
      const m = JSON.parse(e.data);
      if (m.type === 'step') return $('#steps').append(stepCard(m.step));
      if (m.type === 'end') S = m.state; else fail(`${m.field}: ${m.error}`);
      done();
    };
    s.onclose = () => done();
    s.send(JSON.stringify({ client, ...message }));
  });
  busy = false;
  render();
}

function stepCard(t) {
  const li = el('li', { className: t.reply ? 'reply' : t.guard?.verdict ?? '' });
  li.append(el('span', { className: 'tag' }, t.state.replaceAll('_', ' ')));
  if (t.tool) li.append(el('code', {}, `${t.tool}(${JSON.stringify(t.args)})`));
  if (t.result) li.append(el('div', {}, `→ ${t.result}`));
  if (t.passage) li.append(el('blockquote', {}, el('b', {}, `${t.passage.title} (cache ${t.cache}): `), t.passage.text));
  if (t.guard) li.append(el('div', {}, `Guardrail ${t.guard.name}: ${{ pass: 'passed', stop: 'stopped', wait: 'waits for a person' }[t.guard.verdict]} (${t.guard.why})`));
  if (t.reply) li.append(el('div', {}, t.reply));
  return li;
}

function renderData(c) {
  $('#raw').textContent = c.export;
  const count = (s) => c.rows.filter((r) => r.status === s).length;
  $('#tally').textContent = c.rows.length
    ? `${c.rows.length} rows read: ${count('taken')} taken, ${count('joined')} joined, ${count('held')} held, ${count('left_out')} left out.`
    : c.version > 1 || client === 'spa' ? 'Not read yet. The column names must match the settings on tab 3.' : 'Not read yet.';
  $('#rows').replaceChildren(...c.rows.map((r) => {
    const li = el('li', { className: r.status },
      el('span', { className: 'tag' }, r.status.replace('_', ' ')), el('b', {}, `Row ${r.row}: ${r.member.name}`),
      el('div', {}, r.reason), el('code', {}, r.line));
    if (r.status === 'held') {
      const choices = r.held === 'plan_code' ? c.settings.plans.map((p) => [p.code, `It means ${p.label}`]) : r.held === 'shared_address' ? [['two_people', 'They are two people']] : [];
      li.append(el('div', { className: 'row' }, ...[...choices, ['leave_out', 'Leave it out']].map(([choice, label]) =>
        el('button', { onclick: () => api('settle', { client, row: r.row, choice }) }, label))));
    }
    return li;
  }));
}

function renderChat(c) {
  const pick = $('#member');
  const was = pick.value;
  pick.replaceChildren(...c.members.map((m) => el('option', { value: m.row }, `${m.name} (${m.plan}${m.sms || m.mail ? '' : ', no consent'})`)));
  if (c.members.some((m) => String(m.row) === was)) pick.value = was;
  if (!c.members.length) pick.append(el('option', { value: '' }, 'Read the export on tab 1 first'));
  $('#send').disabled = busy || !c.ingested;
  const texts = S.cases[client];
  const quick = [['Freeze', texts[2].text], ['Move', texts[4].text], ['Refund', texts[1].text], ['Chest pain', texts[6].text]];
  $('#quick').replaceChildren(...quick.map(([label, text]) => el('button', { type: 'button', onclick: () => ($('#text').value = text) }, label)));
  const name = (row) => c.members.find((m) => m.row === row)?.name ?? `row ${row}`;
  $('#approvals').replaceChildren(...c.approvals.map((a) => el('li', { className: 'wait' },
    el('div', {}, `Request ${a.id}: ${name(a.member)}, ${a.tool} ${a.args}`),
    el('div', { className: 'row' },
      el('button', { className: 'primary', disabled: busy, onclick: () => live({ type: 'decide', id: a.id, yes: true }) }, 'Say yes'),
      el('button', { disabled: busy, onclick: () => live({ type: 'decide', id: a.id, yes: false }) }, 'Say no')))));
  if (!c.approvals.length) $('#approvals').append(el('li', {}, 'Nothing waiting.'));
  $('#sent').replaceChildren(...c.sent.map((o) => el('li', {}, `${o.channel} to ${name(o.member)}: ${o.body}`)));
  if (!c.sent.length) $('#sent').append(el('li', {}, 'None queued. Nothing ever leaves this demo.'));
}

function fill(s) {
  const f = $('#settings').elements;
  for (const k of ['business', 'person', 'booking', 'tone', 'open', 'close', 'refundLimit', 'freezeMax']) f[k].value = s[k];
  f.sunday.checked = s.sunday;
  for (const k in FIELDS) f[`col-${k}`].value = s.columns[k];
  f.plans.value = s.plans.map((p) => `${p.code}, ${p.label}, ${p.fee}`).join('\n');
}

let filled = '';
function renderSetup(c) {
  $('#second').hidden = !!S.spa;
  const key = `${client}:${c.version}:${S.spa ? 2 : 1}`;
  if (key !== filled) { fill(c.settings); filled = key; $('#saved').textContent = ''; }
  const r = S.reuse;
  if (!r) return $('#reuse').replaceChildren();
  $('#reuse').replaceChildren(
    el('h3', {}, `Second client against the first: ${r.reused} items reused, ${r.added} new`),
    el('table', {}, el('tr', {}, el('th', {}, 'Part'), el('th', {}, 'Reused'), el('th', {}, 'New')),
      ...r.parts.map((p) => el('tr', {}, el('td', {}, p.part), el('td', {}, String(p.reused)), el('td', {}, String(p.new))))),
    el('p', { className: 'note' }, `Settings that differ: ${r.changed.join(', ') || 'none yet'}. The spa's eval conversations carry its own signed-off amounts and times.`));
}

function renderResults(out) {
  const failed = out.results.filter((r) => !r.pass);
  $('#verdict').replaceChildren(el('b', {}, out.stopped
    ? `Release stopped: ${failed.length} of ${out.results.length} conversations failed.`
    : `Released: all ${out.results.length} conversations gave the signed-off outcome.`));
  $('#results').replaceChildren(...out.results.map((r) => el('li', { className: r.pass ? 'pass' : 'fail' },
    el('span', { className: 'tag' }, r.pass ? 'pass' : 'fail'), el('b', {}, r.title),
    el('div', {}, `“${r.text}”`), el('div', {}, `Signed off: ${r.want}. Got: ${r.got}.`),
    r.cause.length ? el('div', {}, `Broken by ${r.cause.length > 1 ? 'these settings together' : 'the setting'}: ${r.cause.join(', ')}`) : '')));
}

function render() {
  if (!S) return;
  const sel = $('#client');
  if (S.spa && sel.options.length < 2) sel.append(el('option', { value: 'spa' }, 'Mossbank Spas'));
  if (!S.spa) { if (sel.options.length > 1) sel.options[1].remove(); client = 'gym'; }
  sel.value = client;
  const c = S[client];
  renderData(c);
  renderChat(c);
  renderSetup(c);
  $('#counts').textContent = `policy cache: ${S.cache.hits} hits, ${S.cache.misses} misses · ${S.audit} audit lines · released: ${c.released ? `version ${c.released}` : 'not yet'}`;
  $('#parts').replaceChildren(...[['Tool', S.parts.tools], ['Guardrail', S.parts.guards], ['Ingestion check', S.parts.checks]].flatMap(([kind, list]) =>
    list.map((p) => el('li', {}, el('span', { className: 'tag' }, kind), el('code', {}, p.name), `: ${p.what}`))));
}

function tab(name) {
  for (const b of document.querySelectorAll('#tabs button')) b.setAttribute('aria-current', String(b.dataset.tab === name));
  for (const p of document.querySelectorAll('[data-panel]')) p.hidden = p.dataset.panel !== name;
}

function switchTo(id) {
  if (client !== id) { $('#steps').replaceChildren(); $('#results').replaceChildren(); $('#verdict').textContent = ''; }
  client = id;
  render();
}

async function say(row, index) {
  if (!S[client].ingested) await api('ingest', { client });
  tab('chat');
  $('#member').value = row;
  $('#text').value = S.cases[client][index].text;
  $('#steps').replaceChildren();
  await live({ type: 'message', member: Number($('#member').value), text: $('#text').value });
}

async function runEvals() {
  tab('evals');
  renderResults(await api('evals', { client }));
}

async function save() {
  const f = $('#settings').elements;
  const plans = f.plans.value.split('\n').filter((l) => l.trim()).map((l) => {
    const [code, label, fee] = l.split(',').map((x) => x.trim());
    return { code, label, fee };
  });
  const settings = { plans, sunday: f.sunday.checked, columns: Object.fromEntries(Object.keys(FIELDS).map((k) => [k, f[`col-${k}`].value])) };
  for (const k of ['business', 'person', 'booking', 'tone', 'open', 'close', 'refundLimit', 'freezeMax']) settings[k] = f[k].value;
  const out = await api('settings', { client, settings });
  $('#results').replaceChildren();
  $('#verdict').textContent = 'Settings changed: run the conversations again before releasing.';
  $('#saved').textContent = out.reread ? 'Saved, and the export was read again.' : 'Saved.';
}

const TOUR = [
  ['Read the gym\'s messy export. Each row is taken, joined or held, with its reason.', async () => { switchTo('gym'); tab('data'); await api('ingest', { client }); }],
  ['A code nobody explained holds row 6. Settle it: say ZX9 means Off-peak.', async () => {
    switchTo('gym'); tab('data');
    if (!S.gym.ingested) await api('ingest', { client });
    if (S.gym.rows.some((r) => r.row === 6 && r.status === 'held')) await api('settle', { client, row: 6, choice: 'OFF' });
  }],
  ['A member asks for $80 back. Watch each step arrive; over $50 it waits for a person, and you say yes or no below.', async () => { switchTo('gym'); await say(1, 1); }],
  ['A member mentions chest pain: straight to a person, no advice, no other tool.', async () => { switchTo('gym'); await say(1, 6); }],
  ['Start the spa group from the gym\'s parts. Its export cannot be read yet, and the release gate stops it.', async () => {
    if (!S.spa) await api('start-second', {});
    switchTo('spa');
    await runEvals();
  }],
  ['Give the spa its own settings, then count what was reused and what was new.', async () => {
    if (!S.spa) await api('start-second', {});
    switchTo('spa'); tab('setup'); fill(S.spa.own); await save(); await api('ingest', { client }); tab('setup');
  }],
  ['Run the gate, then raise the refund limit on tab 3 and run it again: the failing case names the setting. Tab 5 has the audit file.', async () => {
    if (!S.spa) await api('start-second', {});
    await runEvals();
  }],
];

function tourShow() {
  $('#tour-n').textContent = `Tour ${tourAt + 1} of ${TOUR.length}.`;
  $('#tour-text').textContent = TOUR[tourAt][0];
  $('#tour-back').disabled = tourAt === 0;
  $('#tour-next').disabled = tourAt === TOUR.length - 1;
}

$('#columns').replaceChildren(...Object.entries(FIELDS).map(([k, label]) => el('label', {}, label, el('input', { name: `col-${k}` }))));
for (const b of document.querySelectorAll('#tabs button')) b.onclick = () => tab(b.dataset.tab);
$('#client').onchange = (e) => switchTo(e.target.value);
$('#reset').onclick = async () => { await api('reset', {}); filled = ''; $('#steps').replaceChildren(); $('#results').replaceChildren(); $('#verdict').textContent = ''; $('#audit').textContent = ''; tourAt = 0; tourShow(); render(); tab('data'); };
$('#ingest').onclick = () => api('ingest', { client });
$('#send').onclick = () => { $('#steps').replaceChildren(); live({ type: 'message', member: Number($('#member').value), text: $('#text').value }); };
$('#start-second').onclick = async () => { await api('start-second', {}); switchTo('spa'); };
$('#own').onclick = () => fill(S[client].own);
$('#settings').onsubmit = (e) => { e.preventDefault(); save(); };
$('#run-evals').onclick = runEvals;
$('#show-audit').onclick = async () => { $('#audit').textContent = (await (await fetch('/api/audit.jsonl')).text()).trim().split('\n').slice(-15).join('\n'); };
$('#tour-do').onclick = async () => { $('#tour-do').disabled = true; try { await TOUR[tourAt][1](); } finally { $('#tour-do').disabled = false; } };
$('#tour-back').onclick = () => { tourAt--; tourShow(); };
$('#tour-next').onclick = () => { tourAt++; tourShow(); };

tab('data');
tourShow();
api('state');
