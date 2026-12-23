const $ = (s) => document.querySelector(s);
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const row = (cells) => {
  const tr = el('tr');
  cells.forEach((c) => {
    const td = el('td');
    td.append(...[c].flat());
    tr.append(td);
  });
  return tr;
};
const session = crypto.randomUUID?.() ?? String(Math.random());
const post = async (path, body = {}) => {
  const res = await fetch(path, { method: 'POST', body: JSON.stringify({ session, user: $('#user').value, identityDown: $('#down').checked, ...body }) });
  if (!res.ok) throw new Error(`The server answered ${res.status}.`);
  return res.json();
};

const meta = await (await fetch('/api/meta')).json();
const nameOf = (list, id) => list.find((x) => x.sys_id === id)?.name ?? id;
const form = $('#form');
const field = (name) => form.querySelector(`[data-field="${name}"]`);
const clientErrors = [];

function say(messages, good) {
  $('#messages').replaceChildren(...messages.map((m) => el('p', m, good ? 'good' : '')));
}

const g_form = {
  getValue: (n) => form.elements[n].value,
  setValue: (n, v) => { form.elements[n].value = v; },
  setVisible: (n, v) => { field(n).hidden = !v; },
  setMandatory: (n, v) => { form.elements[n].required = v; },
  showFieldMsg(n, text) {
    this.hideFieldMsg(n);
    field(n).append(el('span', text, 'field-msg'));
  },
  hideFieldMsg: (n) => field(n).querySelector('.field-msg')?.remove(),
  addErrorMessage: (m) => clientErrors.push(m),
};
const clientScript = (path, name) =>
  new Function('g_form', `${meta.scripts.find((s) => s.path === path).code}\nreturn ${name};`)(g_form);
const onChange = clientScript('client_scripts/on_change_level.js', 'onChange');
const onSubmit = clientScript('client_scripts/on_submit_dates.js', 'onSubmit');

function render(view) {
  $('#release').value = view.release;
  const me = $('#user').value;
  say(view.messages, false);
  if (view.result?.ok) say([view.result.number ? `${view.result.number} submitted.` : 'Saved.'], true);
  if (view.trace.length) $('#trace').replaceChildren(...view.trace.map((t) => el('li', t)));

  $('#requests').replaceChildren(...view.requests.map((r) => {
    const approvals = r.approvals.map((a) => el('div', `${a.sequence}. ${nameOf(meta.users, a.approver)}: ${a.state.replaceAll('_', ' ')}`));
    const actions = [];
    const open = r.approvals.find((a) => a.state === 'requested');
    const button = (label, path, body) => {
      const b = el('button', label);
      b.onclick = () => post(path, body).then(render);
      actions.push(b);
    };
    if (open && r.state === 'awaiting_approval') {
      button('Approve', '/api/decide', { approval: open.sys_id, decision: 'approved' });
      button('Reject', '/api/decide', { approval: open.sys_id, decision: 'rejected' });
    }
    if (r.state === 'fulfilment_failed') button('Retry provisioning', '/api/retry', { request: r.sys_id });
    return row([r.number, nameOf(meta.users, r.requested_for), nameOf(meta.systems, r.system), r.access_level, r.state.replaceAll('_', ' '), approvals, actions]);
  }));
  if (!view.requests.length) $('#requests').append(row([`None visible to ${nameOf(meta.users, me)}.`, '', '', '', '', '', '']));

  const records = [
    ...view.calls.map((c) => ['Call to identity service', c.correlation_id, `Answered ${c.status}`]),
    ...view.grants.map((g) => ['Access granted', g.correlation_id, `${nameOf(meta.users, g.user)}, ${nameOf(meta.systems, g.system)}, until ${g.end_date}`]),
    ...view.incidents.map((i) => ['Incident', i.correlation_id, `${i.short_description} (${i.assignment_group})`]),
  ];
  $('#integration').replaceChildren(...(records.length ? records : [['Nothing yet', '', '']]).map(row));
}

document.querySelectorAll('nav button').forEach((b) => {
  b.onclick = () => {
    document.querySelectorAll('nav button').forEach((x) => x.classList.toggle('on', x === b));
    document.querySelectorAll('main section').forEach((s) => { s.hidden = s.id !== b.dataset.tab; });
  };
});

$('#user').append(...meta.users.map((u) => new Option(`${u.name}, ${u.title}`, u.sys_id)));
form.elements.system.append(...meta.systems.map((s) => new Option(s.name, s.sys_id)));
form.elements.end_date.value = meta.defaultEnd;
form.elements.access_level.onchange = (e) => onChange(e.target, '', e.target.value, false);
form.onsubmit = async (e) => {
  e.preventDefault();
  clientErrors.length = 0;
  if (!onSubmit()) return say(clientErrors, false);
  render(await post('/api/submit', { form: Object.fromEntries(new FormData(form)) }));
};
const reset = () => {
  $('#trace').replaceChildren(el('li', 'Submit a request to see which scripts fire.', 'muted'));
  return post('/api/reset', { release: $('#release').value }).then(render);
};
$('#reset').onclick = reset;
$('#release').onchange = reset;
$('#user').onchange = () => post('/api/state').then(render);

$('#run-checks').onclick = async () => {
  const { cases } = await post('/api/acceptance');
  const mark = (ok) => el('span', ok ? 'Pass' : 'Fail', ok ? 'pass' : 'fail');
  $('#checks').replaceChildren(...cases.map((c) => row([c.name, mark(c.results['1.0']), mark(c.results['1.1'])])));
  const passed = (r) => cases.filter((c) => c.results[r]).length;
  $('#check-summary').textContent = `Release 1.0 passes ${passed('1.0')} of ${cases.length}. Release 1.1 passes ${passed('1.1')} of ${cases.length}.`;
};

$('#run-speed').onclick = async () => {
  const { runs } = await post('/api/performance', { size: Number($('#size').value) });
  const label = { slow: 'Before: lookup inside the loop', fixed: 'After: GlideAggregate' };
  const text = (r) => Object.entries(r).sort().map(([k, v]) => `${k}: ${v.toLocaleString()}`).join(', ');
  $('#runs').replaceChildren(...runs.map((r) => row([label[r.variant], r.queries.toLocaleString(), r.rowsRead.toLocaleString(), `${r.ms} ms`, text(r.result)])));
  const same = text(runs[0].result) === text(runs[1].result);
  $('#speed-summary').textContent = `${same ? 'Same report' : 'The reports differ'}. Queries fell from ${runs[0].queries.toLocaleString()} to ${runs[1].queries}.`;
  $('#sources').replaceChildren(...runs.map((r) => {
    const box = el('div');
    box.append(el('h2', label[r.variant]), el('pre', r.code));
    return box;
  }));
};

const POOR = `(function executeRule(current, previous) {
    var item = new GlideRecord('sc_req_item');
    item.query();
    while (item.next()) {
        var user = new GlideRecord('sys_user');
        user.get(item.requested_for);
    }
    current.assignment_group = '0123456789abcdef0123456789abcdef';
    current.update();
})(current, previous);
`;
const show = (script) => {
  $('#code').value = script.code;
  $('#kind').value = script.kind;
  $('#findings').replaceChildren();
};
$('#script').append(...meta.scripts.map((s, i) => new Option(s.name, i)));
$('#script').onchange = (e) => show(meta.scripts[e.target.value]);
show(meta.scripts[0]);
$('#bad').onclick = () => show({ code: POOR, kind: 'business_rule' });
$('#check').onclick = async () => {
  const { findings } = await post('/api/standards', { code: $('#code').value, kind: $('#kind').value });
  const items = findings.map((f) => el('li', `Line ${f.line}: ${f.message}`, 'fail'));
  $('#findings').replaceChildren(...(items.length ? items : [el('li', 'No findings.', 'pass')]));
};

await reset();
