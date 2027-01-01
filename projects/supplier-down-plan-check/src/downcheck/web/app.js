const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const h = (v) => (v === null ? 'not known' : `${v} h`);
let choice = {}; // what this visitor has chosen; the server keeps nothing

async function post(body) {
  const response = await fetch('/api/run', {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || 'The server did not answer. Try again.');
  return data;
}

function complain(id, text) {
  $(id).textContent = text || '';
  $(id).hidden = !text;
}

async function apply(next, errorBox = 'error') {
  complain('error');
  complain('refused');
  try {
    const data = await post(next);
    choice = next;
    show(data);
    return true;
  } catch (error) {
    complain(errorBox, error.message);
    return false;
  }
}

function proofList(proof) {
  const box = el('div');
  for (const p of proof) {
    const where = p.line ? `${p.owner}: ${p.paper}, line ${p.line}` : `${p.owner}: ${p.paper}`;
    box.append(el('div', p.note ? `${where}. ${p.note}.` : where, 'quiet'));
    if (p.text) box.append(el('blockquote', p.text));
  }
  return box;
}

function showServices(data) {
  const table = $('services');
  table.replaceChildren();
  const head = table.insertRow();
  const titles = ['Bank service', 'Stops after', 'Customers can be without it', 'Plan says back in', 'Last test took', 'Result'];
  for (const t of titles) {
    head.append(el('th', t));
  }
  for (const s of data.services) {
    const row = table.insertRow();
    const name = el('button', s.name, 'link');
    name.type = 'button';
    name.setAttribute('aria-expanded', 'false');
    row.insertCell().append(name);
    for (const v of [h(s.stops), h(s.limit), h(s.plan), h(s.tested)]) row.insertCell().textContent = v;
    const result = s.without === null ? 'Not known' : s.ok ? 'Within limit' : `Without it ${h(s.without)}: too long`;
    row.insertCell().append(el('span', result, s.ok ? 'good' : 'bad'));
    [...row.cells].forEach((c, i) => { c.dataset.label = titles[i]; });
    const more = table.insertRow();
    more.className = 'proof';
    more.hidden = s.name !== data.at;
    name.setAttribute('aria-expanded', String(!more.hidden));
    const cell = more.insertCell();
    cell.colSpan = 6;
    for (const note of s.notes) cell.append(el('div', note, 'bad'));
    cell.append(proofList(s.proof));
    name.onclick = () => {
      more.hidden = !more.hidden;
      name.setAttribute('aria-expanded', String(!more.hidden));
    };
  }
}

function showReport(r) {
  const box = $('report');
  box.replaceChildren(el('h2', 'One-page report to the Chief Risk Officer'), el('p', `${r.title}. Written by the ${r.by}.`));
  const add = (title, node) => box.append(el('h3', title), node);
  const list = (items) => {
    const ul = el('ul');
    for (const i of items) ul.append(el('li', i));
    return ul;
  };
  add('Result', el('p', r.result));
  add('Services that stop, in order', list(r.stops));
  add('Supervisor', el('p', r.clock));
  add(`Decision: ${r.decision}`, list(r.changed));
  const open = el('div', undefined, 'scroll');
  const table = el('table');
  const head = table.insertRow();
  head.append(el('th', 'Still open'), el('th', 'Who owns it'));
  for (const o of r.open) {
    const row = table.insertRow();
    row.insertCell().textContent = o.item;
    row.insertCell().textContent = o.owner;
    row.cells[1].dataset.label = 'Owner';
  }
  open.append(table);
  box.append(open);
}

function show(data) {
  $('answer').hidden = false;
  const verdict = $('verdict');
  verdict.className = data.holds ? 'holds' : 'fails';
  verdict.replaceChildren(
    el('strong', data.holds ? 'The plan holds.' : `The plan does not hold, at ${data.at}.`), el('span', data.why));

  const shared = $('shared');
  shared.hidden = !data.also.length;
  shared.replaceChildren();
  for (const a of data.also) {
    shared.append(
      el('h2', `${a.name} is counted as failing too`),
      el('p', `Both firms list ${a.firm} as their data centre. Why ${data.supplier} failed is not known, so the plan must stand if the shared site is the cause.`),
      proofList(a.proof));
  }
  showServices(data);
  $('unchecked').textContent = data.unchecked.length
    ? `Not checked for a shared data centre, so not known: ${data.unchecked.join('; ')}.` : '';

  $('nothing').hidden = !data.holds;
  $('decision').hidden = data.holds;
  const select = $('candidate');
  const previous = select.value;
  select.replaceChildren(...data.candidates.map((c) => new Option(c, c)));
  if (data.candidates.includes(previous)) select.value = previous;
  const second = document.querySelector('input[value="second"]');
  second.disabled = !data.candidates.length;
  second.parentElement.lastChild.textContent = data.candidates.length
    ? ' Prepare a second supplier' : ' Prepare a second supplier (none is listed for this job)';

  $('deadline').textContent = data.clock.text;
  $('deadline').className = data.clock.deadline ? 'bad' : '';
  showReport(data.report);
  $('papers').replaceChildren(...Object.entries(data.papers).flatMap(([owner, files]) => files.map((f) => {
    const details = el('details');
    details.append(el('summary', `${owner}: ${f.file}`), el('pre', f.lines.map((l, i) => `${i + 1}  ${l}`).join('\n')));
    return details;
  })));
}

function fields() {
  const kind = new FormData($('decision')).get('kind');
  for (const node of document.querySelectorAll('.field')) {
    node.hidden = !kind || !node.dataset.for.split(' ').includes(kind);
  }
}

function reset() {
  choice = {};
  for (const form of document.forms) form.reset();
  fields();
  $('answer').hidden = true;
  complain('error');
  complain('refused');
  endTour();
  window.scrollTo(0, 0);
}

$('ask').onsubmit = (event) => {
  event.preventDefault();
  endTour();
  $('decision').reset();
  $('determine').reset();
  fields();
  apply({ supplier: $('supplier').value });
};
$('decision').onchange = fields;
$('decision').onsubmit = (event) => {
  event.preventDefault();
  const kind = new FormData($('decision')).get('kind');
  if (!kind) return complain('refused', 'Choose one of the three decisions.');
  const decision = { kind };
  if (kind === 'second') decision.candidate = $('candidate').value;
  else decision.until = $('until').value;
  if (kind === 'accept') decision.reason = $('reason').value;
  apply({ ...choice, decision }, 'refused').then((ok) => ok && $('report').scrollIntoView({ behavior: 'smooth' }));
};
$('determine').onsubmit = (event) => {
  event.preventDefault();
  const answer = new FormData($('determine')).get('determined');
  apply({ ...choice, determined: answer === 'yes' ? { answer, at: $('at').value } : { answer } });
};
$('reset').onclick = reset;

const steps = [
  { at: 'verdict', text: 'Step 1 of 4. Card processing has failed. The supplier promised 4 hours, but its own test took 11.', next: 'Next' },
  { at: 'shared', text: 'Step 2 of 4. The cash machine firm sits in the same data centre. Their own lists say so.', next: 'Next' },
  { at: 'decide', text: 'Step 3 of 4. Pick "Prepare a second supplier", keep Vantry Payments, and press "Put it in the report". See why it is refused.', next: 'Next' },
  { at: 'report', text: 'Step 4 of 4. The report says what changed, what is still open and who owns it.', next: 'Close the tour' },
];
let step = -1;

function endTour() {
  step = -1;
  $('tour').hidden = true;
  document.querySelector('.lit')?.classList.remove('lit');
}

function showStep() {
  document.querySelector('.lit')?.classList.remove('lit');
  const { at, text, next } = steps[step];
  $('tour').hidden = false;
  $('tour-text').textContent = text;
  $('tour-next').textContent = next;
  $(at).classList.add('lit');
  $(at).scrollIntoView({ behavior: 'smooth', block: 'start' });
}

$('tour-start').onclick = async (event) => {
  event.preventDefault();
  reset();
  $('supplier').value = 'Tallis Card Services';
  if (await apply({ supplier: 'Tallis Card Services' })) {
    step = 0;
    showStep();
  }
};
$('tour-next').onclick = () => {
  step += 1;
  if (step >= steps.length) return endTour();
  showStep();
};

fields();
fetch('/api/start').then((r) => r.json()).then((data) => {
  $('supplier').replaceChildren(...data.suppliers.map((s) => new Option(`${s.job[0].toUpperCase()}${s.job.slice(1)}: ${s.name}`, s.name)));
  $('supplier').value = 'Tallis Card Services';
  for (const option of $('supplier').options) option.defaultSelected = option.value === 'Tallis Card Services';
  $('cases').textContent = `Check of the rules: ${data.cases.passed} of ${data.cases.total} cases, with answers written beforehand, give that answer. Tonight is ${data.tonight} (a made-up date).`;
}).catch(() => complain('error', 'The page could not load its list of firms. Reload it.'));
