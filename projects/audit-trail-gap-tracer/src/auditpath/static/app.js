'use strict';
const $ = (id) => document.getElementById(id);
const MARK = { pass: 'PASS', fail: 'FAIL', unverified: '?' };
let state;
let latest = 0;

function fresh() {
  return { sample: 'leaky', plan: null, applied: [], principal: 'platform-admin', picked: null,
    attacked: false, before: null, result: null };
}

function h(tag, props, ...children) {
  const node = document.createElement(tag);
  Object.assign(node, props || {});
  for (const child of children.flat()) {
    if (child !== null && child !== undefined && child !== false) node.append(child);
  }
  return node;
}

function showError(message) {
  $('error').textContent = message;
  $('error').hidden = !message;
}

async function run(changes) {
  const next = { ...state, ...changes };
  const body = {
    sample: next.sample === 'own' ? 'leaky' : next.sample,
    plan: next.sample === 'own' ? next.plan : null,
    applied: next.applied,
    principal: next.principal,
    required_days: Number($('required').value),
    window_day: Number($('window').value),
    capacity: Number($('capacity').value),
  };
  const ticket = ++latest;
  let response, data;
  try {
    response = await fetch('/api/trace', { method: 'POST', headers: { 'content-type': 'application/json' },
      body: JSON.stringify(body) });
    data = await response.json();
  } catch {
    if (ticket === latest) showError('The server did not answer. Try again.');
    return;
  }
  if (ticket !== latest) return;
  if (!response.ok) {
    showError(data.error || 'The request failed.');
    return;
  }
  showError('');
  state = { ...next, result: data, principal: data.principal };
  render();
}

function render() {
  const r = state.result;
  $('app').hidden = false;
  $('sample').value = state.sample;
  $('principal').replaceChildren(...r.principals.map((p) => h('option', { value: p, textContent: p })));
  $('principal').value = r.principal;

  $('verdict').className = r.verdict.ready ? 'ready' : '';
  $('verdict').replaceChildren(
    h('h2', { textContent: r.verdict.headline }),
    ...r.verdict.lines.map((line) => h('p', { textContent: line })),
    r.verdict.decision ? h('p', { className: 'decision', textContent: r.verdict.decision }) : '',
    r.applied.length ? h('p', { className: 'changed',
      textContent: `${r.applied.length} proposed change(s) applied to the traced plan.` }) : '',
  );
  renderGrid(r);
  renderDetail(r);
  renderMoves(r);
  renderBacklog(r);
  $('questions').replaceChildren(
    h('tr', {}, ['Question', 'Can you answer it?', 'Why'].map((t) => h('th', { textContent: t }))),
    ...r.questions.map((q) => h('tr', {}, h('td', { textContent: q.question }),
      h('td', {}, h('span', { className: `tag ${q.answer === 'yes' ? 'pass' : 'fail'}`, textContent: q.answer })),
      h('td', { textContent: q.why }))),
  );
  if (!$('record').hidden) $('record').value = r.record;
  $('notes').replaceChildren(...r.notes.map((n) => h('li', { textContent: n })));
}

function firstFailure(r) {
  for (const column of ['recorded', 'complete', 'tamper', 'locked', 'retained', 'proof', 'delivered']) {
    const row = r.rows.find((x) => x.cells[column].status !== 'pass' && x.id.startsWith('eks'))
      || r.rows.find((x) => x.cells[column].status !== 'pass');
    if (row) return { row: row.id, column };
  }
  return r.rows.length ? { row: r.rows[0].id, column: 'recorded' } : null;
}

function renderGrid(r) {
  if (!state.picked || !r.rows.some((x) => x.id === state.picked.row)) state.picked = firstFailure(r);
  $('grid').replaceChildren(
    h('tr', {}, h('th', { textContent: 'Audit source and path' }),
      r.columns.map((c) => h('th', { textContent: c.label }))),
    ...r.rows.map((row) => h('tr', {},
      h('td', {}, h('strong', { textContent: row.label }), h('small', { textContent: row.path })),
      r.columns.map((c) => {
        const cell = row.cells[c.id];
        const on = state.picked && state.picked.row === row.id && state.picked.column === c.id;
        const button = h('button', { className: `cell ${cell.status}${on ? ' on' : ''}`,
          textContent: MARK[cell.status], title: cell.why });
        button.setAttribute('aria-label', `${row.label}, ${c.label}: ${cell.status}`);
        button.onclick = () => { state.picked = { row: row.id, column: c.id }; renderGrid(r); renderDetail(r); };
        return h('td', {}, button);
      }))),
  );
}

function renderDetail(r) {
  const row = state.picked && r.rows.find((x) => x.id === state.picked.row);
  if (!row) return $('detail').replaceChildren();
  const column = r.columns.find((c) => c.id === state.picked.column);
  const cell = row.cells[column.id];
  $('detail').replaceChildren(
    h('p', {}, h('span', { className: `tag ${cell.status}`, textContent: MARK[cell.status] }),
      ` ${row.label}, ${column.label.toLowerCase()}: ${cell.why}`),
    h('pre', { textContent: `Evidence: ${cell.evidence}` }),
  );
}

function renderMoves(r) {
  $('attack').textContent = `Try to erase the trail as ${r.principal}`;
  if (!state.attacked) return $('moves').replaceChildren();
  const was = new Set();
  if (state.before) {
    for (const row of state.before) for (const m of row.moves) if (m.allowed) was.add(`${row.id} ${m.action}`);
  }
  const total = r.rows.reduce((n, row) => n + row.moves.length, 0);
  const open = r.rows.reduce((n, row) => n + row.moves.filter((m) => m.allowed).length, 0);
  $('moves').replaceChildren(
    h('p', { className: 'decision', textContent:
      `${open} of ${total} moves succeed. Shared pipeline steps are listed under each path that uses them.` }),
    ...r.rows.map((row) => h('div', { className: 'movegroup' }, h('h3', { textContent: row.label }),
      h('ul', {}, row.moves.map((m) => {
        const status = m.allowed ? 'fail' : m.unverified ? 'unverified' : 'pass';
        const stopped = !m.allowed && was.has(`${row.id} ${m.action}`);
        return h('li', {},
          h('span', {}, h('span', { className: `tag ${status}`,
            textContent: m.allowed ? 'ALLOWED' : m.unverified ? 'UNKNOWN' : 'REFUSED' })),
          h('span', {}, h('code', { textContent: m.action }), ` ${m.effect}`,
            stopped ? h('span', { className: 'changed', textContent: ' (was allowed)' }) : '',
            h('small', { textContent: m.why })));
      })))),
  );
}

function apply(ids) {
  // Keep the attack as it stood before the first change, to show what it closed.
  const before = state.applied.length ? state.before : state.result.rows;
  run({ applied: ids, before: ids.length ? before : null });
}

function renderBacklog(r) {
  const labels = Object.fromEntries(r.rows.map((x) => [x.id, x.label]));
  const columns = Object.fromEntries(r.columns.map((c) => [c.id, c.label]));
  const titles = Object.fromEntries(r.backlog.map((i) => [i.id, i.title]));
  const on = new Set(r.applied);
  $('backlog').replaceChildren(
    h('tr', {}, ['Sprint', 'Change', 'Days', 'If it waits', ''].map((t) => h('th', { textContent: t }))),
    ...r.backlog.map((item) => {
      const missing = item.needs.filter((d) => !on.has(d));
      const closes = item.closes.map((c) => `${labels[c.row] || c.row}: ${columns[c.column]}`);
      const toggle = h('button', { className: on.has(item.id) ? 'quiet' : '',
        textContent: on.has(item.id) ? 'Undo' : 'Apply', disabled: !on.has(item.id) && missing.length > 0 });
      toggle.onclick = () => {
        if (!on.has(item.id)) return apply([...state.applied, item.id]);
        const drop = new Set([item.id]);
        for (const other of r.backlog) if (other.needs.some((d) => drop.has(d))) drop.add(other.id);
        apply(state.applied.filter((id) => !drop.has(id)));
      };
      return h('tr', { className: on.has(item.id) ? 'done' : '' },
        h('td', { textContent: item.sprint }),
        h('td', {}, h('strong', { textContent: item.title }),
          missing.length ? h('div', { className: 'hint', textContent: `After: ${missing.map((d) => titles[d]).join('; ')}` }) : '',
          h('details', {}, h('summary', { textContent: 'Terraform, trade-off, what it closes' }),
            h('p', { textContent: item.tradeoff }),
            h('pre', { textContent: item.terraform }),
            h('p', { className: 'hint', textContent: [
              closes.length ? `Turns to pass: ${closes.join('; ')}.` : 'Turns no cell to pass on its own.',
              item.moves_removed ? `Takes ${item.moves_removed} kind(s) of attack move away.` : '',
            ].join(' ') }))),
        h('td', { textContent: item.days }),
        h('td', { textContent: item.cost_of_waiting }),
        h('td', {}, toggle));
    }),
  );
  if (!r.backlog.length) $('backlog').append(h('tr', {}, h('td', { colSpan: 5, textContent: 'Nothing to change.' })));
  const first = r.backlog.filter((i) => i.sprint === 1 && !on.has(i.id));
  $('sprint').disabled = !first.length;
  $('all').disabled = r.backlog.every((i) => on.has(i.id));
  $('undo').disabled = !on.size;
}

function restart(changes) {
  run({ applied: [], before: null, picked: null, ...changes });
}

$('attack').onclick = () => { state.attacked = true; renderMoves(state.result); };
$('sprint').onclick = () => apply([...new Set([...state.applied,
  ...state.result.backlog.filter((i) => i.sprint === 1).map((i) => i.id)])]);
$('all').onclick = () => apply(state.result.backlog.map((i) => i.id));
$('undo').onclick = () => apply([]);
$('write').onclick = () => {
  $('record').hidden = false;
  $('download').hidden = false;
  $('record').value = state.result.record;
};
$('download').onclick = () => {
  const url = URL.createObjectURL(new Blob([state.result.record], { type: 'text/markdown' }));
  h('a', { href: url, download: 'audit-logging-decision.md' }).click();
  URL.revokeObjectURL(url);
};
$('sample').onchange = () => {
  if ($('sample').value !== 'own') return restart({ sample: $('sample').value, plan: null });
  $('own').open = true;
  if (state.plan) restart({ sample: 'own' });
};
$('principal').onchange = () => run({ principal: $('principal').value, before: null });
for (const id of ['required', 'window', 'capacity']) $(id).onchange = () => run({ before: null });
$('file').onchange = async () => {
  const file = $('file').files[0];
  if (!file) return;
  if (file.size > 2_000_000) return showError('The plan is larger than 2 MB.');
  $('paste').value = await file.text();
};
$('trace-own').onclick = () => {
  let plan;
  try {
    plan = JSON.parse($('paste').value);
  } catch {
    return showError('That is not valid JSON. Paste the output of: terraform show -json <planfile>');
  }
  if (!plan || typeof plan !== 'object' || Array.isArray(plan)) return showError('That is not a plan.');
  restart({ sample: 'own', plan });
};
$('reset').onclick = () => {
  state = fresh();
  $('required').value = 2190;
  $('window').value = 74;
  $('capacity').value = 8;
  $('paste').value = '';
  $('file').value = '';
  $('record').hidden = true;
  $('download').hidden = true;
  $('own').open = false;
  run({});
};

state = fresh();
run({});
