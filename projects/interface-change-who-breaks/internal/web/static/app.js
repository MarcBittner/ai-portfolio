'use strict';
const $ = (id) => document.getElementById(id);
const words = { safe: 'safe', stops: 'stops', wrong: 'reads wrong' };
const teams = ['Billing', 'Reports', 'Support', 'Orders'];
let changes = [];
let tried = null;

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

function picked() {
  const box = document.querySelector('input[name=change]:checked');
  return changes.find((c) => c.id === box.value);
}

function idle() {
  const grid = el('div', 'teams');
  for (const name of teams) {
    const card = el('div', 'card');
    card.append(el('h3', '', name), el('div', 'built', 'Not tried yet'));
    grid.append(card);
  }
  $('result').replaceChildren(el('h2', '', 'Four teams call this service'), grid);
}

function diffView(lines) {
  if (!lines.length) return el('p', 'built', 'The file does not change in this step; the teams ship new programs.');
  const pre = el('pre');
  for (const line of lines) {
    const cls = { '+': 'add', '-': 'del', '@': 'at' }[line.op];
    pre.append(el('span', cls, (line.op === '@' ? '  ' : line.op + ' ') + line.text));
  }
  return pre;
}

function card(team) {
  const node = el('div', 'card ' + team.verdict);
  const top = el('div', 'top');
  top.append(el('h3', '', team.name), el('span', 'chip ' + team.verdict, words[team.verdict]));
  const dl = el('dl');
  dl.append(el('dt', '', 'Reads now'), el('dd', '', team.now), el('dt', '', 'After'), el('dd', '', team.after));
  node.append(top, el('div', 'built', team.built), dl);
  if (team.saw) node.append(el('div', 'saw', team.saw));
  return node;
}

function ruleView(rules) {
  const box = el('div', 'box');
  box.append(el('h3', '', 'Rule check: buf breaking'), el('div', 'built', 'It compares the old and new file; no program is called.'));
  for (const rule of rules) {
    const n = rule.findings.length;
    if (!n) {
      box.append(el('div', '', rule.label + ': passes'));
      continue;
    }
    const details = el('details');
    details.append(el('summary', '', rule.label + ': flags ' + n + (n === 1 ? ' line' : ' lines')));
    const list = el('ul');
    for (const f of rule.findings) list.append(el('li', '', f.type + ': ' + f.message));
    details.append(list);
    box.append(details);
  }
  return box;
}

function trialView(result) {
  const parts = [diffView(result.diff)];
  const grid = el('div', 'teams');
  grid.append(...result.teams.map(card));
  parts.push(grid);
  if (result.rules.length) parts.push(ruleView(result.rules));
  for (const note of result.notes) parts.push(el('div', 'box note', note));
  return parts;
}

async function ask(url, button, out) {
  const label = button.textContent;
  button.disabled = true;
  button.textContent = 'Running…';
  try {
    const res = await fetch(url, { method: 'POST' });
    const body = await res.json();
    if (!res.ok) throw new Error(body.error);
    return body;
  } catch (err) {
    const message = err instanceof TypeError || err instanceof SyntaxError ? 'The server did not answer. Please press again.' : err.message;
    out.replaceChildren(el('p', 'error', message));
    return null;
  } finally {
    button.disabled = false;
    button.textContent = label;
  }
}

// Every run carries a number, so an answer that arrives after a reset or a new pick is dropped.
let generation = 0;

async function tryIt() {
  const change = picked();
  const mine = ++generation;
  $('safe').replaceChildren();
  const result = await ask('api/try?change=' + change.id, $('try'), $('result'));
  if (!result || mine !== generation) return false;
  tried = change;
  const parts = [el('h2', '', change.title + ': ' + result.calls + ' real calls, before and after'), ...trialView(result)];
  parts.push(el('p', '', 'Why: ' + change.why));
  const box = el('div', 'box');
  const button = el('button', 'primary', 'Take the safe way');
  button.type = 'button';
  button.id = 'safeButton';
  if (change.fix) {
    box.append(el('p', '', change.fix), button);
    button.addEventListener('click', takeSafeWay);
  } else {
    button.disabled = true;
    box.append(button, el('p', 'built', 'Nothing to fix: this change is already safe.'));
  }
  parts.push(box);
  $('result').replaceChildren(...parts);
  return true;
}

async function takeSafeWay() {
  const mine = ++generation;
  const stages = await ask('api/safe?change=' + tried.id, $('safeButton'), $('safe'));
  if (!stages || mine !== generation) return false;
  const nodes = [el('h2', '', 'The safe way, each step tried the same way')];
  stages.forEach((s, i) => {
    const node = el('div', 'stage');
    node.append(el('h3', '', 'Step ' + (i + 1) + ' of ' + stages.length + ': ' + s.title), ...trialView(s.result));
    nodes.push(node);
  });
  $('safe').replaceChildren(...nodes);
  $('safe').scrollIntoView({ behavior: 'smooth' });
  return true;
}

async function twice() {
  const mine = generation;
  $('twiceOut').replaceChildren();
  const r = await ask('api/twice', $('twice'), $('twiceOut'));
  if (!r || mine !== generation) return false;
  const box = el('ul');
  const same = r.first === r.second ? 'Both got the same new connection.' : 'They got different answers.';
  const when = r.overlapped ? 'The second arrived while the first was still working.' : 'The second arrived after the first had finished.';
  box.append(
    el('li', '', '2 copies sent together: ' + r.made + (r.made === 1 ? ' connection made. ' : ' connections made. ') + same),
    el('li', '', when),
    el('li', '', 'Same key, another speed: refused. ' + r.other),
  );
  $('twiceOut').replaceChildren(box);
  return true;
}

function reset() {
  generation++;
  tried = null;
  document.querySelector('input[value=rename]').checked = true;
  $('safe').replaceChildren();
  $('twiceOut').replaceChildren();
  closeTour();
  idle();
  window.scrollTo(0, 0);
}

const tour = [
  { text: 'Step 1 of 4. Rename a field and let the old programs call the changed service.', button: 'Try the rename',
    go: async () => { document.querySelector('input[value=rename]').checked = true; const ok = await tryIt(); if (ok) $('result').scrollIntoView(); return ok; } },
  { text: 'Step 2 of 4. Reports shows 0 and no error. Three teams work, yet the default rules flag the file.', button: 'Next',
    go: async () => { $('safeButton')?.scrollIntoView({ block: 'center' }); return true; } },
  { text: 'Step 3 of 4. Add the new name beside the old one, move the teams, remove the old one.', button: 'Take the safe way',
    go: async () => { if (!tried || !tried.fix) { document.querySelector('input[value=rename]').checked = true; if (!await tryIt()) return false; } return takeSafeWay(); } },
  { text: 'Step 4 of 4. Last, send one create request twice at once.', button: 'Send it and close the tour',
    go: async () => { $('twice').scrollIntoView(); const ok = await twice(); if (ok) $('twiceOut').scrollIntoView({ block: 'center' }); return ok; } },
];
let at = 0;

function showStep() {
  $('tour').hidden = false;
  $('tourText').textContent = tour[at].text;
  $('tourGo').textContent = tour[at].button;
}
function closeTour() {
  $('tour').hidden = true;
  at = 0;
}

async function start() {
  const res = await fetch('api/changes');
  changes = await res.json();
  for (const c of changes) {
    const label = el('label');
    const radio = el('input');
    radio.type = 'radio';
    radio.name = 'change';
    radio.value = c.id;
    radio.checked = c.id === 'rename';
    const text = el('span', '', c.title);
    text.append(el('small', '', c.detail));
    label.append(radio, text);
    $('choices').append(label);
  }
  $('try').disabled = false;
  idle();
}

$('form').addEventListener('submit', (e) => { e.preventDefault(); tryIt(); });
$('reset').addEventListener('click', reset);
$('twice').addEventListener('click', twice);
$('tourStart').addEventListener('click', () => { at = 0; showStep(); });
$('tourClose').addEventListener('click', closeTour);
$('tourGo').addEventListener('click', async () => {
  const button = $('tourGo');
  button.disabled = true;
  const step = at;
  const ok = await tour[step].go();
  button.disabled = false;
  if (!ok || $('tour').hidden || at !== step) return;
  if (step === tour.length - 1) { closeTour(); return; }
  at++;
  showStep();
});
start().catch(() => $('result').replaceChildren(el('p', 'error', 'The page could not load its choices. Please reload.')));
