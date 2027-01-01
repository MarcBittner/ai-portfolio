'use strict';

const $ = id => document.getElementById(id);
let state = null;
let tourStep = 0;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function row(cells, head) {
  const tr = el('tr');
  for (const cell of cells) tr.append(el(head ? 'th' : 'td', String(cell)));
  return tr;
}

const plural = (n, word) => n + ' ' + word + (n === 1 ? '' : 's');

async function call(path, form) {
  const options = form === undefined ? {} : { method: 'POST', body: new URLSearchParams(form) };
  const buttons = [...document.querySelectorAll('button:not(:disabled), select')];
  buttons.forEach(b => { b.disabled = true; });
  try {
    const response = await fetch(path, options);
    const body = await response.json();
    if (!response.ok) throw new Error(body.error);
    $('error').hidden = true;
    return body;
  } catch (error) {
    $('error').textContent = error instanceof TypeError ? 'The server did not answer. Try again.' : error.message;
    $('error').hidden = false;
    return null;
  } finally {
    buttons.forEach(b => { b.disabled = false; });
    if (state) $('move').disabled = state.blocked !== '';
  }
}

async function act(name, form = {}) {
  const next = await call('/api/' + name, form);
  if (next) { state = next; render(); }
  return next;
}

function fill(select, options, value) {
  select.replaceChildren(...options.map(o => {
    const option = el('option', o.label || o.title);
    option.value = o.value || o.id;
    return option;
  }));
  select.value = value;
}

function render() {
  fill($('flow'), state.flows, state.flow);
  for (const name of ['protocol', 'answer', 'size']) fill($(name), state.options[name], state.facts[name]);
  $('format').textContent = state.facts.format;
  $('partner').textContent = state.facts.partner;
  $('change').textContent = state.facts.change;

  const verdict = state.verdict;
  $('verdict').textContent = verdict.sentence + '.';
  $('verdict').className = verdict.kind;
  $('rules').replaceChildren(...(verdict.rules.length ? verdict.rules.map(rule => {
    const li = el('li');
    li.append(el('b', 'Rule ' + rule.id + ' (' + rule.vote + '): '), rule.sentence + ' ',
      el('span', 'Read: ' + rule.read + '.'));
    return li;
  }) : [el('li', 'No rule asks for a move.')]));
  $('changed').hidden = !verdict.changed;
  $('changed').textContent = verdict.changed || '';

  renderRun();
  renderMove();
  renderRoadmap();
}

function renderRun() {
  const run = state.run;
  $('result').hidden = !run;
  if (!run) return;
  let text = plural(run.messages, 'message') + ' went through both. ' + run.same + ' came out the same, '
    + run.different.length + ' differently. Only the older platform delivered; the newer one was only compared.';
  if (run.ignored) {
    text += ' Allowed differences (time stamps, each platform\u2019s own serial numbers): ' + run.ignored + '.';
  }
  if (run.acknowledgments) {
    text += ' ' + plural(run.acknowledgments, 'receipt') + ' (X12 997) went back to partners.';
  }
  $('summary').textContent = text;
  $('differences').replaceChildren(...run.different.map(d => {
    const box = el('div', undefined, 'scroll');
    const table = el('table');
    table.append(row(['Field', 'Older', 'Newer', 'May it differ?'], true));
    for (const f of d.fields) {
      table.append(row([f.name, f.older, f.newer,
        f.type === 'NEVER' ? 'Never: quantity, price or ship-to' : 'No, it must match'], false));
    }
    box.append(el('p', 'Order ' + d.number + ' from ' + d.partner + ':'), table);
    return box;
  }));
  $('decision').hidden = !(state.flow === 'orders' && (run.different.length || state.decision));
  const choice = state.decision ? state.decision.choice : '';
  $('keep').className = choice === 'keep' ? 'chosen' : '';
  $('correct').className = choice === 'correct' ? 'chosen' : '';
  $('written').hidden = !choice;
  $('written').textContent = choice ? 'Written down at ' + state.decision.at.slice(11, 19) + ' UTC. '
    + state.decision.text : '';
  $('move').disabled = state.blocked !== '';
  $('blocked').textContent = state.blocked;
}

function renderMove() {
  const move = state.move;
  $('moving').hidden = !move;
  $('sight').hidden = !state.run;
  if (!move) return;
  $('partners').textContent = 'Now: ' + move.partners.map(p => p.name + ' on the ' + p.platform).join('; ') + '.';
  $('counts').textContent = plural(move.sent, 'message') + ' taken in, ' + move.delivered + ' delivered once, '
    + move.doubled + ' doubled, ' + move.missing + ' not yet delivered. Order within each partner: '
    + (move.ordered ? 'kept.' : 'broken.');
  $('held').hidden = !move.held;
  if (move.held) {
    const h = move.held;
    $('held-why').textContent = 'Stopped: ' + h.number + ' from ' + h.partner + '. ' + h.why
      + (h.answer ? ' Receipt sent back (X12 997, refusing the order): ' + h.answer + '.' : '') + ' Who acts now: ' + h.who;
  }
  const orders = state.flow === 'orders';
  const head = ['#', 'Number', 'Partner', 'Platform', 'State'];
  if (orders) head.push('Quantity');
  $('messages').replaceChildren(row(head, true), ...move.rows.map(m => {
    const cells = [m.n, m.number, m.partner, m.platform, m.note ? m.status + ': ' + m.note : m.status];
    if (orders) cells.push(m.quantity || '');
    const tr = row(cells, false);
    if (m.status !== 'delivered') tr.className = m.status === 'stopped' ? 'stopped' : 'waiting';
    return tr;
  }));
  $('log').replaceChildren(...move.log.map(line => el('li', line)));
  $('back').hidden = !move.repaired || move.back;
}

function renderRoadmap() {
  $('roadmap').replaceChildren(...state.roadmap.flatMap(group => {
    const list = el('ul');
    list.append(...group.flows.map(f => el('li', f)));
    return [el('b', group.group), list];
  }));
  $('all-rules').replaceChildren(...state.allRules.map(r => el('li', r.id + ' (' + r.vote + '): ' + r.sentence)));
}

async function find(query) {
  $('query').value = query;
  if (!query.trim()) {
    $('now').textContent = 'Type a number, for example one from the table above.';
    $('steps').replaceChildren();
    return;
  }
  const found = await call('/api/trace?q=' + encodeURIComponent(query.trim()));
  if (!found) return;
  if (!found.found) {
    $('now').textContent = 'Nothing carries that number in your last run.';
    $('steps').replaceChildren();
    return;
  }
  $('now').textContent = 'Where it is now: ' + found.now + '. Who has to act: ' + found.who + '.';
  $('steps').replaceChildren(row(['Time (UTC)', 'Platform', 'Step', 'Message-ID (sender\u2019s serial number)'], true),
    ...found.steps.map(s => row([s.at, s.platform, s.what, s.id], false)));
}

const TOUR = [
  ['1 of 4: set \u201cAnswer due\u201d to \u201cby the next day\u201d. The answer moves and names the rule. Then set it back to \u201cwithin minutes\u201d.', 'answer'],
  ['2 of 4: press \u201cRun it on both\u201d. One order differs: press \u201cCorrect it\u201d.', 'run'],
  ['3 of 4: press \u201cMove it over\u201d. One faulty order is stopped on the way.', 'move'],
  ['4 of 4: press \u201cRepair and send again\u201d, then read that order\u2019s trail below.', 'repair'],
];

function showTour(step) {
  document.querySelectorAll('.target').forEach(n => n.classList.remove('target'));
  tourStep = step;
  $('tour').hidden = step >= TOUR.length;
  if ($('tour').hidden) return;
  const [text, target] = TOUR[step];
  $('tour-text').textContent = text;
  $('tour-next').textContent = step === TOUR.length - 1 ? 'Close' : 'Next';
  $(target).classList.add('target');
}

const show = id => $(id).scrollIntoView({ behavior: 'smooth', block: 'start' });

$('flow').addEventListener('change', () => { act('flow', { flow: $('flow').value }); });
for (const name of ['protocol', 'answer', 'size']) {
  $(name).addEventListener('change', () => { act('fact', { name, value: $(name).value }); });
}
async function slow(button, name) {
  const label = $(button).textContent;
  $(button).textContent = 'Running\u2026';
  const done = await act(name);
  $(button).textContent = label;
  return done;
}
$('run').addEventListener('click', async () => { if (await slow('run', 'run')) { find(''); show('result'); } });
$('keep').addEventListener('click', () => { act('decide', { choice: 'keep' }); });
$('correct').addEventListener('click', () => { act('decide', { choice: 'correct' }); });
$('move').addEventListener('click', async () => {
  if (await slow('move', 'move')) {
    await find(state.move.held ? state.move.held.number : '');
    show('moving');
  }
});
$('repair').addEventListener('click', async () => {
  const number = state.move.held.number;
  if (await act('repair')) { await find(number); show('sight'); }
});
$('back').addEventListener('click', () => { act('back'); });
$('search').addEventListener('submit', event => { event.preventDefault(); find($('query').value); });
$('reset').addEventListener('click', async () => { showTour(TOUR.length); await act('reset'); window.scrollTo(0, 0); });
$('tour-start').addEventListener('click', async () => { if (await act('reset')) showTour(0); });
$('tour-next').addEventListener('click', () => { showTour(tourStep + 1); });

call('/api/state').then(first => { if (first) { state = first; render(); } });
