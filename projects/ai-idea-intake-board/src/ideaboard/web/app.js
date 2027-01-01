'use strict';
const $ = id => document.getElementById(id);
const wide = matchMedia('(min-width: 1000px)');
let options, data, open = null, tour = 0, diff = null;
let state = {changes: {}, added: []};

function el(tag, props = {}, ...kids) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids.filter(k => k !== null && k !== false && k !== ''));
  return node;
}
const link = s => s ? el('a', {href: s[1], target: '_blank', rel: 'noopener', textContent: s[0]}) : null;
const list = items => el('ul', {}, ...items.map(i => el('li', {}, ...[].concat(i))));

async function api(path, body) {
  const res = await fetch(path, body && {method: 'POST', headers: {'content-type': 'application/json'},
    body: JSON.stringify(body)});
  if (!res.ok) throw new Error(res.status);
  return res.json();
}

async function load(next = state) {
  try {
    data = await api('api/board', next);
    state = next;
    $('error').hidden = true;
    return true;
  } catch {
    $('error').textContent = 'That did not go through. Nothing changed. Try again.';
    $('error').hidden = false;
    return false;
  } finally {
    if (data) render();
  }
}

const idea = id => data.ideas.find(i => i.id === id);

function banner() {
  const stopped = data.ideas.filter(i => i.decision.stopped);
  if (!stopped.length) {
    $('banner').replaceChildren(el('div', {className: 'clear', textContent: 'No idea is stopped right now.'}));
    return;
  }
  const first = stopped[0];
  const more = stopped.length > 1 ? ` (and ${stopped.length - 1} more on the board)` : '';
  $('banner').replaceChildren(el('div', {className: 'stop'},
    el('div', {},
      el('p', {}, el('b', {textContent: 'Stopped: '}), `${first.name}${more}. ${first.decision.stopped.reason}.`),
      el('p', {className: 'small', textContent: 'That agreement is the contract a vendor signs before it may receive '
        + 'patient data. Allowed instead: sign it, keep the data in-house, or remove names and other identifying details.'})),
    el('button', {type: 'button', id: 'go', textContent: 'Open the stopped idea',
      onclick: () => { show(first.id); tour = 1; render(); }})));
}

function row(i) {
  const d = i.decision;
  const approvers = [...new Set(d.reviews.map(r => r.owner))].join(', ');
  return el('button', {type: 'button', className: 'row' + (diff && diff.id === i.id ? ' moved' : ''),
    ariaExpanded: String(open === i.id), onclick: () => show(open === i.id ? null : i.id)},
    el('span', {className: 'num', textContent: i.place}),
    el('span', {className: 'name', textContent: i.name}),
    el('span', {className: 'chip ' + d.pattern, textContent: d.pattern_name}),
    el('span', {className: 'meta', textContent: `${i.department} · ${d.data_class} · `
      + (d.pattern === 'not_now' ? 'no approval yet' : `to approve: ${approvers}`)}),
    d.stopped && el('span', {className: 'flag bad', textContent: `Stopped: ${d.stopped.reason}.`}),
    i.contradictions.length > 0 && el('span', {className: 'flag',
      textContent: `Check: ${i.contradictions[0].says}`}));
}

function show(id) {
  if (id !== open) tour = 0;
  open = id;
  diff = null;
  render();
  if (id) $('detail').scrollIntoView({block: 'start'});
}

const TOUR = [
  {text: 'This idea is stopped. Under “Where the data goes”, pick “Vendor with a business associate agreement”.',
    label: 'Pick it for me', set: ['vendor', 'covered']},
  {text: 'See “What changed”: how to build it, the approvals and the place in the queue. Now set “Data used” to '
    + '“De-identified patient data”.', label: 'Set it for me', set: ['data', 'deid']},
  {text: 'The requester’s words still mention names, so the idea is marked for a person. The rules decide from the '
    + 'facts you picked; the mark changes nothing by itself.', label: 'Next'},
  {text: 'Try any other idea, add one under “New idea”, or press “Reset sample data”.', label: 'Close the tour'},
];

function tourBox() {
  if (!tour) return null;
  const step = TOUR[tour - 1];
  const press = () => {
    if (step.set) return change(open, ...step.set);
    tour = tour === TOUR.length ? 0 : tour + 1;
    render();
  };
  return el('div', {className: 'tour'},
    el('p', {}, el('b', {textContent: `Step ${tour} of ${TOUR.length}. `}), step.text),
    el('button', {type: 'button', textContent: step.label, onclick: press}));
}

function selects(form, onchange) {
  return el('div', {className: 'fields'}, ...options.fields.map(f => {
    const select = el('select', {name: f.key, onchange: e => onchange && onchange(f.key, e.target.value)},
      ...Object.entries(f.values).map(([value, text]) =>
        el('option', {value, defaultSelected: value === form[f.key],
          textContent: text[0].toUpperCase() + text.slice(1)})));
    return el('label', {}, f.label, select);
  }));
}

async function change(id, key, value) {
  const before = idea(id);
  const next = structuredClone(state);
  const own = next.added.find(a => a.id === id);
  if (own) own.form[key] = value;
  else next.changes[id] = {...next.changes[id], [key]: value};
  diff = null;
  for (const s of document.querySelectorAll('#detail select')) s.disabled = true;
  if (await load(next)) {
    diff = compare(before, idea(id), key);
    const set = tour && TOUR[tour - 1].set;
    if (set && set[0] === key && set[1] === value) tour += 1;
    render();
  }
}

function compare(a, b, key) {
  const lines = [];
  const x = a.decision, y = b.decision;
  const names = d => d.reviews.map(r => r.name);
  const added = y.reviews.filter(r => !names(x).includes(r.name));
  const gone = names(x).filter(n => !names(y).includes(n));
  if (x.stopped && !y.stopped) lines.push('No longer stopped.');
  if (!x.stopped && y.stopped) lines.push(`Now stopped: ${y.stopped.reason}.`);
  if (x.pattern !== y.pattern) lines.push(`How to build it: ${x.pattern_name} → ${y.pattern_name}. Rule: ${y.rule}.`);
  if (x.data_class !== y.data_class) lines.push(`Data class: ${x.data_class} → ${y.data_class}.`);
  if (added.length) lines.push(`Approvals added: ${added.map(r => `${r.name} (${r.because})`).join('; ')}.`);
  if (gone.length) lines.push(`Approvals no longer needed: ${gone.join(', ')}.`);
  if (a.place !== b.place) lines.push(`Place in queue: ${a.place} → ${b.place}. ${b.why_here}`);
  for (const c of b.contradictions) {
    if (!a.contradictions.some(o => o.says === c.says)) lines.push(`Marked for a person: ${c.says}`);
  }
  const label = options.fields.find(f => f.key === key).label;
  if (!lines.length) lines.push('How to build it, data class, reviews and place stay the same.');
  return {id: b.id, label, lines};
}

function record(i) {
  const d = i.decision;
  const owned = e => [e.name, el('span', {className: 'small', textContent: ` · owner: ${e.owner}`})];
  const names = ids => ids.map(n => idea(n).name).join(', ');
  const parts = i.builds.map(b => `Builds: ${b}`).concat(i.reuses.map(b => {
    const block = data.blocks.find(x => x.name === b);
    return `Reuses: ${b}, built by ${names([block.builder])}`;
  }));
  return el('div', {className: 'record'},
    el('h3', {textContent: 'Decision record'}),
    el('p', {}, el('b', {textContent: `${d.pattern_name}`}), `: ${d.meaning}.`),
    el('p', {}, `Rule: ${d.rule}. `, link(d.source)),
    d.simpler && el('p', {textContent: d.simpler}),
    d.stopped && el('div', {}, el('p', {textContent: 'Allowed ways forward:'}), list(d.stopped.allowed)),
    !d.stopped && d.pattern === 'not_now' && el('p', {textContent:
      'First step: write down how the decision is made, or name the written source. Then send it in again.'}),
    el('p', {textContent: `Data class: ${d.data_class}.`}),
    el('p', {textContent: `Place ${i.place} of ${data.ideas.length}. ${i.why_here}`}),
    d.reviews.length > 0 && el('h3', {textContent: 'Approvals needed'}),
    d.reviews.length > 0 && list(d.reviews.map(r => [...owned(r), el('div', {className: 'small'},
      `${r.because}. `, link(r.source))])),
    d.readiness.length > 0 && el('h3', {textContent: 'Before it goes to production'}),
    d.readiness.length > 0 && list(d.readiness.map(owned)),
    parts.length > 0 && el('h3', {textContent: 'Shared parts'}),
    parts.length > 0 && list(parts));
}

function reading(i) {
  if (!i.text) return el('p', {className: 'small', textContent: 'No words were given, so there is nothing to compare.'});
  const how = i.read_by.startsWith('recorded') ? `Read from ${i.read_by}.` : `Read by ${i.read_by}.`;
  return el('div', {},
    el('h3', {textContent: 'What the words say'}),
    el('p', {className: 'small', textContent: `${how} Code checks that each sentence is really in the text. `
      + 'The reading decides nothing.'}),
    ...i.contradictions.map(c => el('p', {className: 'flag'}, el('b', {textContent: 'For a person: '}), c.says,
      el('blockquote', {textContent: c.sentence}))),
    i.contradictions.length === 0 && el('p', {textContent: i.facts.length
      ? 'Nothing in the words contradicts how it was filed.' : 'No fact to compare was found in the words.'}));
}

function detail(i) {
  return [
    tourBox(),
    el('h2', {textContent: i.name}),
    el('p', {className: 'small', textContent: `${i.department}, in the requester’s words:`}),
    i.text ? el('blockquote', {textContent: i.text}) : null,
    el('h3', {textContent: 'The facts. Change one:'}),
    selects(i.form, (k, v) => change(i.id, k, v)),
    diff && diff.id === i.id && el('div', {className: 'changed', role: 'status'},
      el('b', {textContent: `What changed after “${diff.label}”`}), list(diff.lines)),
    record(i),
    reading(i),
    el('button', {type: 'button', className: 'quiet', textContent: 'Close', onclick: () => show(null)}),
  ].filter(Boolean);
}

function render() {
  const main = document.querySelector('main');
  let panel = $('detail') || el('aside', {id: 'detail'});
  panel.remove();
  banner();
  const rows = data.ideas.map(i => el('li', {}, row(i)));
  $('board').replaceChildren(...rows);
  $('orderrule').textContent = 'Queue order: ' + data.order_rule;
  $('blocks').replaceChildren(...data.blocks.map(b => el('li', {},
    el('b', {textContent: b.name}), `: ${b.ideas.length === 1 ? 'one idea' : b.ideas.length + ' ideas'}. `
    + b.ideas.map(n => idea(n).name).join(', ') + '.')));
  const full = state.added.length >= 20;
  $('add').disabled = full;
  $('addwhy').textContent = full ? 'The board takes 20 new ideas. Reset to start over.' : '';
  const chosen = open && idea(open);
  panel.hidden = !chosen;
  main.classList.toggle('open', !!chosen);
  panel.replaceChildren(...(chosen ? detail(chosen) : []));
  if (chosen && !wide.matches) rows[chosen.place - 1].append(panel);
  else main.append(panel);
}

$('newform').addEventListener('submit', async e => {
  e.preventDefault();
  const f = new FormData(e.target);
  const name = f.get('name').trim();
  if (!name) { $('addwhy').textContent = 'Give the idea a short name.'; return; }
  const text = f.get('text').trim();
  const form = Object.fromEntries(options.fields.map(x => [x.key, f.get(x.key)]));
  let seen;
  try { seen = await api('api/read', {text}); } catch { seen = {facts: [], read_by: 'nothing (reading did not work)'}; }
  const id = `new-${state.added.length + 1}`;
  const next = structuredClone(state);
  next.added.push({id, name, department: f.get('department'), text, form, ...seen});
  if (await load(next)) {
    e.target.reset();
    $('newbox').open = false;
    show(id);
  }
});

$('reset').addEventListener('click', async () => {
  open = null; tour = 0; diff = null;
  if (await load({changes: {}, added: []})) {
    $('newform').reset();
    $('newbox').open = false;
    scrollTo(0, 0);
  }
});

wide.addEventListener('change', () => data && render());

(async () => {
  options = await api('api/options');
  $('newform').department.append(...options.departments.map(d => el('option', {textContent: d})));
  const first = Object.fromEntries(options.fields.map(f => [f.key, Object.keys(f.values)[0]]));
  Object.assign(first, {work: '', data: 'business', vendor: 'inside', source: 'none'});
  $('newfields').replaceChildren(selects(first));
  const work = $('newform').elements.work;
  work.required = true;
  work.prepend(el('option', {value: '', textContent: 'Choose one', defaultSelected: true}));
  await load();
})();
