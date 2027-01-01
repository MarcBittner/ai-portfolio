const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
};
const count = (n) => n.toLocaleString('en-US');
const dollars = (cents) => `$${(cents / 100).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

let setup;
let version = 'written';
let running = 0;
let step = 1;
const rows = [];
const STEPS = ['press the button.', 'open Firm L to see the line that stopped it.', 'try the repair "Portions of 2,000 time entries".', 'now try "Portions of 50 matters".'];

const current = () => setup.versions.find((v) => v.id === version);

function tour(done) {
  if (step && done === step) step = step === 4 ? 0 : step + 1;
  $('tour').hidden = !step;
  if (!step) return;
  $('step').textContent = `Step ${step} of 4: ${STEPS[step - 1]}`;
  $('end-tour').hidden = step === 1;
  $('end-tour').textContent = step === 4 ? 'Close tour' : 'End tour';
}

function showCode() {
  const v = current();
  $('code-name').textContent = `Show the code: ${v.file}.cls (Salesforce Apex, ${v.code.split('\n').length} lines)`;
  $('source').textContent = v.code;
  $('cost').textContent = `${v.about} ${v.cost}`;
}

function emptyTable() {
  $('firms').className = 'before';
  const body = $('firms').tBodies[0];
  body.replaceChildren();
  rows.length = 0;
  for (const firm of setup.firms) {
    const name = el('td', {}, el('span', { className: 'firm', textContent: firm.name }), el('span', { className: 'size', textContent: count(firm.total) }));
    const row = el('tr', {}, name, el('td', { textContent: '…' }), el('td', { className: 'num' }), el('td'));
    rows.push(row);
    body.append(row);
  }
}

/** The lines from `at` to the end of the statement, with the first one marked. */
function excerpt(code, at) {
  const lines = code.split('\n');
  let end = at;
  while (end < lines.length && !lines[end - 1].includes(';')) end++;
  return el('pre', {}, ...lines.slice(at - 1, end).map((line, i) => el(i ? 'span' : 'mark', { textContent: `${String(at + i).padStart(2)}  ${line}\n` })));
}

const invoice = (title, all) => el('div', { className: 'invoice' }, el('h3', { textContent: title }), ...all.map((i) => el('dl', {},
  el('dt', { textContent: 'Hours' }), el('dd', { textContent: (i.tenths / 10).toLocaleString('en-US', { minimumFractionDigits: 1 }) }),
  el('dt', { textContent: 'Discount' }), el('dd', { textContent: dollars(i.discount) }),
  el('dt', { textContent: 'Total' }), el('dd', { textContent: dollars(i.total) }))));

function proof(firm, v) {
  const code = current().code;
  const at = (pattern) => code.split('\n').findIndex((l) => pattern.test(l)) + 1;
  if (v.status === 'stopped') {
    return [
      el('p', { textContent: `The line that was running: line ${v.stop.line}.` }),
      excerpt(code, v.stop.line),
      el('p', { textContent: `At that moment the run had read ${count(v.stop.records)} records. The next one stopped it: ${v.stop.error}. Nothing of that run was saved. ${firm.name} has ${count(firm.waiting)} time entries to bill.` }),
    ];
  }
  const w = v.wrong[0];
  const billed = w.billed.reduce((sum, i) => sum + i.total, 0);
  const right = w.right ? w.right.total : 0;
  const line = at(/Database\.executeBatch/) || at(/insert draft/);
  return [
    el('p', { textContent: `The run ended without any error. It cut the time into ${count(v.portions)} portions at this line:` }),
    excerpt(code, line),
    el('p', { textContent: `Matter ${w.matter}, the largest difference of ${count(v.wrongCount)} wrong at ${firm.name}:` }),
    el('div', { className: 'pair' },
      invoice(w.billed.length === 1 ? 'What the change bills' : `What the change bills: ${w.billed.length} invoices`, w.billed),
      invoice('What it should be', w.right ? [w.right] : [])),
    el('p', { className: 'diff', textContent: `Difference: ${dollars(Math.abs(billed - right))} ${billed >= right ? 'too much' : 'too little'}.` }),
  ];
}

function fill(i, v) {
  const firm = setup.firms[i];
  const row = rows[i];
  const [name, run, read, invoices] = row.cells;
  row.className = v.status;
  run.textContent = { right: 'Finished', wrong: 'Finished', stopped: 'Stopped', unknown: 'Cannot be checked' }[v.status];
  read.textContent = count(v.stop ? v.stop.records : v.read);
  invoices.textContent = { right: 'All right', wrong: `${count(v.wrongCount)} wrong`, stopped: 'None made', unknown: 'Not judged' }[v.status];
  if (v.status !== 'stopped' && v.status !== 'wrong') return;
  const open = el('button', { type: 'button', className: 'open', textContent: firm.name });
  open.setAttribute('aria-expanded', 'false');
  name.firstChild.replaceWith(open);
  const detail = el('tr', { className: 'proof', hidden: true }, el('td', { colSpan: 4 }));
  row.after(detail);
  open.addEventListener('click', () => {
    if (!detail.cells[0].childNodes.length) detail.cells[0].append(...proof(firm, v));
    detail.hidden = !detail.hidden;
    open.setAttribute('aria-expanded', String(!detail.hidden));
    if (!detail.hidden && firm.name === 'Firm L') tour(2);
  });
}

function fail(message) {
  $('verdict').hidden = false;
  $('verdict').className = 'bad';
  $('verdict').textContent = message;
  $('run').disabled = false;
}

async function run() {
  const mine = ++running;
  $('run').disabled = true;
  $('run').textContent = 'Running…';
  $('verdict').hidden = true;
  $('notes').hidden = true;
  emptyTable();
  $('firms').className = '';
  let tests = '';
  let finished = false;
  try {
    const response = await fetch(`api/run?version=${version}`);
    if (!response.ok) throw new Error();
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let rest = '';
    for (;;) {
      const { value, done } = await reader.read();
      if (mine !== running) return reader.cancel();
      if (done) break;
      const parts = (rest + value).split('\n');
      rest = parts.pop();
      for (const line of parts.map((p) => JSON.parse(p))) {
        if (line.tests) tests = `The change's own tests, 200 time entries at one firm: ${line.tests.passed} of ${line.tests.total} passed.`;
        else if (line.verdict) fill(line.firm, line.verdict);
        else {
          finished = true;
          $('verdict').hidden = false;
          $('verdict').className = line.done.code === 0 ? 'good' : 'bad';
          $('verdict').textContent = line.done.text;
          const portion = version === 'matters' ? ` Largest portion: ${count(line.largest)} of ${count(setup.limit)} records.` : '';
          $('notes').hidden = false;
          $('notes').textContent = `${tests}${portion} Run took ${line.seconds.toFixed(1)} s on this small server.`;
        }
      }
    }
    if (!finished) throw new Error();
  } catch {
    if (mine === running) fail('The run did not finish. Press the button to run it again.');
  }
  if (mine !== running) return;
  $('run').disabled = false;
  $('run').textContent = 'Run it at all 12 firms';
  if (!finished) return;
  $('repairs').hidden = false;
  tour(1);
  if (version === 'entries') tour(3);
  if (version === 'matters') tour(4);
}

function trust() {
  const t = setup.trust;
  const cell = (n, of) => el('td', { className: 'num', textContent: `${n} of ${of}` });
  const row = (name, r) => el('tr', {}, el('th', { textContent: name }), cell(r.letThrough, t.faulty), cell(r.heldUp, t.good));
  const miss = t.misses.map((m) => el('li', { textContent: m.truth
    ? `Let through: portions of ${m.number} matters. At the full ${m.truth.firm}, five very large matters sit side by side and fall into one portion. The counts give only the size of the largest one, so the stand-in spreads the large matters out.`
    : `Held up though good: ${m.kind}, ${m.number}.` }));
  $('trust-body').append(
    el('p', { textContent: `${t.cases} changes of six kinds, made by us, seed ${t.seed}, run on ${t.ranOn}. The truth is a run on the full made-up data of all 12 firms. A small test, not a proof.` }),
    el('div', { className: 'box' }, el('table', {},
      el('thead', {}, el('tr', {}, el('th', { textContent: 'Way of checking' }), el('th', { textContent: 'Faulty changes let through' }), el('th', { textContent: 'Good changes held up' }))),
      el('tbody', {}, row("The change's own tests", t.ownTests), row('This check, on stand-ins', t.check)))),
    el('ul', {}, ...miss));
}

function reset() {
  running++;
  version = 'written';
  step = 1;
  $('run').disabled = false;
  $('run').textContent = 'Run it at all 12 firms';
  $('repairs').hidden = true;
  $('verdict').hidden = true;
  $('notes').hidden = true;
  $('code').open = false;
  $('trust').open = false;
  $('choices').querySelector('input').checked = true;
  emptyTable();
  showCode();
  tour(0);
  window.scrollTo(0, 0);
}

setup = await (await fetch('api/setup')).json();
for (const v of setup.versions) {
  const input = el('input', { type: 'radio', name: 'version', value: v.id, checked: v.id === version });
  input.addEventListener('change', () => { version = v.id; showCode(); run(); });
  $('choices').append(el('label', {}, input, ` ${v.label}`));
}
trust();
$('run').addEventListener('click', run);
$('reset').addEventListener('click', reset);
$('end-tour').addEventListener('click', () => { step = 0; tour(0); });
reset();
