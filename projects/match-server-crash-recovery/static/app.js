'use strict';
const $ = (id) => document.getElementById(id);
let state = null;
let pressing = false;
let note = '';
let tourAt = -1;

const tourSteps = [
  ['kill', 'Press “Kill this server”. The timeline below shows how the match comes back.'],
  ['interval', 'Choose “30 s”, wait ten seconds, then kill again. More play is lost, and fewer writes are paid.'],
  ['freeze', 'Press “Freeze this server instead”. The server is only paused, then wakes and tries to save.'],
  ['refused', 'Read the two numbers. The old save is refused, so only one server ever owns your match.'],
];

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

function rows(body, list, cells, cls) {
  const heads = [...body.closest('table').querySelectorAll('th')].map((th) => th.textContent);
  body.replaceChildren(...list.map((item) => {
    const tr = el('tr', undefined, cls ? cls(item) : '');
    tr.append(...cells(item).map((c, i) => {
      const td = el('td', String(c));
      td.dataset.label = heads[i];
      return td;
    }));
    return tr;
  }));
}

const money = (d) => '$' + d.toLocaleString('en-US', { minimumFractionDigits: d % 1 ? 2 : 0, maximumFractionDigits: 2 });
const serverClass = { 'runs your match': 'host', killed: 'dead', 'given up': 'given', paused: 'paused' };

function statusLine(s) {
  if (s.phase === 'starting') return 'Starting your match…';
  if (s.phase === 'recovering') return 'The server went silent. Waiting for the match to come back…';
  if (s.phase === 'waking') return 'Players are back. In a moment the paused server wakes up…';
  if (s.blocked) return 'The buttons wait: ' + s.blocked + '.';
  return `${s.owner} runs your match, ${Math.floor(s.matchSeconds)} s played, saved every ${s.interval} s.`;
}

function render() {
  const s = state;
  if (!s) return;
  const over = s.phase === 'over' || s.phase === 'full';
  const ready = !over && !s.blocked && !pressing;
  $('kill').hidden = $('freeze').hidden = over;
  $('restart').hidden = !over;
  $('kill').disabled = $('freeze').disabled = !ready;
  $('interval').disabled = !ready;
  if (over) {
    $('status').textContent = s.phase === 'full' ? s.message : 'This match has ended. A match stops after three minutes, or when no page is watching it.';
    $('servers').replaceChildren();
    return;
  }
  $('status').textContent = note || statusLine(s);
  $('servers').replaceChildren(...s.servers.map((x) => {
    const li = el('li', undefined, serverClass[x.state] || '');
    li.append(el('b', x.name), el('span', x.state));
    return li;
  }));
  if (!pressing) {
    document.querySelector(`input[name=every][value="${s.interval}"]`).checked = true;
  }

  $('match').hidden = $('costSection').hidden = false;
  $('matchLine').textContent = `${s.matchSeconds.toFixed(0)} s played. ${s.owner} owns the match under number ${s.number}. ` +
    `Saves written so far: ${s.writes}, of which refused: ${s.refused}.`;
  rows($('players'), s.players, (p) => [p.name, p.section, p.ammo, p.items]);
  rows($('costs'), s.costs, (c) => [c.seconds + ' s', c.writes.toLocaleString('en-US'), money(c.dollarsPerMillion), c.seconds + ' s of play'],
    (c) => (c.current ? 'current' : ''));
  $('runsBox').hidden = s.runs.length === 0;
  rows($('runs'), s.runs, (r) => [r.how, r.seconds + ' s', r.lostSeconds.toFixed(1) + ' s', r.writes.toLocaleString('en-US'), money(r.dollarsPerMillion)]);

  const inc = s.incident;
  $('result').hidden = !inc;
  if (!inc) return;
  $('headline').textContent = inc.headline;
  $('bound').textContent = inc.bound;
  $('refused').hidden = !inc.refused;
  if (inc.refused) {
    $('sent').textContent = inc.refused.sent;
    $('current').textContent = inc.refused.current;
    $('old').textContent = inc.refused.old;
    $('live').textContent = inc.refused.live;
  }
  $('timeline').replaceChildren(...inc.timeline.map((t) => {
    const li = el('li', undefined, t.bad ? 'bad' : '');
    li.append(el('time', t.t.toFixed(2) + ' s'), el('span', t.text));
    return li;
  }));
  $('lossBox').hidden = inc.players.length === 0;
  rows($('losses'), inc.players, (p) => [p.name, p.before, p.after, p.lost]);
}

async function call(path, body) {
  const res = await fetch(path, { method: body === undefined ? 'GET' : 'POST', body: body || undefined });
  return { ok: res.ok, status: res.status, data: await res.json() };
}

async function start() {
  note = '';
  const { ok, data } = await call('/api/start', '');
  state = ok ? data : { phase: 'full', message: data.message };
  render();
}

async function act(path, body) {
  if (pressing) return;
  pressing = true;
  note = '';
  render();
  try {
    const { ok, data } = await call(path, body);
    if (ok) state = data;
    else note = data.message;
  } catch {
    note = 'The page could not reach the app. Try again.';
  }
  pressing = false;
  render();
  if (note) setTimeout(() => { note = ''; render(); }, 4000);
}

async function poll() {
  if (state && state.phase !== 'over' && state.phase !== 'full' && !pressing) {
    try {
      const { data } = await call('/api/state');
      if (!pressing) state = data;
      render();
    } catch {
      $('status').textContent = 'The page could not reach the app. Trying again…';
    }
  }
  setTimeout(poll, state && state.phase === 'playing' ? 700 : 250);
}

function point() {
  document.querySelectorAll('.pointed').forEach((e) => e.classList.remove('pointed'));
  $('tour').hidden = tourAt < 0;
  if (tourAt < 0) return;
  const [target, text] = tourSteps[tourAt];
  $('tourText').textContent = `Step ${tourAt + 1} of ${tourSteps.length}. ${text}`;
  $('tourNext').textContent = tourAt === tourSteps.length - 1 ? 'Close tour' : 'Next';
  $(target).classList.add('pointed');
}

$('tourStart').onclick = () => { tourAt = 0; point(); };
$('tourNext').onclick = () => { tourAt = tourAt === tourSteps.length - 1 ? -1 : tourAt + 1; point(); };
$('kill').onclick = () => act('/api/kill', '');
$('freeze').onclick = () => act('/api/freeze', '');
$('restart').onclick = () => start();
$('reset').onclick = async () => {
  tourAt = -1;
  point();
  pressing = true;
  await call('/api/reset', '').catch(() => {});
  state = null;
  $('result').hidden = $('match').hidden = $('costSection').hidden = true;
  $('status').textContent = 'Starting your match…';
  await start();
  pressing = false;
  render();
};
document.querySelectorAll('input[name=every]').forEach((input) => {
  input.onchange = () => act('/api/interval', JSON.stringify({ seconds: Number(input.value) }));
});

start().then(poll);
