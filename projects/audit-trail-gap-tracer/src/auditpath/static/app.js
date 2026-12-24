'use strict';
const $ = (id) => document.getElementById(id);
const MARK = { pass: 'PASS', fail: 'FAIL', unverified: '?' };
let state;   // what the screen shows
let wanted;  // the last thing asked for, so that a second click builds on the first
let view;    // what is open on the screen; never sent
let latest = 0;

function fresh() {
  return { sample: 'leaky', plan: null, applied: [], principal: 'platform-admin', before: null, result: null };
}

function freshView() {
  return { picked: null, attacked: false, open: null, details: new Set() };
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

function fail(message) {
  wanted = state;
  if (state.result) {
    $('sample').value = state.sample;
    $('principal').value = state.principal;
  }
  if (!state.result) $('verdict').replaceChildren(h('p', { textContent: 'No plan is traced yet.' }));
  showError(`${message} ${state.result ? 'The result below is still the last one that worked.'
    : 'Press Reset sample data to try again.'}`);
  $('error').scrollIntoView({ block: 'center' });
}

function number(id) {
  return $(id).value === '' ? null : Number($(id).value);
}

async function run(changes) {
  const next = wanted = { ...wanted, ...changes };
  const body = {
    sample: next.sample === 'own' ? 'leaky' : next.sample,
    plan: next.sample === 'own' ? next.plan : null,
    applied: next.applied,
    principal: next.principal,
    required_days: number('required'),
    window_day: number('window'),
    capacity: number('capacity'),
  };
  const ticket = ++latest;
  let response, data;
  try {
    response = await fetch('/api/trace', { method: 'POST', headers: { 'content-type': 'application/json' },
      body: JSON.stringify(body), signal: AbortSignal.timeout(30000) });
    data = await response.json();
  } catch {
    if (ticket === latest) fail('The server did not answer.');
    return;
  }
  if (ticket !== latest) return;
  if (!response.ok) {
    fail(data.error || 'The request failed.');
    return;
  }
  showError('');
  state = wanted = { ...next, result: data, principal: data.principal };
  render();
}

function changes(n) {
  return `${n} proposed ${n === 1 ? 'change' : 'changes'}`;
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
      textContent: `${changes(r.applied.length)} applied to the traced plan.` }) : '',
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
  $('noted').hidden = !r.notes.length;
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

function labelled(label, ...children) {
  const cell = h('td', {}, ...children);
  cell.dataset.label = label;
  return cell;
}

function renderGrid(r) {
  if (!view.picked || !r.rows.some((x) => x.id === view.picked.row)) view.picked = firstFailure(r);
  $('grid').replaceChildren(
    h('tr', {}, h('th', { textContent: 'Audit source and path' }),
      r.columns.map((c) => h('th', { textContent: c.label }))),
    ...r.rows.map((row) => h('tr', {},
      h('td', {}, h('strong', { textContent: row.label }), h('small', { textContent: row.path })),
      r.columns.map((c) => {
        const cell = row.cells[c.id];
        const on = view.picked && view.picked.row === row.id && view.picked.column === c.id;
        const button = h('button', { className: `cell ${cell.status}${on ? ' on' : ''}`,
          textContent: MARK[cell.status], title: cell.why });
        button.setAttribute('aria-label', `${row.label}, ${c.label}: ${cell.status}`);
        button.onclick = () => { view.picked = { row: row.id, column: c.id }; renderGrid(r); renderDetail(r); };
        return labelled(c.label, button);
      }))),
  );
}

function renderDetail(r) {
  const row = view.picked && r.rows.find((x) => x.id === view.picked.row);
  if (!row) return $('detail').replaceChildren();
  const column = r.columns.find((c) => c.id === view.picked.column);
  const cell = row.cells[column.id];
  $('detail').replaceChildren(
    h('p', {}, h('span', { className: `tag ${cell.status}`, textContent: MARK[cell.status] }),
      ` ${row.label}, ${column.label.toLowerCase()}: ${cell.why}`),
    h('pre', { textContent: `Evidence to collect:\n${cell.evidence}` }),
  );
}

function count(r) {
  const moves = r.rows.flatMap((row) => row.moves);
  return { open: moves.filter((m) => m.allowed).length, total: moves.length };
}

function renderMoves(r) {
  $('attack').textContent = `Try to erase the trail as ${r.principal}`;
  if (!view.attacked) return $('moves').replaceChildren();
  // With a lock the same deletion needs another call, so compare without that part of the name.
  const same = (row, m) => `${row.id} ${m.action.split(' + ')[0].replace('ObjectVersion', 'Object')}`;
  const was = new Set((state.before || []).flatMap((row) =>
    row.moves.filter((m) => m.allowed).map((m) => same(row, m))));
  const { open, total } = count(r);
  if (!view.open) view.open = new Set(r.rows.slice(0, 1).map((row) => row.id));
  $('moves').replaceChildren(
    h('p', { className: 'decision', textContent:
      `${open} of ${total} moves succeed. A call that hits two paths is counted under both.` }),
    ...r.rows.map((row) => h('details', { className: 'movegroup', open: view.open.has(row.id),
      ontoggle: (e) => (e.target.open ? view.open.add(row.id) : view.open.delete(row.id)) },
      h('summary', { textContent: `${row.label}: ${row.moves.filter((m) => m.allowed).length} of ${
        row.moves.length} succeed` }),
      h('ul', {}, row.moves.map((m) => {
        const status = m.allowed ? 'fail' : m.unverified ? 'unverified' : 'pass';
        const stopped = !m.allowed && was.has(same(row, m));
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
  const before = wanted.applied.length ? wanted.before : state.result.rows;
  run({ applied: ids, before: ids.length ? before : null });
}

function renderBacklog(r) {
  const labels = Object.fromEntries(r.rows.map((x) => [x.id, x.label]));
  const columns = Object.fromEntries(r.columns.map((c) => [c.id, c.label]));
  const titles = Object.fromEntries(r.backlog.map((i) => [i.id, i.title]));
  const on = new Set(r.applied);
  const { open, total } = count(r);
  $('progress').textContent = `${r.verdict.headline} ${open} of ${total} attack moves succeed.`;
  $('backlog').replaceChildren(
    h('tr', {}, ['Sprint', 'Change', 'Engineer-days', 'If it waits', ''].map((t) => h('th', { textContent: t }))),
    ...r.backlog.map((item) => {
      const missing = item.needs.filter((d) => !on.has(d));
      const closes = item.closes.map((c) => `${labels[c.row] || c.row}: ${columns[c.column]}`);
      const toggle = h('button', { className: on.has(item.id) ? 'quiet' : '',
        textContent: on.has(item.id) ? 'Undo' : 'Apply', disabled: !on.has(item.id) && missing.length > 0 });
      toggle.onclick = () => {
        if (!on.has(item.id)) return apply([...new Set([...wanted.applied, item.id])]);
        const drop = new Set([item.id]);
        for (const other of r.backlog) if (other.needs.some((d) => drop.has(d))) drop.add(other.id);
        apply(wanted.applied.filter((id) => !drop.has(id)));
      };
      return h('tr', { className: on.has(item.id) ? 'done' : '' },
        labelled('Sprint', String(item.sprint)),
        h('td', {}, h('strong', { textContent: item.title }),
          missing.length ? h('div', { className: 'hint', textContent: `After: ${missing.map((d) => titles[d]).join('; ')}` }) : '',
          h('details', { open: view.details.has(item.id),
            ontoggle: (e) => (e.target.open ? view.details.add(item.id) : view.details.delete(item.id)) },
          h('summary', { textContent: 'Terraform, trade-off, what it closes' }),
            h('p', { textContent: item.tradeoff }),
            h('pre', { textContent: item.terraform }),
            h('p', { className: 'hint', textContent: [
              closes.length ? `Turns to pass: ${closes.join('; ')}.` : 'Turns no cell to pass on its own.',
              item.moves_removed ? `API calls it takes from the attacker: ${item.moves_removed}.` : '',
            ].join(' ') }))),
        labelled('Engineer-days', String(item.days)),
        labelled('If it waits', item.cost_of_waiting),
        h('td', {}, toggle));
    }),
  );
  if (!r.backlog.length) $('backlog').append(h('tr', {}, h('td', { colSpan: 5, textContent: 'This tool has no change to propose for this plan.' })));
  const first = r.backlog.filter((i) => i.sprint === 1 && !on.has(i.id));
  $('sprint').disabled = !first.length;
  $('all').disabled = r.backlog.every((i) => on.has(i.id));
  $('undo').disabled = !on.size;
}

function restart(changes) {
  view = { ...freshView(), attacked: view.attacked };
  run({ applied: [], before: null, ...changes });
}

$('attack').onclick = () => { view.attacked = true; renderMoves(state.result); };
$('sprint').onclick = () => apply([...new Set([...wanted.applied,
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
  // Nothing to trace yet: keep showing the sample's name above the sample's result.
  $('sample').value = state.sample;
  $('own').open = true;
  $('paste').focus();
};
$('principal').onchange = () => run({ principal: $('principal').value, before: null });
for (const id of ['required', 'window', 'capacity']) $(id).onchange = () => run({ before: null });
$('file').onchange = async () => {
  const file = $('file').files[0];
  if (!file) return;
  if (file.size > 2_000_000) return fail('The plan is larger than 2 MB. Trace the audit logging stack on its own.');
  $('paste').value = await file.text();
};
$('trace-own').onclick = () => {
  let plan;
  if ($('paste').value.length > 1_900_000) {
    return fail('The plan is larger than 2 MB. Trace the audit logging stack on its own.');
  }
  try {
    plan = JSON.parse($('paste').value);
  } catch {
    return fail('That is not valid JSON. Paste the output of: terraform show -json <planfile>.');
  }
  if (!plan || typeof plan !== 'object' || Array.isArray(plan)) return fail('That is not a plan. Paste the output of: terraform show -json <planfile>.');
  restart({ sample: 'own', plan });
};
$('reset').onclick = () => {
  state = wanted = fresh();
  view = freshView();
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

state = wanted = fresh();
view = freshView();
// A reload keeps typed form values in some browsers; the page starts from the sample.
for (const id of ['required', 'window', 'capacity']) $(id).value = $(id).defaultValue;
run({});
