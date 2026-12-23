const $ = id => document.getElementById(id);
let data, release;
const count = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;

const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const options = (select, values, label = v => v) =>
  select.replaceChildren(...values.map(v => new Option(label(v), v.id ?? v.name ?? v)));

async function post(path, body) {
  const res = await fetch(path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
  if (!res.ok) {
    const problem = await res.json().catch(() => ({}));
    throw new Error(problem.error ?? 'The request could not be read. Check the manifest.');
  }
  return path === '/api/record' ? res.text() : res.json();
}

async function run(work) {
  $('error').textContent = '';
  try { await work(); } catch (e) { $('error').textContent = e.message; }
}

async function review() {
  const r = await post('/api/review', { release, target: $('target').value });
  $('verdict').textContent = `${r.verdict}: ${count(r.blockers, 'blocker')}, ${count(r.warnings, 'warning')}, ${r.checksRun} checks`;
  $('verdict').className = 'verdict ' + (r.blockers ? 'blocked' : 'ready');
  const rows = r.findings.map(f => {
    const tr = el('tr');
    const detail = el('td', f.problem);
    detail.append(el('span', 'Fix: ' + f.fix, 'fix'));
    const button = el('button', 'Apply fix');
    button.type = 'button';
    button.onclick = () => run(async () => {
      release = await post('/api/fix', { release, target: $('target').value, findingId: f.id });
      await refresh();
    });
    const cell = el('td');
    cell.append(button);
    tr.append(el('td', f.severity, f.severity), el('td', f.area), el('td', f.component), detail, cell);
    return tr;
  });
  if (!rows.length) {
    const td = el('td', 'No findings. This release can be imported.');
    td.colSpan = 5;
    const tr = el('tr');
    tr.append(td);
    rows.push(tr);
  }
  $('findings').replaceChildren(...rows);
}

async function access() {
  const list = await post('/api/access', { release, user: $('user').value, table: $('table').value, action: $('action').value });
  $('access').replaceChildren(...list.map(d => {
    const tr = el('tr');
    tr.append(el('td', d.record), el('td', d.owner), el('td', d.unit),
      el('td', d.allowed ? 'Allowed' : 'Denied', d.allowed ? 'yes' : 'no'), el('td', d.why));
    return tr;
  }));
}

async function refresh() {
  $('manifest').value = JSON.stringify(release, null, 2);
  $('recordText').hidden = true;
  await review();
  await access();
}

function pick() {
  release = structuredClone(data.releases.find(r => r.id === $('release').value));
  $('summary').textContent = release.summary;
  return run(refresh);
}

run(async () => {
  data = await (await fetch('/api/samples')).json();
  options($('release'), data.releases, r => r.title);
  options($('target'), data.targets);
  $('target').value = 'Prod';
  options($('user'), data.users, u => `${u.name} (${u.role}, ${u.unit})`);
  options($('table'), ['workorder', 'opportunity', 'incident', 'quote']);
  options($('action'), data.actions);
  $('release').onchange = $('reset').onclick = pick;
  $('target').onchange = () => run(refresh);
  for (const id of ['user', 'table', 'action']) $(id).onchange = () => run(access);
  $('record').onclick = () => run(async () => {
    $('recordText').textContent = await post('/api/record', { release, target: $('target').value });
    $('recordText').hidden = false;
  });
  $('apply').onclick = () => run(async () => {
    let edited;
    try { edited = JSON.parse($('manifest').value); } catch { throw new Error('The manifest is not valid JSON.'); }
    release = edited;
    await refresh();
  });
  await pick();
});
