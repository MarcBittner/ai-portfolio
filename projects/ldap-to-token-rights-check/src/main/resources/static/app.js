'use strict';
const $ = (id) => document.getElementById(id);

// Text only ever goes in as text, never as markup.
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key === 'onclick') node.addEventListener('click', value);
    else node.setAttribute(key, value);
  }
  node.append(...children.filter((c) => c !== '' && c !== false && c !== undefined && c !== null));
  return node;
}

const shortName = (file) => file.split('/').pop();

function ref(file, line, hit) {
  const where = file.startsWith('upgrade/') ? 'new ' : '';
  return el('button', { type: 'button', class: hit ? 'ref hit' : 'ref', onclick: () => openSource(file, line) },
    `${where}${shortName(file)}:${line}`);
}

function refAt(at, hit) {
  const colon = at.lastIndexOf(':');
  return ref(at.slice(0, colon), Number(at.slice(colon + 1)), hit);
}

async function call(url, options) {
  const response = await fetch(url, options);
  const body = await response.json();
  if (!response.ok) throw new Error(body.error);
  return body;
}

async function openSource(file, line) {
  const source = await call(`/api/source?file=${encodeURIComponent(file)}`);
  $('source-name').textContent = file.replace(/^upgrade\//, 'new version: ') + (line ? `, line ${line}` : '');
  $('source-lines').replaceChildren(...source.lines.map((text, i) =>
    el('li', i + 1 === line ? { class: 'target' } : {}, text || ' ')));
  $('source').showModal();
  const target = $('source-lines').querySelector('.target');
  if (target) target.scrollIntoView({ block: 'center', inline: 'nearest' });
  else $('source').querySelector('.scroll').scrollTop = 0;
}

let asked = 0;

async function loadMap() {
  const mine = ++asked;
  const upgrade = $('upgrade').value;
  const map = await call(`/api/map?upgrade=${upgrade}`);
  if (mine !== asked) return;
  drawMap(map, upgrade);
  drawPieces(map);
}

function drawMap(map, upgrade) {
  const reached = new Set(map.reach.marks.map((m) => `${m.file}:${m.line}`));
  const files = new Set(map.reach.files);
  const head = el('tr', {}, el('th', {}, 'Request or job'),
    ...map.tables.map((t) => el('th', {}, t.replace('_', ' '))),
    el('th', {}, 'Sign-in and permission decided at'));
  const body = el('tbody');

  const cell = (rows) => {
    if (!rows.length) return el('td');
    const write = rows.some((r) => r.write);
    const read = rows.some((r) => !r.write);
    const first = rows.find((r) => r.write) || rows[0];
    const label = write && read ? 'R W' : write ? 'W' : 'R';
    return el('td', {}, el('button', {
      type: 'button', class: reached.has(`${first.file}:${first.line}`) ? 'ref hit' : 'ref',
      title: `${write ? 'writes' : 'reads'} at ${shortName(first.file)}:${first.line}`,
      onclick: () => openSource(first.file, first.line),
    }, label));
  };
  const lines = (marks) => {
    const seen = new Map(marks.map((m) => [`${m.file}:${m.line}`, m]));
    return el('td', {}, ...[...seen.values()].map((m) => ref(m.file, m.line, reached.has(`${m.file}:${m.line}`))));
  };

  for (const part of map.parts) {
    const touched = part.files.some((f) => files.has(f));
    body.append(el('tr', { class: 'part' }, el('th', { colspan: map.tables.length + 2 }, part.name,
      touched ? el('span', { class: 'tag' }, 'changes') : '',
      part.listed ? '' : el('span', { class: 'tag missing' }, 'missing from the list the team was given'))));
    const served = map.entries.filter((e) => e.part === part.id);
    for (const entry of served) {
      const access = map.access.filter((a) => a.entry === entry.handler && part.files.includes(a.file));
      const checks = map.checks.filter((c) => c.entry === entry.handler);
      body.append(el('tr', touched ? { class: 'reached' } : {},
        el('th', { scope: 'row' }, entry.action),
        ...map.tables.map((t) => cell(access.filter((a) => a.table === t))), lines(checks)));
    }
    if (!served.length) {
      const own = map.access.filter((a) => part.files.includes(a.file));
      const marks = map.reach.marks.filter((m) => part.files.includes(m.file) && m.why !== 'asks the sign-in class');
      body.append(el('tr', touched ? { class: 'reached' } : {},
        el('th', { scope: 'row' }, upgrade === 'ldap' ? 'Sign-in and audit, used by all' : 'Connection and audit, used by all'),
        ...map.tables.map((t) => cell(own.filter((a) => a.table === t))), lines(marks)));
    }
  }
  $('map').replaceChildren(el('thead', {}, head), body);

  const missing = map.parts.filter((p) => !p.listed).map((p) => p.name.toLowerCase());
  $('map-note').textContent = `Read from the code just now: ${map.parts.length} parts of the program, ${map.entries.length} requests and jobs, `
    + `${map.tables.length} tables; the change reaches ${files.size} files. R reads a table, W writes it. Orange marks what the change reaches.`
    + (missing.length ? ` Missing from the list of parts the team was given: the ${missing.join(', ')}.` : '');
  $('not-read').replaceChildren(el('h3', {}, 'Not read, a person looks'), el('ul', {},
    ...map.notRead.map((n) => el('li', {}, ref(n.file, n.line), ` ${n.why}`))));
}

function drawPieces(map) {
  $('pieces').replaceChildren(...map.pieces.map((piece) => {
    const notes = map.notes.filter((n) => n.piece === piece.name);
    const seen = new Map([...piece.marks].reverse().map((m) => [m.file, m]));
    return el('li', {},
      el('div', {},
        el('h3', {}, piece.name, el('span', { class: `risk ${piece.risk}` }, `${piece.risk} risk`)),
        el('p', { class: 'small' }, piece.after.length ? `After: ${piece.after.join(', ')}` : 'Can start now')),
      el('div', {},
        el('p', {}, el('strong', {}, 'Files: '), ...[...seen.values()].map((m) => ref(m.file, m.line, true))),
        el('p', {}, el('strong', {}, 'Why this risk: '), piece.why),
        el('p', {}, el('strong', {}, 'Done when: '), piece.check),
        ...notes.map((n) => el('p', {}, el('strong', {}, 'Watch: '), `${n.text} `, ref(n.file, n.line)))));
  }));
  const dropped = map.notesDropped
    ? ` ${map.notesDropped} sentence(s) dropped because they pointed at no line the map knows.` : '';
  $('note-source').textContent = `"Watch" sentences: ${map.noteSource}. Each is kept only if it points at a line the map knows.${dropped}`;
}

const VERDICTS = {
  'same-allowed': ['✓', 'allowed before and after'],
  'same-refused': ['·', 'refused before and after'],
  loses: ['−', 'LOSES: allowed before, refused after'],
  gains: ['+', 'GAINS: refused before, allowed after'],
  changed: ['!', 'refused both times, with a different answer'],
};
const money = (amount) => Number(amount).toLocaleString('en-US', { minimumFractionDigits: 2 });
const said = (answer) => `${answer.status === '200' ? 'Allowed' : 'Refused'} (${answer.status}): ${answer.body}`;

function groups(person) {
  const directory = person.directory.map((g) => (g.through ? `${g.group} (through ${g.through})` : g.group));
  return [
    el('p', {}, el('strong', {}, 'Directory groups: '), directory.join(', ') || 'none'),
    el('p', {}, el('strong', {}, 'Groups written into the token: '), person.token.join(', ') || 'none'),
  ];
}

function detail(result, c) {
  const person = result.people.find((p) => p.name === c.person);
  const differs = !c.verdict.startsWith('same');
  return el('div', differs ? { class: 'diff' } : {},
    el('p', {}, el('strong', {}, `${c.person}: ${c.action}${c.amount ? ` of ${money(c.amount)}` : ''}. `), VERDICTS[c.verdict][1]),
    el('p', { class: 'mono' }, c.request),
    el('div', { class: 'answers' },
      el('div', {}, el('strong', {}, 'Before (directory)'), el('br'), said(c.before)),
      el('div', {}, el('strong', {}, 'After (token)'), el('br'), said(c.after))),
    el('p', {}, 'Decided at ', refAt(c.decidedAt, differs)),
    ...(differs && person ? [...groups(person),
      el('p', {}, 'The old sign-in follows groups inside groups at ', refAt(result.oldGroupsLine),
        '; the new one takes the list from the token at ', refAt(result.newGroupsLine), '.')] : []));
}

function drawResult(result) {
  const answers = result.cells.length;
  const differ = result.differences.length;
  const badTokens = result.tokenChecks.filter((c) => c.after.status !== '401').length;
  const banner = result.passed
    ? el('div', { class: 'banner ok' }, `Passed: all ${answers} answers are the same, and all ${result.tokenChecks.length} bad tokens are refused.`)
    : el('div', { class: 'banner stop' }, `Release stopped: ${differ} of ${answers} answers ${differ === 1 ? 'differs' : 'differ'}.`
      + (badTokens ? ` ${badTokens} bad token(s) accepted.` : ''));
  const chosen = el('div');
  if (differ) chosen.append(detail(result, result.differences[0]));

  const columns = [];
  const people = [];
  for (const c of result.cells) {
    const column = c.amount ? `Pay ${money(c.amount)}` : c.action;
    if (!columns.includes(column)) columns.push(column);
    if (!people.includes(c.person)) people.push(c.person);
  }
  const square = (c) => el('td', { class: c.verdict },
    el('button', {
      type: 'button',
      'aria-label': `${c.person}, ${c.action}${c.amount ? ` of ${money(c.amount)}` : ''}: ${VERDICTS[c.verdict][1]}`,
      onclick: () => { chosen.replaceChildren(detail(result, c)); chosen.scrollIntoView({ block: 'nearest' }); },
    }, VERDICTS[c.verdict][0]));
  const grid = el('table', { id: 'grid' },
    el('thead', {}, el('tr', {}, el('th', {}, 'Action'), ...people.map((name) => el('th', {}, name)))),
    el('tbody', {}, ...columns.map((column) => el('tr', {},
      el('th', { scope: 'row' }, column),
      ...people.map((name) => square(result.cells.find((c) => c.person === name
        && (c.amount ? `Pay ${money(c.amount)}` : c.action) === column)))))));

  const others = differ > 1 ? el('p', { class: 'small' }, `The first of ${differ} is shown. Press any red square to see another.`) : '';
  $('result').replaceChildren(
    el('h2', {}, 'Before and after'),
    el('p', { class: 'small' }, `Token groups: ${result.mapping}.`),
    banner, chosen, others,
    el('p', { class: 'small' }, '✓ allowed both times, · refused both times, − loses, + gains, ! other change. Press a square for both answers.'),
    el('div', { class: 'scroll' }, grid),
    el('h3', {}, 'Bad tokens and a removed account'),
    el('p', { class: 'small' }, '"Adjuster who left" was removed after the token was issued. The tokens below exist only in the new version; the old one is tried with a wrong password.'),
    el('div', { class: 'scroll' }, el('table', {},
      el('thead', {}, el('tr', {}, el('th', {}, 'Tried'), el('th', {}, 'Before'), el('th', {}, 'After'))),
      el('tbody', {}, ...result.tokenChecks.map((c) => el('tr', {},
        el('th', { scope: 'row' }, c.name), el('td', {}, c.before.status), el('td', {}, c.after.status)))))));
  $('result').hidden = false;
}

let running = 0;

async function run() {
  const mine = ++running;
  $('run').disabled = true;
  $('run').textContent = 'Running every account on both versions';
  try {
    const result = await call('/api/run', { method: 'POST', body: JSON.stringify({ mapping: $('mapping').value }) });
    if (mine !== running) return;
    drawResult(result);
    $('result').scrollIntoView({ behavior: 'smooth', block: 'start' });
  } catch (error) {
    if (mine !== running) return;
    $('result').replaceChildren(el('p', {}, error.message));
    $('result').hidden = false;
  } finally {
    if (mine === running) choices();
  }
}

function choices() {
  const signIn = $('upgrade').value === 'ldap';
  $('run').textContent = 'Run before and after';
  $('run').disabled = !signIn;
  $('mapping').disabled = !signIn;
  $('why-not').hidden = signIn;
  $('why-not').textContent = signIn ? ''
    : 'Before-and-after runs exist for the sign-in change only. For the driver, this page shows what is reached and the pieces.';
}

function forget() {
  running++;
  $('result').hidden = true;
  $('result').replaceChildren();
  choices();
}

const TOUR = [
  ['map-box', 'This map was read from the code, not typed. Orange rows change. The nightly job was missing from the list the team was given.'],
  ['run', 'Press Run before and after. Every account tries every action on the old and the new version.'],
  ['mapping', 'With the first choice here, the run finds one difference and stops the release. Then pick another choice and run again.'],
  ['pieces-box', 'The work is cut into pieces in order. Each file and line number opens the source.'],
];
let step = -1;

function tour(next) {
  document.querySelectorAll('.spot').forEach((n) => n.classList.remove('spot'));
  step = next;
  $('tour').hidden = step < 0 || step >= TOUR.length;
  if ($('tour').hidden) { step = -1; return; }
  const [target, text] = TOUR[step];
  $(target).classList.add('spot');
  $(target).scrollIntoView({ behavior: 'smooth', block: 'center' });
  $('tour-count').textContent = `Step ${step + 1} of ${TOUR.length}`;
  $('tour-text').textContent = text;
  $('tour-next').textContent = step === TOUR.length - 1 ? 'Close tour' : 'Next';
}

$('run').addEventListener('click', run);
$('mapping').addEventListener('change', forget);
const show = () => loadMap().catch(() => { $('map-note').textContent = 'The map could not be loaded. Reload the page.'; });
$('upgrade').addEventListener('change', () => { forget(); show(); });
$('reset').addEventListener('click', () => {
  $('upgrade').value = 'ldap';
  $('mapping').value = 'listed';
  forget();
  tour(-1);
  show();
  window.scrollTo(0, 0);
});
$('tour-start').addEventListener('click', () => tour(0));
$('tour-next').addEventListener('click', () => tour(step + 1));
$('source-close').addEventListener('click', () => $('source').close());
document.querySelectorAll('footer [data-file]').forEach((b) => b.addEventListener('click', () => openSource(b.dataset.file, 0)));

// A reloaded page starts like a first visit.
$('upgrade').value = 'ldap';
$('mapping').value = 'listed';
choices();
show();
