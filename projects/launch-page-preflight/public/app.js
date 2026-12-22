const $ = (id) => document.getElementById(id);
let data;
let current = 'launch';

const el = (tag, props = {}, ...kids) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids.filter((k) => k !== null && k !== undefined));
  return node;
};
const page = () => data.pages.find((p) => p.id === current);
const say = (text) => ($('message').textContent = text);

async function post(url, payload = {}) {
  const res = await fetch(url, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(payload) });
  const json = await res.json();
  if (!res.ok) throw new Error(json.error);
  return json;
}

async function load() {
  data = await (await fetch('/api/pages')).json();
  draw();
}

async function edit(target, value) {
  try {
    await post(`/api/pages/${current}/edit`, { target, value });
    $('receipt').hidden = true;
    say('');
  } catch (e) {
    say(e.message);
  }
  await load();
}

async function showFix(check, cell) {
  const fix = await post(`/api/pages/${current}/suggest`, { check: check.id });
  const apply = el('button', { textContent: 'Apply fix', onclick: () => edit(fix.target, fix.after) });
  cell.querySelector('.fix')?.remove();
  cell.append(el('div', { className: 'fix' },
    el('div', { textContent: `Before: ${fix.before || '(empty)'}` }),
    el('div', { textContent: `After: ${fix.after}` }),
    el('small', { textContent: fix.source === 'model' ? 'Drafted by a language model. Review before applying.' : 'Drafted by a rule. Review before applying.' }),
    apply));
}

function row(check) {
  const cell = el('td', {}, el('div', { className: check.ok ? 'pass' : 'fail', textContent: check.ok ? 'Pass' : 'Fail' }), el('small', { textContent: check.detail }));
  if (check.fix) cell.append(el('button', { className: 'ghost', textContent: 'Suggest fix', onclick: () => showFix(check, cell) }));
  return el('tr', {}, el('td', {}, el('div', { textContent: check.label }), el('small', { textContent: check.area })), cell);
}

function input(label, target, value) {
  return el('label', {}, label, el('input', { value, onchange: (e) => edit(target, e.target.value) }));
}

function choice(label, target, value, options) {
  const select = el('select', { onchange: (e) => edit(target, e.target.value) }, ...options.map(([v, t]) => el('option', { value: v, textContent: t })));
  select.value = value;
  return el('label', {}, label, select);
}

function editor(p) {
  const box = (title, ...kids) => el('fieldset', {}, el('legend', { textContent: title }), ...kids);
  const forms = { hero: 'Hero', code: 'Code sample', cta: 'Button', form: 'Lead form' };
  const sets = [box('Search metadata', input('Page title', 'title', p.title), input('Meta description', 'description', p.description))];
  for (const c of p.components) {
    const kids = [];
    if (c.type === 'hero') kids.push(input('Headline', `${c.id}.heading`, c.heading), input('Intro text', `${c.id}.text`, c.text), input('Image alt text', `${c.id}.alt`, c.alt));
    if (c.type === 'code') kids.push(input('Heading', `${c.id}.heading`, c.heading), input('Command', `${c.id}.code`, c.code));
    if (c.type === 'cta') {
      kids.push(input('Button label', `${c.id}.label`, c.label), input('Link', `${c.id}.href`, c.href),
        choice('Button style', `${c.id}.style`, c.style, Object.entries(data.buttonStyles).map(([k, s]) => [k, s.label])),
        input('Analytics event', `${c.id}.event`, c.event));
    }
    if (c.type === 'form') {
      kids.push(input('Heading', `${c.id}.heading`, c.heading), input('Analytics event', `${c.id}.event`, c.event),
        ...c.fields.map((f) => choice(`CRM field for "${f.label}"`, `${c.id}.${f.name}.crm`, f.crm, [['', 'Not mapped'], ...data.crmFields.map((x) => [x, x])])));
    }
    sets.push(box(forms[c.type], ...kids));
  }
  $('editor').replaceChildren(...sets);
}

function draw() {
  const p = page();
  $('page').replaceChildren(...data.pages.map((x) => el('option', { value: x.id, textContent: x.name })));
  $('page').value = current;
  const ready = !p.blockers;
  $('status').textContent = p.published ? 'Published' : ready ? (p.testedOk ? 'Ready to publish' : 'Checks pass, lead not tested') : `${p.blockers} blockers`;
  $('status').className = `pill${ready && (p.testedOk || p.published) ? ' ready' : ''}`;
  $('live').hidden = !p.published;
  $('live').href = `/p/${p.id}`;
  $('checks').replaceChildren(...[...p.checks].sort((a, b) => a.ok - b.ok).map(row));
  $('preview').srcdoc = p.html;
  editor(p);
}

function receipt(r) {
  const table = el('table', {}, el('tbody', {},
    ...Object.entries(r.sent).map(([k, v]) => el('tr', {}, el('td', { textContent: k }), el('td', { textContent: v }))),
    ...r.dropped.map((d) => el('tr', {}, el('td', { textContent: d.field }), el('td', { className: 'fail', textContent: `Dropped: "${d.value}" never reached the CRM` })))));
  $('receipt').replaceChildren(
    el('h2', { textContent: 'Test lead receipt' }),
    el('p', { className: r.ok ? 'pass' : 'fail', textContent: r.ok ? 'Every field arrived and the conversion was tracked.' : r.error || 'This lead did not arrive complete.' }),
    el('div', { className: 'scroll' }, table),
    el('p', { textContent: r.events.length ? `Analytics event fired: ${r.events[0].name}` : 'No analytics event fired.' }));
  $('receipt').hidden = false;
}

$('page').onchange = (e) => { current = e.target.value; $('receipt').hidden = true; say(''); draw(); };
$('reset').onclick = async () => { await post('/api/reset'); current = 'launch'; $('receipt').hidden = true; say('Sample data reset.'); await load(); };
$('test').onclick = async () => { say(''); receipt(await post(`/api/pages/${current}/test-lead`)); await load(); };
$('publish').onclick = async () => {
  try { await post(`/api/pages/${current}/publish`); say('Published.'); } catch (e) { say(e.message); }
  await load();
};
$('widths').onclick = (e) => {
  const w = e.target.dataset.w;
  if (!w) return;
  $('preview').style.width = w.endsWith('%') ? w : `${w}px`;
  for (const b of $('widths').children) b.classList.toggle('on', b === e.target);
};
load();
