const $ = id => document.getElementById(id);
const h = (tag, attrs = {}, ...children) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (v === true) e.setAttribute(k, '');
    else if (v !== false && v != null) e.setAttribute(k, v);
  }
  e.append(...children.flat().filter(c => c != null && c !== false));
  return e;
};
const plural = (n, one, many) => `${n.toLocaleString('en-US')} ${n === 1 ? one : many}`;

const store = {
  get: k => { try { return JSON.parse(sessionStorage.getItem(k)); } catch { return null; } },
  set: (k, v) => { try { sessionStorage.setItem(k, JSON.stringify(v)); } catch { /* private mode: nothing is remembered */ } },
};

let samples = [], hasModel = false;
let tab = '', change = null, review = null, hints = null, decisions = {}, result = null, dropped = [];
let turn = 0; // answers that arrive for an earlier choice are thrown away

class Told extends Error { }

async function ask(path, body) {
  let r;
  try {
    // 409: other visitors' runs are in the queue. Wait for a place before saying so.
    for (let i = 0; i < 6 && (!r || r.status === 409); i++) {
      if (r) await new Promise(next => setTimeout(next, 2500));
      r = await fetch(path, body ? { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body), signal: AbortSignal.timeout(120000) } : { signal: AbortSignal.timeout(20000) });
    }
  } catch { throw new Told('The server did not answer. Check your connection and try again.'); }
  let data = null;
  try { data = await r.json(); } catch { /* handled below */ }
  if (!r.ok || !data) throw new Told(data?.error ?? 'The server could not finish this. Try again in a moment.');
  return data;
}

function fail(e, retry) {
  if (!(e instanceof Told)) console.error(e);
  $('error').replaceChildren(h('p', {}, e instanceof Told ? e.message : 'Something went wrong on this page. Reload it.'),
    retry ? h('button', { onclick: retry }, 'Try again') : '');
  $('error').hidden = false;
  $('error').scrollIntoView({ block: 'nearest' });
}

const open = () => [...review.edits.flatMap(e => e.behaviours), ...review.shared];

// ---- choosing what to review ----

function drawTabs() {
  $('tabs').replaceChildren(...samples.map(s => h('button', { 'aria-current': String(tab === s.id), onclick: () => go(s.id) }, s.title)),
    h('button', { 'aria-current': String(tab === 'own'), onclick: () => go('own') }, 'Your own code'));
}

function go(id) { if (location.hash === '#' + id) show(id); else location.hash = id; }

function clear() {
  turn++;
  [change, review, hints, result] = [null, null, null, null];
  [decisions, dropped] = [{}, []];
  $('error').hidden = true;
  for (const id of ['summary', 'review', 'result']) $(id).replaceChildren();
}

function show(id) {
  clear();
  tab = id;
  drawTabs();
  $('own').hidden = id !== 'own';
  if (id !== 'own') return load(samples.find(s => s.id === id).change);
  const own = store.get('own') ?? samples[0].change;
  for (const k of ['ticket', 'before', 'after', 'tests', 'method']) $('own-' + k).value = own[k] ?? '';
}

async function load(next) {
  clear();
  const mine = turn;
  change = next;
  $('summary').replaceChildren(h('div', {}, h('p', { class: 'big' }, 'Running both versions on the same inputs...'), h('p', { class: 'small' }, 'This takes a few seconds the first time.')));
  try {
    const r = await ask('/api/review', next);
    if (mine !== turn) return;
    review = r;
    const saved = store.get('decisions:' + tab);
    if (tab !== 'own' && saved) for (const b of open()) if (b.id in saved) decisions[b.id] = saved[b.id];
    draw();
    if (open().length && !r.stuck) {
      const s = await ask('/api/suggest', next);
      if (mine !== turn) return;
      hints = s;
      draw();
    }
  } catch (e) {
    if (mine !== turn) return;
    if (!review) $('summary').replaceChildren();
    fail(e, () => load(next));
  }
}

$('own').addEventListener('submit', e => {
  e.preventDefault();
  const own = Object.fromEntries(['ticket', 'before', 'after', 'tests', 'method'].map(k => [k, $('own-' + k).value]));
  store.set('own', own);
  load(own).then(() => ($('error').hidden ? $('summary') : $('error')).scrollIntoView({ block: 'start', behavior: 'smooth' }));
});

$('reset').addEventListener('click', () => {
  try { sessionStorage.clear(); } catch { /* nothing was kept */ }
  go(samples[0].id);
});

// ---- the differences ----

function decide(id, asked) {
  decisions[id] = asked;
  store.set('decisions:' + tab, decisions);
  [result, dropped] = [null, []];
  turn++;
  draw();
}

function drawSummary() {
  const list = open(), left = list.filter(b => !(b.id in decisions)).length;
  const tests = review.agentTests, good = tests.filter(t => t.passed).length;
  const unseen = review.edits.filter(e => e.testsThatNotice === 0).flatMap(e => e.behaviours);
  const said = tests.length ? `${good} of ${tests.length} agent tests pass. ` : '';
  const tried = h('p', { class: 'small' }, `${plural(review.cases, 'different input', 'different inputs')} tried, made up from the numbers in the code and its tests.${tab === 'own' ? '' : ' The rules and limits are invented.'}`
    + (review.partial ? ' Time or room ran out, so some differences may be missing.' : ''));
  const box = (good_, big, ...rest) => $('summary').replaceChildren(h('div', { class: good_ ? 'good' : '' }, h('p', { class: 'big' }, big), ...rest));

  if (review.stuck) {
    const s = review.stuck;
    return box(false, `Stopped: ${s.variant} ${s.problem}.`, h('p', {}, 'It happened with ', h('code', {}, s.what), '. Nothing else was compared.' + (s.variant === 'the old code' ? '' : ' Send this input back to the agent first.')));
  }
  const problem = review.testsProblem && h('p', { class: 'fail' }, review.testsProblem);
  if (!list.length) return box(!review.partial, `${said}No difference found between the old code and the agent's code.`, problem, tried,
    h('div', { class: 'row' }, h('button', { class: 'main', id: 'check', onclick: () => check() }, 'Run the tests and write the merge note')));
  const first = unseen[0];
  const notice = first && h('p', {}, `The agent's tests miss at least ${unseen.length === 1 ? 'this one' : `${unseen.length} of them. One`}: `, ...when(first).map((x, i) => i === 0 ? x[0].toLowerCase() + x.slice(1) : x),
    ', the old code gives ', h('span', { class: 'was' }, result_(first.example.before)), " and the agent's code gives ", h('span', { class: 'now' }, result_(first.example.after)), '.');
  box(false, `${said}The agent's code still gives a different result in ${plural(list.length, 'situation', 'situations')}.`,
    notice, h('p', {}, 'Decide for each one: did the ticket ask for it?'), problem, tried,
    h('div', { class: 'row' },
      h('button', { class: left ? 'main' : '', disabled: !hints, onclick: useHints }, hints ? 'Use the suggestions' : 'Reading the ticket...'),
      h('button', { class: left ? '' : 'main', id: 'check', disabled: left > 0, onclick: () => check() }, 'Correct and test'),
      hasModel && h('button', { disabled: left > 0, onclick: () => check({ useModel: true }) }, 'Let a model correct it'),
      left > 0 && h('span', { class: 'small' }, `${left} still open`)),
    h('p', { class: 'small', style: 'margin:10px 0 0' }, hints ? `Suggestions: ${hints.source}` : '',
      hasModel ? '' : ' Corrections are made by a fixed rule: it takes out the edits you turn down.'));
}

function useHints() {
  for (const i of hints.items) decisions[i.id] = i.asked;
  store.set('decisions:' + tab, decisions);
  [result, dropped] = [null, []];
  turn++;
  draw();
}

const diff = hunks => h('div', { class: 'diff code' }, hunks.flatMap((x, i) => [
  i > 0 && h('div', { class: 'small' }, '...'),
  ...x.removed.map(l => h('div', { class: 'out' }, '- ' + l)), ...x.added.map(l => h('div', { class: 'in' }, '+ ' + l))]));

const inputTable = b => h('div', { class: 'scroll' }, h('table', {},
  h('tr', {}, h('th', {}, 'Input'), h('th', {}, 'Tried with'), h('th', {}, 'Same difference with')),
  b.facts.map(f => h('tr', {}, h('td', { class: 'name' }, f.name), h('td', { class: 'name' }, f.value || '""'), h('td', {}, f.when)))));

function when(b) {
  const facts = b.facts.filter(f => f.unusual);
  if (!facts.length) return ['In the ordinary case'];
  return ['When ', ...facts.flatMap((f, i) => [i ? ' and ' : '', h('strong', {}, f.name), ' is ' + f.when])];
}

const result_ = o => o.text === '' ? '""' : o.text;

function difference(b, decidable) {
  const hint = hints?.items.find(i => i.id === b.id);
  const other = result_(b.example.instead) !== result_(b.example.before) && b.lead;
  return h('div', { class: 'change' },
    h('div', {},
      h('div', { class: 'when' }, ...when(b)),
      h('div', { style: 'margin:6px 0' }, 'Old code: ', h('span', { class: 'was' }, result_(b.example.before)), '  Agent: ', h('span', { class: 'now' }, result_(b.example.after))),
      other && h('p', { class: 'small' }, `Without edit ${b.lead} it would be ${result_(b.example.instead)}, because edit ${b.edits.filter(e => e !== b.lead).join(' and ')} acts here too.`),
      decidable && hint && h('p', { class: 'small', style: 'margin:0' }, h('strong', {}, hint.asked ? 'Suggested: asked for. ' : 'Suggested: not asked for. '), hint.why),
      h('details', {}, h('summary', {}, 'Show the input'), inputTable(b))),
    decidable && h('div', { class: 'pick' },
      h('button', { class: 'yes', 'aria-pressed': String(decisions[b.id] === true), onclick: () => decide(b.id, true) }, 'Asked for'),
      h('button', { class: 'no', 'aria-pressed': String(decisions[b.id] === false), onclick: () => decide(b.id, false) }, 'Not asked for')));
}

function editCard(e) {
  const total = review.agentTests.length;
  const flag = e.testsThatNotice == null ? null
    : e.testsThatNotice === 0 ? h('span', { class: 'flag bad' }, `Take this edit out and all ${total} agent tests still pass`)
      : h('span', { class: 'flag', title: e.pinnedBy.join(', ') }, `${e.testsThatNotice} of ${total} agent tests would notice if it were gone`);
  return h('article', { class: 'card' }, h('header', {}, h('h3', {}, `Edit ${e.id}, old line ${e.hunks[0].beforeStart}`), flag), diff(e.hunks), e.behaviours.map(b => difference(b, true)));
}

function draw() {
  drawSummary();
  const active = document.activeElement?.closest?.('.change') && document.activeElement.className;
  const at = active ? [...document.querySelectorAll('.pick button')].indexOf(document.activeElement) : -1;
  if (review.stuck) $('review').replaceChildren();
  else {
    const acting = review.edits.filter(e => e.behaviours.length).sort((a, b) => (a.testsThatNotice ?? 1) - (b.testsThatNotice ?? 1) || a.id - b.id);
    const sharing = new Set(review.shared.flatMap(b => b.edits));
    const calm = review.edits.filter(e => !e.behaviours.length);
    $('review').replaceChildren(h('div', { class: 'layout first' },
      h('aside', { class: 'side' },
        h('div', { class: 'card' }, h('h2', {}, 'Ticket'), h('p', { class: 'ticket', style: 'margin:0' }, change.ticket || 'No ticket text was given.')),
        review.agentTests.length > 0 && h('div', { class: 'card' }, h('h2', {}, "The agent's tests"),
          h('ul', { class: 'list' }, review.agentTests.map(t => h('li', {}, h('span', { class: t.passed ? 'pass' : 'fail' }, t.passed ? 'pass ' : 'fail '), t.test.replaceAll('_', ' ')))))),
      h('div', {},
        acting.map(editCard),
        review.shared.length > 0 && h('article', { class: 'card' }, h('header', {}, h('h3', {}, `Edits ${[...sharing].sort((a, b) => a - b).join(' and ')} together`)),
          h('p', { class: 'small' }, 'These results change only through more than one edit.'), review.shared.map(b => difference(b, true))),
        calm.map(e => h('article', { class: 'card' }, h('header', {}, h('h3', {}, `Edit ${e.id}, old line ${e.hunks[0].beforeStart}`),
          h('span', { class: 'flag' }, sharing.has(e.id) ? 'Changes a result only together with another edit' : `No difference found on ${plural(review.cases, 'input', 'inputs')}`)),
          h('details', {}, h('summary', {}, 'Show the edit'), diff(e.hunks)))),
        review.overlaps.length > 0 && h('details', { class: 'card' }, h('summary', {}, `Where edits listed above meet on one input: ${review.overlaps.length}`),
          h('p', { class: 'small' }, 'Nothing to decide here. The result follows from your decisions above and is checked with them.'), review.overlaps.map(b => difference(b, false))))));
  }
  if (at >= 0) document.querySelectorAll('.pick button')[at]?.focus();
  if (!result) $('result').replaceChildren();
}

// ---- correcting ----

async function check({ code = null, useModel = false } = {}) {
  const mine = ++turn;
  $('error').hidden = true;
  const buttons = [...document.querySelectorAll('#summary button, #result button, .pick button')];
  const were = buttons.map(b => b.disabled);
  buttons.forEach(b => b.disabled = true);
  const note = h('p', { class: 'card', role: 'status' }, useModel ? 'Asking the model, then checking its answer...' : 'Correcting and running the tests...');
  $('result').prepend(note);
  note.scrollIntoView({ block: 'center', behavior: 'smooth' });
  try {
    const r = await ask('/api/check', { change, decisions: Object.entries(decisions).map(([id, asked]) => ({ id, asked })), code, dropped, useModel });
    if (mine !== turn) return;
    // Checking the same code again, after a test was dropped, does not change who wrote it.
    if (result && code === result.code) [r.source, r.fromModel] = [result.source, result.fromModel];
    result = r;
    drawSummary();
    drawResult();
    $('result').scrollIntoView({ block: 'start', behavior: 'smooth' });
  } catch (e) {
    if (mine !== turn) return;
    fail(e);
  } finally {
    note.remove();
    buttons.forEach((b, i) => b.disabled = were[i]);
  }
}

async function copy(button, text, from) {
  const label = button.textContent;
  try { await navigator.clipboard.writeText(text); button.textContent = 'Copied'; }
  catch { getSelection().selectAllChildren(from); button.textContent = 'Selected, press Ctrl+C'; }
  setTimeout(() => button.textContent = label, 2500);
}

function file(title, text, button, why, folded) {
  const pre = h('pre', { class: 'file', tabindex: '0' }, text);
  const take = h('button', { onclick: e => copy(e.currentTarget, text, pre) }, button);
  const row = h('div', { class: 'row' }, take);
  return h('article', { class: 'card' }, h('h2', {}, title), h('p', { class: 'small' }, why),
    folded ? [row, h('details', {}, h('summary', {}, 'Show it'), pre)] : [pre, row]);
}

function drawResult() {
  const r = result, j = r.judgement;
  const mark = v => v == null ? h('span', { class: 'small' }, 'does not compile') : h('span', { class: v ? 'pass' : 'fail' }, v ? 'pass' : 'fail');
  const box = h('textarea', { class: 'code', rows: '22', spellcheck: 'false', 'aria-label': 'Corrected version' });
  box.value = r.code;
  const drop = () => { dropped = [...dropped, ...r.wrongTests]; check({ code: r.code }); };
  const count = (t, text, saw) => h('li', { class: t.count ? 'fail' : '' }, `${plural(t.count, 'input', 'inputs')} ${text}`,
    t.example && h('span', { class: 'small' }, ` For example: ${result_(t.example.before)} before, ${result_(t.example.after)} ${saw}.`));
  $('result').replaceChildren(...[
    h('article', { class: 'card state' + (r.ready ? ' good' : '') },
      h('h2', {}, r.ready ? 'Ready to merge' : 'Not ready yet'),
      r.ready ? h('p', { style: 'margin:0' }, `The corrected code does what you decided on all ${plural(j.cases - j.notJudged, 'input', 'inputs')} ${j.notJudged ? 'it could judge' : 'tried'}${r.tests.length ? `, and all ${r.tests.length} tests pass` : ''}.${j.notJudged ? ` ${plural(j.notJudged, 'input was', 'inputs were')} left out: two edits meet there and your decisions do not say which result is right.` : ''} The merge note is below.`)
        : h('ul', {}, r.blocks.map(b => h('li', {}, b))),
      r.wrongTests.length > 0 && h('button', { class: 'main', onclick: drop }, r.wrongTests.length === 1 ? 'Drop that test' : `Drop those ${r.wrongTests.length} tests`)),
    h('article', { class: 'card' }, h('h2', {}, 'Corrected version'), h('p', {}, r.source),
      r.changed.length > 0 && [h('p', { class: 'small', style: 'margin:0 0 4px' }, "Against the agent's code:"), diff(r.changed)],
      box, h('div', { class: 'row' }, h('button', { onclick: () => check({ code: box.value }) }, 'Check this version'), h('span', { class: 'small' }, 'You can edit the code first.'))),
    h('article', { class: 'card' }, h('h2', {}, 'Does it do what you decided?'),
      h('p', { class: 'small' }, `The old, the agent's and the corrected code ran on ${plural(j.cases, 'input', 'inputs')}.`),
      h('ul', { class: 'list' }, count(j.stillThere, 'still give a result you turned down.', 'now'), count(j.lost, 'lost a result the ticket asks for.', 'now'), count(j.new, 'give a result nobody has looked at.', 'now'))),
    r.tests.length > 0 && h('article', { class: 'card' }, h('h2', {}, 'Tests on three versions'),
      h('p', { class: 'small' }, 'A test written here must fail on one of the first two versions. Otherwise it would prove nothing.'),
      h('div', { class: 'scroll' }, h('table', { class: 'tests' }, h('tr', {}, ['Test', 'Written by', 'Old code', "Agent's code", 'Corrected'].map(t => h('th', {}, t))),
        r.tests.map(t => h('tr', {}, h('td', { class: 'name', title: t.message }, t.name), h('td', {}, t.fromReview ? 'this review' : 'the agent'),
          h('td', {}, mark(t.old)), h('td', {}, mark(t.agent)), h('td', {}, mark(t.corrected))))))),
    r.reviewTests && file('New xUnit tests', r.reviewTests, 'Copy the tests', 'One test for each decision, with the edges of its range. Add this file to your test project.'),
    dropped.length > 0 && file("The agent's tests, without the dropped ones", r.testFile, 'Copy the test file', `Taken out: ${dropped.join(', ')}.`, true),
    file('Merge note', r.note, 'Copy the merge note', 'What each edit changed, what you decided and what was checked. Paste it into the pull request.'),
    !r.ready || r.removedEdits.length || r.mixedEdits.length ? file('Brief for the agent', r.brief, 'Copy the brief', 'To let the agent redo the change instead: what to keep, what to undo, and the tests it must pass.', true) : ''].filter(Boolean));
}

// ---- start ----

async function start() {
  $('error').hidden = true;
  try { ({ samples, model: hasModel } = await ask('/api/samples')); }
  catch (e) { return fail(e, start); }
  const route = () => { const id = location.hash.slice(1); show(id === 'own' || samples.some(s => s.id === id) ? id : samples[0].id); };
  addEventListener('hashchange', route);
  route();
}
start();
