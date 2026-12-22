const $ = id => document.getElementById(id);
let state, selected, proposal, first, latest;

const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
const row = cells => { const tr = el('tr'); for (const c of cells) { const td = el('td'); td.append(c); tr.append(td); } return tr; };

async function call(path, body) {
  const res = await fetch(path, body === null ? undefined : { method: 'POST', headers: { 'content-type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) });
  const data = await res.json().catch(() => ({}));
  $('msg').textContent = res.ok ? '' : 'Refused: ' + (data.detail || res.status);
  return res.ok ? data : null;
}

const button = (text, onclick, disabled, cls) => { const b = el('button', text, cls); b.onclick = onclick; b.disabled = !!disabled; return b; };

async function refresh() {
  state = await call('api/state', null);
  $('agencies').replaceChildren(...state.agencies.map(a => {
    const name = el('div'); name.append(el('strong', a.name), el('div', `${a.kind}, ${a.people} ${a.people === 1 ? 'person' : 'people'}`, 'muted'));
    const status = el('div'); status.append(el('span', a.status, 'tag ' + a.status));
    if (a.status === 'blocked') status.append(el('div', a.mismatches + ' differences', 'muted'));
    const acts = el('div');
    acts.append(button('Run parity check', () => parity(a)),
      a.status === 'moved' ? button('Roll back', () => move(a, 'rollback')) : button('Move to new login', () => move(a, 'cutover'), a.status !== 'ready', 'go'));
    return row([name, a.signs_in_through === 'new-login' ? 'New platform' : 'Old platform', status, acts]);
  }));
  $('log').replaceChildren(...state.log.map(e => row([new Date(e.at).toLocaleTimeString(), e.agency, e.what])));
}

async function parity(agency) {
  const p = await call(`api/agencies/${agency.id}/parity`);
  if (!p) return;
  selected = agency; proposal = null;
  $('detail').hidden = false; $('proposal').hidden = true;
  $('detail-title').textContent = 'Parity check: ' + agency.name;
  $('detail-summary').textContent = p.mismatches.length
    ? `${p.mismatches.length} of ${p.checked} requests would be decided differently after the move.`
    : `All ${p.checked} requests are decided the same way on both platforms. This organization can move.`;
  $('diff-table').hidden = $('fix').hidden = !p.mismatches.length;
  $('diffs').replaceChildren(...p.mismatches.map(m => row([m.user, m.legacy_role, m.action, m.client, el('span', m.kind, 'tag deny'), m.kind === 'gains access' ? 'Old: ' + m.old_reason : 'New: ' + m.new_reason])));
  await refresh();
}

async function move(agency, verb) {
  if (await call(`api/agencies/${agency.id}/${verb}`) && selected?.id === agency.id) $('detail').hidden = true;
  await refresh();
}

$('propose').onclick = async () => {
  $('propose').disabled = true; $('propose').textContent = 'Drafting...';
  proposal = await call(`api/agencies/${selected.id}/propose`);
  $('propose').disabled = false; $('propose').textContent = 'Draft mapping fix with AI';
  if (!proposal) return;
  $('proposal').hidden = false;
  $('proposal-note').textContent = proposal.note + (proposal.passes ? ' Parity with this mapping: no differences.' : ` Parity with this mapping: ${proposal.mismatches} differences remain.`);
  const before = state.agencies.find(a => a.id === selected.id).mapping, after = proposal.mapping;
  const lines = Object.entries(after.role_map).map(([k, v]) => `${k} -> ${v}` + (before.role_map[k] === v ? '' : `   (was ${before.role_map[k] || 'not mapped'})`));
  lines.push('carry payer contracts: ' + (after.carry_contracts ? 'yes' : 'no') + (before.carry_contracts === after.carry_contracts ? '' : '   (changed)'));
  $('proposal-map').textContent = lines.join('\n');
  $('apply').disabled = !proposal.passes;
};

$('apply').onclick = async () => {
  if (await call(`api/agencies/${selected.id}/mapping`, proposal.mapping)) await parity(selected);
};

$('check').onclick = async () => {
  const r = await call('api/access', { user_id: $('user').value, action: $('action').value, client_id: $('client').value, old_token: $('old').checked });
  if (!r) return;
  $('verdict').replaceChildren(el('span', r.allowed ? 'Allowed' : 'Denied', 'tag ' + (r.allowed ? 'allow' : 'deny')), ' ' + r.reason + '.');
  $('claims').hidden = false;
  $('claims').textContent = `Signed by: ${r.issuer}\nClaims: ${JSON.stringify(r.claims, null, 1)}`;
  await refresh();
};

async function session(path, body) {
  const r = await call(path, body);
  if (!r) return;
  $('session').textContent = r.message;
  if (r.refresh_token) latest = r.refresh_token;
  return r;
}
$('signin').onclick = async () => { const r = await session('api/session/signin', { user_id: 'u1' }); first = r.refresh_token; $('refresh').disabled = false; $('replay').disabled = true; await refresh(); };
$('refresh').onclick = async () => { const r = await session('api/session/refresh', { token: latest }); if (r.ok) $('replay').disabled = false; };
$('replay').onclick = async () => { await session('api/session/refresh', { token: first }); await refresh(); };

$('reset').onclick = async () => { await call('api/reset'); location.reload(); };

(async () => {
  await refresh();
  $('user').replaceChildren(...state.users.map(u => new Option(u.name + ', ' + state.agencies.find(a => a.id === u.agency_id).name, u.id)));
  $('action').replaceChildren(...Object.entries(state.actions).map(([k, v]) => new Option(v, k)));
  $('client').replaceChildren(...state.clients.map(c => new Option(c.name, c.id)));
})();
