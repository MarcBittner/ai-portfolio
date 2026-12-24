const $ = id => document.getElementById(id);
const saved = JSON.parse(sessionStorage.getItem('desk') || 'null');
const state = { data: null, id: saved?.id ?? 'WI-212', version: 'draft', attached: new Set(saved?.attached ?? ['architecture', 'coding-standards']) };
const remember = () => sessionStorage.setItem('desk', JSON.stringify({ id: state.id, attached: [...state.attached] }));
const visitor = Math.random().toString(36).slice(2, 12);

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

async function api(path, body) {
  const response = await fetch(path, body === undefined ? {} : { method: 'POST', headers: { 'content-type': 'application/json', 'x-visitor-id': visitor }, body: JSON.stringify(body) });
  const json = await response.json();
  if (!response.ok) throw new Error(json.detail || `Request failed (${response.status})`);
  return json;
}

function diff(before, after) {
  const a = before.trimEnd().split('\n'), b = after.trimEnd().split('\n');
  const rename = line => line.replace(/(Fuel|Open|Detention)(Current|Draft|Fixed)/, '$1');
  const same = (i, j) => rename(a[i]) === rename(b[j]);
  const t = Array.from({ length: a.length + 1 }, () => new Array(b.length + 1).fill(0));
  for (let i = a.length - 1; i >= 0; i--)
    for (let j = b.length - 1; j >= 0; j--)
      t[i][j] = same(i, j) ? t[i + 1][j + 1] + 1 : Math.max(t[i + 1][j], t[i][j + 1]);
  const out = [];
  let i = 0, j = 0;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && same(i, j)) { out.push(['', '  ' + rename(b[j])]); i++; j++; }
    else if (i < a.length && (j === b.length || t[i + 1][j] >= t[i][j + 1])) out.push(['del', '- ' + rename(a[i++])]);
    else out.push(['add', '+ ' + rename(b[j++])]);
  }
  return out;
}

const item = () => state.data.items.find(i => i.id === state.id);

function clearResults() {
  for (const id of ['message', 'impact', 'checks', 'findings']) $(id).replaceChildren();
  $('sqlbox').hidden = true;
}

function skillLink() {
  remember();
  $('skill').href = `api/work/${state.id}/skill?files=${[...state.attached].join(',')}`;
}

function render() {
  $('items').replaceChildren(...state.data.items.map(i => {
    const button = el('button', `${i.id} ${i.title}`);
    button.append(el('small', i.status));
    button.setAttribute('aria-pressed', i.id === state.id);
    button.onclick = () => { state.id = i.id; state.version = 'draft'; clearResults(); render(); };
    return button;
  }));
  const current = item();
  $('title').textContent = `${current.id}: ${current.title}`;
  $('request').textContent = `Request: ${current.request}`;
  for (const button of document.querySelectorAll('[data-version]')) button.setAttribute('aria-pressed', button.dataset.version === state.version);
  $('diff').replaceChildren(...diff(current.source.current, current.source[state.version]).map(([kind, line]) => el('span', line || ' ', kind)));
  $('files').replaceChildren(...state.data.files.map(file => {
    const set = el('fieldset');
    const label = el('label'), box = el('input');
    box.type = 'checkbox';
    box.checked = state.attached.has(file.name);
    box.onchange = () => { box.checked ? state.attached.add(file.name) : state.attached.delete(file.name); $('findings').replaceChildren(); skillLink(); };
    label.append(box, ` ${file.name}.md`);
    const list = el('ul');
    list.append(...file.rules.map(rule => el('li', `${rule.id}: ${rule.text}`)));
    set.append(label, list);
    return set;
  }));
  skillLink();
}

async function load() {
  state.data = await api('api/work');
  render();
}

function say(text, className = '') {
  $('message').textContent = text;
  $('message').className = className;
}

async function runChecks() {
  const run = await api(`api/work/${state.id}/checks?version=${state.version}`, {});
  const failed = run.checks.filter(c => !c.passed).length;
  say(failed ? `${failed} of ${run.checks.length} checks fail.` : `All ${run.checks.length} checks pass.`, failed ? 'fail' : 'pass');
  $('impact').textContent = run.impact;
  const head = el('tr');
  head.append(...['Result', 'Rule', 'Check', 'Expected', 'Got'].map(t => el('th', t)));
  $('checks').replaceChildren(head, ...run.checks.map(c => {
    const row = el('tr');
    row.append(el('td', c.passed ? 'Pass' : 'FAIL', c.passed ? 'pass' : 'fail'), el('td', c.ruleId), el('td', c.name), el('td', c.expected), el('td', c.actual));
    return row;
  }));
  $('sqlbox').hidden = !run.sql;
  $('sql').textContent = run.sql ?? '';
}

async function review() {
  $('findings').replaceChildren(el('p', 'Asking the model. This can take up to a minute.', 'hint'));
  const asked = state.id;
  const result = await api(`api/work/${asked}/review`, { files: [...state.attached] });
  if (asked !== state.id) return;
  const unseen = state.data.files.filter(f => !state.attached.has(f.name)).map(f => `${f.name}.md`);
  $('findings').replaceChildren(
    el('p', result.source === 'none' ? result.note : `AI draft reviewed by ${result.source}. ${result.note}`, 'hint'),
    ...result.findings.map(f => {
      const box = el('div', undefined, 'finding');
      box.append(el('strong', f.ruleId), el('div', f.text), el('div', f.backing, 'hint'));
      return box;
    }),
    ...(unseen.length ? [el('p', `The reviewer was not given: ${unseen.join(', ')}.`, 'fail')] : []));
}

const guard = action => async () => { try { await action(); } catch (e) { say(e.message, 'fail'); } };

for (const button of document.querySelectorAll('[data-version]')) button.onclick = () => { state.version = button.dataset.version; clearResults(); render(); };
$('run').onclick = guard(runChecks);
$('review').onclick = guard(review);
$('approve').onclick = guard(async () => {
  const result = await api(`api/work/${state.id}/approve?version=${state.version}`, {});
  state.attached.add('verified-fixes');
  await load();
  say(`${result.status}. A verified fix was added to the knowledge files.`, 'pass');
});
$('back').onclick = guard(async () => {
  const result = await api(`api/work/${state.id}/send-back`, {});
  await load();
  say(result.message);
});
$('reset').onclick = guard(async () => {
  await api('api/reset', {});
  state.version = 'draft';
  state.id = 'WI-212';
  state.attached = new Set(['architecture', 'coding-standards']);
  clearResults();
  await load();
});
load().catch(e => say(e.message, 'fail'));
