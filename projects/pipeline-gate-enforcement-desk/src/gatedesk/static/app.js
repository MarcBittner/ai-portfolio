const $ = (id) => document.getElementById(id);
const WORDS = { holds: 'Stops it', leaks: 'Lets it through', skipped: 'Skippable', unknown: 'Cannot be told', missing: 'Not there' };
const ADVICE = { now: ['holds', 'Require it now'], after: ['skipped', "After this week's changes"], not_yet: ['leaks', 'Not this week'] };
const ESTATE = 'estate.yaml';
const START = ['claims-api', 'vulnerability'];
const state = { sample: null, base: {}, files: {}, estate: '', hours: {}, board: null, pick: START, way: 0, proposal: null, open: START[0], turn: 0, drafts: {} };
const KEPT = ['base', 'files', 'estate', 'hours'];

function el(tag, props = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
    else if (key === 'class') node.className = value;
    else if (value === true) node.setAttribute(key, '');
    else if (value !== false && value != null) node.setAttribute(key, value);
  }
  node.append(...kids.flat().filter((kid) => kid != null));
  return node;
}

/** Text with `code` in it. */
const say = (text) => String(text).split('`').map((part, i) => (i % 2 ? el('code', {}, part) : part));
const plural = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`;

async function post(path, body) {
  const answer = await fetch(path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
  let found = {};
  try { found = await answer.json(); } catch { /* the message below covers it */ }
  if (!answer.ok) throw new Error(found.detail || `The server answered ${answer.status}. Try again.`);
  return found;
}

function fail(error) {
  $('error').hidden = !error;
  $('error').textContent = error ? (error instanceof TypeError ? 'The server cannot be reached. Try again in a moment.' : error.message) : '';
}

/** Runs one action with its button disabled, and shows what went wrong. */
async function act(button, work) {
  if (button) button.disabled = true;
  try { fail(null); return await work(); } catch (error) { fail(error); return undefined; } finally { if (button) button.disabled = false; }
}

/** Drills the given files. The page changes only when that worked, and only for the latest request. */
async function drill(change = {}) {
  const turn = ++state.turn;
  const next = { files: change.files ?? state.files, estate: change.estate ?? state.estate, hours: change.hours ?? state.hours };
  const board = await post('/api/drill', next);
  if (turn !== state.turn) return false;
  for (const name of [...Object.keys(next.files), ESTATE]) {
    if ((name === ESTATE ? next.estate : next.files[name]) !== textOf(name)) delete state.drafts[name];
  }
  Object.assign(state, next, { board, proposal: null, way: 0 });
  remember();
  if (!(state.pick[0] in state.files)) state.pick = [Object.keys(state.files)[0], state.pick[1]];
  render();
  return true;
}

/** Keeps the work of this tab over a reload. Nothing is lost if the browser refuses. */
function remember() {
  try { sessionStorage.setItem('desk', JSON.stringify(Object.fromEntries(KEPT.map((k) => [k, state[k]])))); } catch { /* private mode or full */ }
}

async function start() {
  let kept = null;
  try { kept = JSON.parse(sessionStorage.getItem('desk')); } catch { /* start with the sample */ }
  if (!kept || !KEPT.every((k) => kept[k] != null)) return reset();
  state.base = kept.base;
  try { return await drill(kept); } catch (error) { if (error instanceof TypeError) throw error; return reset(); }
}

function render() { renderHead(); renderBoard(); renderDetail(); renderWeek(); renderFiles(); }

function renderHead() {
  const { gates, on_paper: paper, hold } = state.board.headline;
  $('headline').textContent = `On paper, ${paper === gates ? `all ${gates}` : `${paper} of ${gates}`} release gates are in place. ` +
    (hold === 0 ? 'None would stop a bad release.' : hold === gates ? 'All of them would stop a bad release.' : `Only ${hold} would stop a bad release.`);
}

function renderBoard() {
  const { rows, gates } = state.board;
  $('heads').replaceChildren(el('th', {}, 'Pipeline'), el('th', { class: 'num' }, 'Releases / week'),
    ...Object.values(gates).map((title) => el('th', {}, title)));
  $('rows').replaceChildren(...rows.map((row) => el('tr', {},
    el('td', {}, el('span', { class: 'who' }, row.name), el('span', { class: 'sys' }, row.listed ? `${row.system}, ${row.team}` : `${row.system}. Not in estate.yaml, so counted as 1 release a week`)),
    el('td', { class: 'num' }, String(row.releases), el('span', { class: 'phone' }, ' a week')),
    row.error
      ? el('td', { colspan: 4 }, el('button', { class: 'cell unknown', type: 'button', onclick: () => openFile(row.name, row.error_line) },
        el('b', {}, `Cannot be read${row.error_line ? `, line ${row.error_line}` : ''}`), row.error))
      : Object.keys(gates).map((gate) => {
        const cell = row.cells[gate];
        const on = state.pick[0] === row.name && state.pick[1] === gate;
        return el('td', { 'data-gate': gates[gate] }, el('button', { class: `cell ${cell.status}`, type: 'button', 'aria-pressed': String(on),
          'aria-label': `${row.name}, ${gates[gate]}: ${WORDS[cell.status]}, ${cell.short}`, onclick: () => choose(row.name, gate) },
        el('b', {}, WORDS[cell.status]), cell.short));
      }))));
}

function choose(name, gate) {
  Object.assign(state, { pick: [name, gate], way: 0, proposal: null });
  renderBoard();
  renderDetail();
  const box = $('detail').getBoundingClientRect();
  if (box.top > innerHeight - 160 || box.top < 0) $('detail').scrollIntoView({ behavior: 'smooth', block: 'start' });
  $('detail').focus({ preventScroll: true });
}

function excerpt(text, line, around = 1) {
  const lines = text.split('\n');
  const from = Math.max(1, line - around);
  const shown = lines.slice(from - 1, line + around);
  const indent = Math.min(...shown.filter((l) => l.trim()).map((l) => l.search(/\S/)));
  return el('pre', { class: 'wrap' }, shown.map((one, i) => el('span', { class: from + i === line ? 'hit' : '' },
    el('span', { class: 'n' }, String(from + i)), one.slice(indent) || ' ')));
}

const diff = (text) => el('pre', { class: 'wrap' }, text.split('\n').filter((l) => l && !/^(#|---|\+\+\+)/.test(l)).map((line) => el('span', {
  class: { '+': 'add', '-': 'del', '@': 'at' }[line[0]] || '' }, line)));

function chain(hops, text) {
  return el('ol', { class: 'chain' }, hops.map((hop) => el('li', { class: hop.state }, el('b', {}, hop.title),
    hop.text ? el('p', {}, say(hop.text)) : null,
    hop.line && ['lost', 'open'].includes(hop.state) ? excerpt(text, hop.line) : null)));
}

function renderDetail() {
  const [name, gate] = state.pick;
  const row = state.board.rows.find((r) => r.name === name);
  const box = $('detail');
  if (row.error) {
    box.replaceChildren(el('h2', {}, name), el('p', {}, row.error),
      el('button', { type: 'button', onclick: () => openFile(name, row.error_line) }, 'Open the file'));
    return;
  }
  const cell = row.cells[gate];
  const kids = [el('h2', {}, `${name}: ${state.board.gates[gate]}`), el('span', { class: `tag ${cell.status}` }, WORDS[cell.status])];
  if (cell.routes.length) {
    kids.push(el('div', { class: 'ways', role: 'group', 'aria-label': 'Ways into production' }, cell.routes.map((way, i) => el('button', {
      type: 'button', 'aria-pressed': String(i === state.way), onclick: () => { state.way = i; renderDetail(); } },
    el('i', { class: way.status }), way.label))));
    kids.push(chain(cell.routes[state.way].hops, state.files[name]));
  } else {
    kids.push(el('p', {}, cell.status === 'missing' ? 'No command in this file is such a gate, so nothing can stop the release here.'
      : 'The tool does not guess. This is what it cannot see:'));
  }
  if (cell.notes.length) {
    kids.push(el('h3', {}, 'What the tool did not follow'), el('ul', {}, cell.notes.map((n) => el('li', { class: 'small' }, `Line ${n.line}: `, say(n.text)))));
  }
  kids.push(...repair(name, gate, cell), el('p', { class: 'back' }, el('a', { href: '#board' }, 'Back to the table')));
  box.replaceChildren(...kids);
}

function repair(name, gate, cell) {
  const hand = (line) => el('button', { type: 'button', class: 'plain', onclick: () => openFile(name, line) }, 'Open the file');
  const line = cell.routes[state.way]?.hops.find((h) => ['lost', 'open'].includes(h.state))?.line;
  const fix = cell.fix;
  if (!fix || fix.kind === 'none') return [];
  if (state.proposal) {
    const found = state.proposal;
    return [el('h3', {}, 'The change'), el('ul', {}, found.edits.map((e) => el('li', {}, say(e)))), diff(found.diff),
      el('p', {}, 'Drilled again with this change: ', el('b', {}, WORDS[found.cell.status].toLowerCase()), ` on ${found.cell.routes.length === 1
        ? 'the only way in' : found.cell.routes.length === 2 ? 'both ways in' : `all ${found.cell.routes.length} ways in`}. ${found.also.length ? `${found.also.join(', ')} also ${found.also.length === 1 ? 'holds' : 'hold'}.` : ''}`),
      el('div', { class: 'row' }, el('button', { type: 'button', onclick: (e) => act(e.target, () => drill({ files: { ...state.files, [name]: found.text } })) }, 'Keep this change'),
        el('button', { type: 'button', class: 'plain', onclick: () => { state.proposal = null; renderDetail(); } }, 'Discard'))];
  }
  if (fix.kind === 'edit') {
    return [el('div', { class: 'row' }, el('button', { type: 'button', onclick: (e) => act(e.target, async () => {
      const found = await post('/api/fix', { name, gate, text: state.files[name], estate: state.estate });
      if (state.pick[0] === name && state.pick[1] === gate) { state.proposal = found; renderDetail(); }
    }) }, 'Write the change'), hand(line))];
  }
  if (fix.kind === 'setting') {
    return [el('p', {}, say(fix.reason)), el('div', { class: 'row' }, el('button', { type: 'button', onclick: (e) => act(e.target, async () => {
      const { estate } = await post('/api/reviewer', { estate: state.estate, name, environment: fix.environment });
      await drill({ estate });
    }) }, 'Record the approver'), hand(line))];
  }
  return [el('p', {}, say(fix.reason)), el('div', { class: 'row' }, hand(line))];
}

const changeItem = (c) => el('li', {}, el('button', { class: 'link', type: 'button', onclick: () => choose(c.pipeline, c.gate) }, c.pipeline),
  ` ${c.gates}, ${c.hours} h`);

function renderWeek() {
  const { advice, work, left, note, exact, headline } = state.board;
  if (!$('people').contains(document.activeElement)) {
    $('people').replaceChildren(...work.map((p) => el('label', {}, `${p.who}, h`, el('input', { type: 'number', min: 0, max: 200, step: 0.5, required: true,
      value: p.hours, 'data-who': p.who, title: `Knows ${p.knows.join(', ')}` }), el('span', { class: 'small' }, p.knows.join(', ')))),
    work.length ? el('button', { type: 'submit' }, 'Plan the week') : el('p', {}, 'estate.yaml names nobody under `team`.'));
  }
  $('advice').tBodies[0].replaceChildren(...advice.map((a) => el('tr', {}, el('td', {}, a.title),
    el('td', {}, el('span', { class: `tag ${ADVICE[a.decision][0]}` }, ADVICE[a.decision][1])), el('td', {}, a.reason),
    el('td', { 'data-head': 'If you required it today' }, a.refused.length ? `${a.refused_releases} of ${plural(headline.releases, 'release')} a week refused, in ${plural(a.refused.length, 'pipeline')}: ${a.refused.join(', ')}` : 'Nothing refused'))));
  $('work').replaceChildren(...work.map((p) => el('div', {}, el('h3', {}, `${p.who}: ${p.changes.reduce((sum, c) => sum + c.hours, 0)} of ${p.hours} h`),
    p.changes.length ? el('ul', {}, p.changes.map(changeItem)) : el('p', { class: 'small' }, 'No change this week.'))),
  left.length ? el('div', {}, el('h3', {}, 'Left open'), el('ul', {}, left.map(changeItem))) : null,
  exact ? null : el('p', { class: 'small' }, 'There are too many changes to try every split, so a better plan may exist.'));
  for (const gap of [...$('work').childNodes]) if (gap.nodeType === 3) gap.remove();
  $('note').value = note;
}

function renderFiles() {
  const names = [...Object.keys(state.files), ESTATE];
  if (!names.includes(state.open)) [state.open] = names;
  $('which').replaceChildren(...names.map((n) => el('option', { value: n, selected: n === state.open }, n + (changed(n) ? ' (changed)' : ''))));
  showFile();
}

const textOf = (name) => (name === ESTATE ? state.estate : state.files[name]);
const changed = (name) => name in state.base && state.base[name] !== textOf(name);

function showFile() {
  const draft = state.drafts[state.open];
  $('editor').value = draft ?? textOf(state.open);
  $('download').hidden = state.open === ESTATE || !changed(state.open);
  $('remove').hidden = state.open === ESTATE || Object.keys(state.files).length < 2;
  $('state').textContent = draft == null ? '' : 'Not drilled yet';
}

function openFile(name, line) {
  state.open = name;
  $('which').value = name;
  showFile();
  const editor = $('editor');
  editor.scrollIntoView({ behavior: 'smooth', block: 'center' });
  if (!line) return;
  const lines = editor.value.split('\n');
  const from = lines.slice(0, line - 1).join('\n').length + (line > 1 ? 1 : 0);
  editor.focus({ preventScroll: true });
  editor.setSelectionRange(from, from + (lines[line - 1] || '').length);
  editor.scrollTop = Math.max(0, (line - 8) * 21);
}

function save(name, text) {
  const link = el('a', { href: URL.createObjectURL(new Blob([text], { type: 'text/plain' })), download: name });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

async function reset() {
  state.sample ??= await (await fetch('/api/sample')).json();
  Object.assign(state, { pick: START, open: START[0], drafts: {}, base: { ...state.sample.files, [ESTATE]: state.sample.estate } });
  document.activeElement?.blur();
  await drill({ files: { ...state.sample.files }, estate: state.sample.estate, hours: {} });
}

$('reset').addEventListener('click', (e) => act(e.target, reset));
$('people').addEventListener('submit', (event) => {
  event.preventDefault();
  const hours = Object.fromEntries([...$('people').querySelectorAll('input')].map((i) => [i.dataset.who, Number(i.value)]));
  act(event.submitter, () => drill({ hours }));
});
$('copy').addEventListener('click', async () => {
  try { await navigator.clipboard.writeText($('note').value); $('copy').textContent = 'Copied'; } catch { $('note').select(); $('copy').textContent = 'Press Ctrl+C'; }
  setTimeout(() => { $('copy').textContent = 'Copy the note'; }, 1500);
});
$('which').addEventListener('change', () => { state.open = $('which').value; showFile(); });
$('editor').addEventListener('input', () => {
  state.drafts[state.open] = $('editor').value;
  $('state').textContent = 'Not drilled yet';
});
$('again').addEventListener('click', (e) => act(e.target, async () => {
  const text = $('editor').value;
  const name = state.open;
  const own = name === ESTATE;
  if (!own) state.pick = [name, state.pick[1]];
  const done = await drill(own ? { estate: text, hours: {} } : { files: { ...state.files, [name]: text } });
  if (!done) return;
  delete state.drafts[name];
  $('state').textContent = 'Drilled. The table and the plan above are up to date.';
}));
$('remove').addEventListener('click', (e) => act(e.target, () => {
  const { [state.open]: _, ...files } = state.files;
  return drill({ files });
}));
$('download').addEventListener('click', (e) => act(e.target, async () => {
  const name = state.open;
  const { patches } = await post('/api/patch', { estate: state.estate, before: { [name]: state.base[name] }, after: { [name]: state.files[name] } });
  save(`${name}.patch`, patches[name]);
}));
$('add').addEventListener('submit', (event) => {
  event.preventDefault();
  act(event.submitter, async () => {
    const name = $('name').value.trim();
    if (name in state.files || name === ESTATE) throw new Error(`There is already a file called ${name}.`);
    const file = $('open').files[0];
    if (!file) throw new Error('Choose the file of the new pipeline first.');
    if (file.size > 60000) throw new Error('A file can have at most 60,000 characters.');
    const text = await file.text();
    const before = [state.open, state.pick];
    state.open = name;
    state.pick = [name, state.pick[1]];
    try { await drill({ files: { ...state.files, [name]: text } }); } catch (error) { [state.open, state.pick] = before; throw error; }
    state.base[name] = text;
    remember();
    $('add').reset();
    $('desk').scrollIntoView({ behavior: 'smooth' });
  });
});

act($('reset'), start);
