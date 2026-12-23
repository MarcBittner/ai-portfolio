const view = document.getElementById('view');
const box = document.getElementById('message');
let tab = 'enrollment', picked = null, outcome = null;

const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const money = v => v == null ? '' : (v < 0 ? '-$' : '$') + Math.abs(v).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const kw = v => Number(v).toLocaleString('en-US') + ' kW';
const tag = (cls, text) => `<span class="tag ${cls}">${esc(text)}</span>`;
const table = (head, rows) => `<div class="scroll"><table><thead><tr>${head.map(h => `<th${h.startsWith('#') ? ' class="n"' : ''}>${h.replace('#', '')}</th>`).join('')}</tr></thead><tbody>${rows.join('')}</tbody></table></div>`;
const stat = (label, value, cls = '') => `<div class="stat">${esc(label)}<b>${cls ? tag(cls, value) : esc(value)}</b></div>`;

function say(text, cls) {
  box.textContent = text || '';
  box.className = cls || '';
  box.hidden = !text;
}

async function api(path, body, type = 'application/json') {
  const res = await fetch(path, body === undefined ? {} : {
    method: 'POST', headers: { 'Content-Type': type }, body: type === 'application/json' ? JSON.stringify(body) : body,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `Request failed (${res.status}). Try again.`);
  return data;
}

async function act(fn) {
  say('');
  try { const note = await fn(); await render(); if (note) say(note, 'ok'); }
  catch (e) { await render(); say(e.message, 'warn'); }
}

async function enrollment() {
  const d = await api('/api/enrollment');
  const of = (s, p) => d.enrollments.find(e => e.siteId === s && e.program === p);
  const accepted = d.enrollments.filter(e => e.status === 'accepted');
  const rows = d.sites.map(s => `<tr><td><b>${esc(s.name)}</b><br><span class="muted">${esc(s.customer)} · ${esc(s.resource)} · ${esc(s.zone)}</span></td>
    <td class="n">${kw(s.testedKw)}</td>${d.programs.map(p => {
      const e = of(s.id, p.code);
      const state = !e ? '' : e.status === 'accepted' ? tag('ok', `${e.committedKw} kW · ${e.reference}`) : tag('warn', `${e.committedKw} kW pending`);
      return `<td>${state} <button class="quiet" data-check="${s.id}|${p.code}">Check</button></td>`;
    }).join('')}</tr>`);
  let panel = '';
  if (picked) {
    const s = d.sites.find(x => x.id === picked.site), e = of(picked.site, picked.program);
    const amount = e ? e.committedKw : picked.kw ?? s.testedKw;
    const c = await api(`/api/sites/${s.id}/check?program=${picked.program}&committedKw=${amount}`);
    panel = `<section id="panel"><h2>${esc(s.name)}: ${esc(picked.program)} ${c.eligible ? tag('ok', 'eligible') : tag('bad', 'blocked')}</h2>
      <ul class="checks">${c.checks.map(x => `<li>${x.passed ? tag('ok', 'pass') : tag('bad', 'fail')} <b>${esc(x.rule)}</b>: ${esc(x.detail)}</li>`).join('')}</ul>
      <div class="row">
        ${c.checks.some(x => x.rule === 'Emergency run permit' && !x.passed) ? `<button data-permit="${s.id}">Record permit</button>` : ''}
        ${e?.status === 'accepted' ? '' : `<label>Committed kW<input id="commit" type="number" value="${amount}"></label>
        <button data-submit="${s.id}" ${c.eligible ? '' : 'disabled'}>Submit registration</button>`}
      </div></section>`;
  }
  return `<div class="stats">${stat('Registrations accepted', accepted.length)}${stat('Committed capacity', kw(accepted.reduce((a, e) => a + e.committedKw, 0)))}${stat('Sites with no registration', d.sites.filter(s => !accepted.some(e => e.siteId === s.id)).length)}</div>
    <section><h2>Sites and market programs</h2>${table(['Site', '#Tested', ...d.programs.map(p => esc(p.name))], rows)}
    <p class="muted">Program rules are simplified for this demo. They are rows in the database, not code.</p></section>${panel}`;
}

async function availability() {
  const d = await api('/api/availability?program=PJM-CAP');
  const sum = k => d.positions.reduce((a, p) => a + p[k], 0);
  const stale = d.positions.some(p => p.declaredKw !== p.availableKw);
  const rows = d.positions.map(p => `<tr><td><b>${esc(p.site)}</b><br><span class="muted">${esc(p.customer)}</span></td>
    <td class="n">${kw(p.committedKw)}</td><td class="n">${p.outageKw ? kw(p.outageKw) : '-'}<br><span class="muted">${esc(p.reasons)}</span></td>
    <td class="n">${kw(p.availableKw)}</td><td>${p.shortfallKw ? tag('bad', `short ${p.shortfallKw} kW`) : tag('ok', 'covered')}</td>
    <td>${p.declaredKw === p.availableKw ? tag('ok', `declared ${p.declaredKw} kW`) : tag('warn', p.declaredKw == null ? 'never declared' : `market still has ${p.declaredKw} kW`)}</td></tr>`);
  return `<div class="stats">${stat('Capacity obligation', kw(sum('committedKw')))}${stat('Available ' + d.day, kw(sum('availableKw')))}${stat('Shortfall', kw(sum('shortfallKw')), sum('shortfallKw') ? 'bad' : 'ok')}</div>
    <section><h2>PJM capacity, operating day ${d.day}</h2>${table(['Site', '#Committed', '#Outage', '#Available', 'Obligation', 'Declaration'], rows)}
    <div class="row"><button data-declare ${stale ? '' : 'disabled'}>Send declaration</button>
    <span class="muted">${d.declaration ? `Last sent: ${esc(d.declaration.reference)}` : 'Nothing sent yet'}</span></div></section>
    <section><h2>Report an outage</h2><div class="row">
      <label>Site<select id="osite">${d.positions.map(p => `<option value="${p.siteId}" ${p.siteId === 2 ? 'selected' : ''}>${esc(p.site)}</option>`).join('')}</select></label>
      <label>kW lost<input id="okw" type="number" value="200"></label>
      <label>Reason<input id="oreason" value="Inverter fault"></label>
      <button data-outage>Add outage</button></div></section>`;
}

async function settlement() {
  const d = await api('/api/settlement');
  const lines = d.lines;
  const paid = lines.filter(l => l.result.status === 'calculated');
  const total = f => paid.reduce((a, l) => a + f(l), 0);
  const disputes = paid.filter(l => l.difference != null && Math.abs(l.difference) >= 1);
  const rows = lines.map(l => {
    const r = l.result, held = r.status === 'held', off = l.difference != null && Math.abs(l.difference) >= 1;
    return `<tr><td><b>${esc(l.site)}</b><br><span class="muted">${esc(l.customer)} · ${l.sharePct}% share</span></td>
      <td class="n">${held ? '-' : `${r.deliveredKw} of ${r.committedKw} kW<br>${r.performancePct}%`}</td>
      <td class="n">${held ? '-' : money(r.net)}</td><td class="n">${money(l.statementAmount)}</td>
      <td class="n">${held ? '-' : money(r.customerAmount)}</td>
      <td>${held ? tag('warn', 'held') : off ? tag('bad', `differs ${money(l.difference)}`) : tag('ok', 'matches')}<br><span class="muted">${esc(l.finding)}</span></td>
      <td>${held ? '' : `<button class="quiet" data-trace="${l.siteId}">Trace</button>`}</td></tr>`;
  });
  const t = lines.find(l => l.siteId === outcome && l.result.status === 'calculated');
  const win = `${d.window.day}, ${d.window.startHour}:00 to ${d.window.endHour}:00`;
  let trace = '';
  if (t) {
    const r = t.result, p = d.program;
    trace = `<section id="panel"><h2>Trace: ${esc(t.site)}</h2>
      <p class="muted">Baseline: the ${p.baselineUse} highest of the last ${p.baselineDays} weekdays without an event.</p>
      ${table(['Baseline day', '#Average load', 'Used'], r.baselineDays.map(b => `<tr><td>${b.day}</td><td class="n">${kw(b.averageKw)}</td><td>${b.used ? 'yes' : 'no'}</td></tr>`))}
      ${table(['Event hour', '#Baseline', '#Meter', '#Reduction'], r.hours.map(h => `<tr><td>${h.hour}:00</td><td class="n">${kw(h.baselineKw)}</td><td class="n">${kw(h.actualKw)}</td><td class="n">${kw(h.reductionKw)}</td></tr>`))}
      ${table(['Line', '#Amount'], [
        [`Energy: ${r.mwh} MWh at ${money(p.energyPrice)}`, r.energyAmount],
        [`Capacity: ${r.committedKw} kW at ${money(p.capacityPrice)} per MW-day`, r.capacityAmount],
        [`Penalty: shortfall hours at ${money(p.penaltyRate)} per MWh`, -r.penalty],
        ['Net market revenue', r.net],
        [`Customer payment (${t.sharePct}%)`, r.customerAmount],
        ['Kept by the aggregator', r.retainedAmount],
      ].map(([a, b]) => `<tr><td>${a}</td><td class="n">${money(b)}</td></tr>`))}</section>`;
  }
  return `<div class="stats">${d.run ? `${stat('Calculated net revenue', money(total(l => l.result.net)))}${stat('Customer payments', money(total(l => l.result.customerAmount)))}${stat('Statement lines in dispute', disputes.length, disputes.length ? 'bad' : 'ok')}${stat('Sites held', lines.length - paid.length, lines.length - paid.length ? 'warn' : 'ok')}` : ''}</div>
    <section><h2>${esc(d.program.name)} event, ${win}</h2>
    <p class="muted">Sites registered after the event day are not part of it.</p><div class="row"><button data-run>Calculate settlement</button>
    <span class="muted">${d.run ? `Run ${d.run.id}, inputs ${d.run.inputHash}. ${d.run.total} run(s) kept.` : 'Not calculated yet.'}</span></div>
    ${d.run ? table(['Site', '#Delivered', '#Our net', '#Market statement', '#Customer pays', 'Reconciliation', ''], rows) : ''}</section>
    ${d.sampleCsv ? `<section><h2>Load meter readings (CSV)</h2><p class="muted">Below is the late file from the meter provider.</p>
      <textarea id="csv" rows="3">${esc(d.sampleCsv)}</textarea><div class="row"><button data-csv>Load readings</button></div></section>` : ''}${trace}`;
}

const views = { enrollment, availability, settlement };
let turn = 0;

async function render() {
  const mine = ++turn;
  const html = await views[tab]();
  if (mine === turn) view.innerHTML = html;
}

document.addEventListener('click', async ev => {
  const b = ev.target.closest('button');
  if (!b) return;
  const d = b.dataset;
  if (d.tab) {
    tab = d.tab; say('');
    document.querySelectorAll('nav button').forEach(x => x.classList.toggle('on', x === b));
    await render();
  } else if (b.id === 'reset') {
    picked = outcome = null;
    await act(async () => { await api('/api/reset', {}); return 'Sample data restored.'; });
  } else if (d.check) {
    const [site, program] = d.check.split('|');
    picked = { site: Number(site), program }; say('');
    await render();
    document.getElementById('panel')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  } else if (d.permit) {
    await act(async () => { await api(`/api/sites/${d.permit}/permit`, {}); return 'Permit recorded.'; });
  } else if (d.submit) {
    picked.kw = Number(document.getElementById('commit').value);
    await act(async () => `Accepted by the market as ${(await api('/api/enrollments', { siteId: picked.site, program: picked.program, committedKw: picked.kw })).reference}.`);
  } else if ('outage' in d) {
    const body = { siteId: Number(document.getElementById('osite').value), kw: Number(document.getElementById('okw').value), reason: document.getElementById('oreason').value };
    await act(async () => { await api('/api/outages', body); return 'Outage recorded. Availability recalculated.'; });
  } else if ('declare' in d) {
    await act(async () => `Declaration sent: ${(await api('/api/declarations', { program: 'PJM-CAP' })).reference}.`);
  } else if ('run' in d) {
    await act(async () => { await api('/api/settlement/run', {}); return 'Settlement calculated.'; });
  } else if ('csv' in d) {
    const text = document.getElementById('csv').value;
    await act(async () => `${(await api('/api/meter-readings', text, 'text/csv')).loaded} reading(s) loaded. Calculate settlement again.`);
  } else if (d.trace) {
    outcome = Number(d.trace);
    await render();
    document.getElementById('panel')?.scrollIntoView({ behavior: 'smooth' });
  }
});

render();
