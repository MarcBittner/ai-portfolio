const app = document.getElementById('app');
const STAGE = {
  awaiting_consent: ['Waiting on candidate', 'warn'],
  review: ['In review', 'review'],
  pre_adverse: ['Pre-adverse sent', 'bad'],
  final_adverse: ['Adverse action final', 'bad'],
  cleared: ['Cleared', 'good'],
};
let draft = null;
let problem = '';

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const chip = (text, cls) => `<span class="chip ${cls}">${esc(text)}</span>`;

async function api(path, body) {
  const res = await fetch(path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : undefined);
  if (!res.ok) throw new Error((await res.text()).trim());
  return res.json();
}

async function queue() {
  const { orders, sql } = await api('/api/queue');
  const next = (o) => ({
    awaiting_consent: 'Candidate signs the authorization',
    review: o.records ? 'Review returned records' : 'Clear the report',
    pre_adverse: o.disputed ? 'Reinvestigate the dispute' : `Waiting period to ${o.wait_until}`,
  })[o.stage] || 'Done';
  const count = (s) => orders.filter((o) => o.stage === s).length;
  app.innerHTML = `
    <h1>Screening orders</h1>
    <p class="lead">Who is waiting, on what, and what to do next. ${count('awaiting_consent')} waiting on a candidate, ${count('review')} in review, ${count('pre_adverse')} in a waiting period.</p>
    <div class="card scroll"><table>
      <thead><tr><th>Candidate</th><th>Stage</th><th>Next step</th><th>Searches</th><th>Days open</th></tr></thead>
      <tbody>${orders.map((o) => `<tr>
        <td><a href="#/order/${o.id}">${esc(o.name)}</a><br><span class="dim">${esc(o.position)}, ${esc(o.state)}</span></td>
        <td>${chip(o.disputed ? 'Disputed' : STAGE[o.stage][0], STAGE[o.stage][1])}</td>
        <td>${esc(next(o))}</td>
        <td>${o.checks.map((c) => { const [k, s] = c.split(':'); return chip(`${k}: ${s}`, s === 'records' ? 'review' : s); }).join('')}</td>
        <td>${o.age_days}</td></tr>`).join('')}</tbody>
    </table></div>
    <details class="card"><summary>The SQL behind this table</summary><pre>${esc(sql.trim())}</pre></details>`;
}

function record(o, r) {
  const decide = o.stage === 'review' && (r.verdict === 'review' || r.reviewer_decision);
  return `<div class="record ${r.verdict}">
    <h3>${esc(r.offense)} ${chip({ report: 'Report', review: 'Needs a person', exclude: 'Not reported' }[r.verdict], r.verdict)}</h3>
    <p class="dim">${esc(r.court)}, case ${esc(r.case_number)}, ${esc(r.disposition)} ${esc(r.disposed_on)}</p>
    <p>On the record: <b>${esc(r.name_on_record)}</b>, born ${esc(r.dob_on_record || 'not stated')}</p>
    <p>${esc(r.why)}</p>
    ${decide ? `<input type="text" id="reason-${r.id}" placeholder="Reason for your decision" aria-label="Reason for your decision" maxlength="200">
      <div class="row"><button class="quiet" data-decide="include" data-record="${r.id}">Include in report</button>
      <button class="quiet" data-decide="exclude" data-record="${r.id}">Leave out</button></div>` : ''}
  </div>`;
}

function actions(o) {
  const all = o.checks.flatMap((c) => c.records);
  const open = all.filter((r) => r.verdict === 'review').length;
  const report = all.filter((r) => r.verdict === 'report').length;
  if (o.stage === 'awaiting_consent') {
    return `<p>No search runs until the candidate signs.</p><a class="button" href="#/consent/${o.id}">Open the candidate's screen</a>`;
  }
  if (o.stage === 'review') {
    if (open) return `<p class="warn">${open} record(s) need your decision before anything can be sent.</p>`;
    if (!report) return `<p>Nothing to report.</p><button data-act="clear">Clear and send report</button>`;
    return `<p>${report} record(s) would be reported. Before the employer can turn the candidate down, the candidate gets the report and time to dispute it.</p>
      <button data-draft class="quiet">Draft the pre-adverse notice</button>
      ${draft ? `<p class="dim">${esc(draft.source)}</p><textarea id="notice" aria-label="Pre-adverse notice">${esc(draft.text)}</textarea>
      <div class="row"><button data-act="pre-adverse">Send pre-adverse notice</button></div>` : ''}`;
  }
  if (o.stage === 'pre_adverse') {
    return `<p>The waiting period runs to <b>${esc(o.wait_until)}</b>.${o.disputed ? ' <span class="bad">The candidate has disputed the report.</span>' : ''}</p>
      <div class="row">
        <button data-act="final">Send final notice</button>
        <button class="quiet" data-dispute="${!o.disputed}">${o.disputed ? 'Close dispute after reinvestigation' : 'Candidate disputes'}</button>
        <button class="quiet" data-act="skip-wait">Demo: skip the waiting period</button>
      </div><details><summary>Notice sent</summary><pre>${esc(o.notice)}</pre></details>`;
  }
  return `<p>${o.stage === 'cleared' ? 'The report is with the employer.' : 'The final adverse action notice was sent.'}</p>`;
}

async function orderPage(id) {
  const o = await api(`/api/orders/${id}`);
  const c = o.candidate;
  app.innerHTML = `
    <p><a href="#/">All orders</a></p>
    <h1>${esc(c.name)} ${chip(o.disputed ? 'Disputed' : STAGE[o.stage][0], STAGE[o.stage][1])}</h1>
    <p class="lead">${esc(o.position)}. Born ${esc(c.dob)}, lives in ${esc(c.state)}. ${o.signed_by ? `Authorization signed as ${esc(o.signed_by)}.` : 'Authorization not signed.'}</p>
    <section class="card"><h2>Next step</h2>${actions(o)}<p class="error" role="alert">${esc(problem)}</p></section>
    ${o.checks.map((k) => `<section class="card"><h2>${esc(k.kind)} ${chip(k.status === 'records' ? `${k.records.length} returned` : k.status, k.status === 'records' ? 'review' : k.status)}</h2>
      ${k.status === 'waiting' ? '' : k.records.map((r) => record(o, r)).join('')}</section>`).join('')}
    <section class="card"><h2>Audit trail</h2><ol class="trail">${o.events.map((e) => `<li>${esc(e.what)} <span class="dim">${esc(e.actor)}, ${esc(e.at)}</span></li>`).join('')}</ol></section>`;

  const run = async (name, body) => {
    try { await api(`/api/orders/${id}/${name}`, body); problem = ''; draft = null; } catch (e) { problem = e.message; }
    const y = scrollY;
    await orderPage(id);
    scrollTo(0, y);
  };
  app.querySelectorAll('[data-act]').forEach((b) => b.onclick = () => run(b.dataset.act, { notice: document.getElementById('notice')?.value || '' }));
  app.querySelectorAll('[data-dispute]').forEach((b) => b.onclick = () => run('dispute', { open: b.dataset.dispute === 'true' }));
  app.querySelectorAll('[data-decide]').forEach((b) => b.onclick = () => run('decide', { record: +b.dataset.record, decision: b.dataset.decide, reason: document.getElementById(`reason-${b.dataset.record}`).value }));
  const d = app.querySelector('[data-draft]');
  if (d) d.onclick = async () => {
    d.disabled = true;
    d.textContent = 'Drafting, this can take a few seconds';
    try { draft = await api(`/api/orders/${id}/draft`, {}); problem = ''; } catch (e) { problem = e.message; }
    await orderPage(id);
  };
}

async function consent(id, step) {
  const o = await api(`/api/orders/${id}`);
  const frame = (n, body) => `<div class="phone"><p class="steps">What ${esc(o.candidate.name)} sees on a phone. Step ${n} of 3</p><div class="card">${body}</div></div>`;
  if (o.stage !== 'awaiting_consent') {
    app.innerHTML = frame(3, `<h1>Thank you, you're done</h1><p>Your searches have started. You will get a copy of anything that could affect the decision, and you can dispute it.</p><a class="button" href="#/order/${o.id}">Back to the recruiter's view</a>`);
    return;
  }
  if (step === 1) {
    app.innerHTML = frame(1, `<h1>Disclosure about your background report</h1>
      <p>For the <b>${esc(o.position)}</b> role, the employer may get a consumer report about you for employment purposes.</p>
      <p>It may include criminal court records, past employment, education and your driving record.</p>
      <p class="dim">This page holds only the disclosure, with no waivers or other terms, as the Fair Credit Reporting Act asks.</p>
      <button id="next">I have read this</button>`);
    document.getElementById('next').onclick = () => consent(id, 2);
    return;
  }
  app.innerHTML = frame(2, `<h1>Authorize the report</h1>
    <label class="tick"><input type="checkbox" id="agree"> <span>I authorize the employer to get the report described on the previous page.</span></label>
    <label for="name">Type your full name, ${esc(o.candidate.name)}, as your signature</label>
    <input type="text" id="name" autocomplete="name">
    <p class="error" role="alert" id="err"></p>
    <div class="row"><button id="sign">Sign and start</button><button class="quiet" id="back">Back</button></div>`);
  document.getElementById('back').onclick = () => consent(id, 1);
  document.getElementById('sign').onclick = async () => {
    try {
      await api(`/api/orders/${id}/consent`, { name: document.getElementById('name').value, agreed: document.getElementById('agree').checked });
      await consent(id);
    } catch (e) { document.getElementById('err').textContent = e.message; }
  };
}

async function route() {
  const [, page, id] = location.hash.split('/');
  draft = null;
  problem = '';
  try {
    if (page === 'order') await orderPage(+id);
    else if (page === 'consent') await consent(+id, 1);
    else await queue();
  } catch (e) {
    app.innerHTML = `<p class="error">${esc(e.message)}</p><a href="#/">All orders</a>`;
  }
  scrollTo(0, 0);
}

document.getElementById('reset').onclick = async () => {
  await api('/api/reset', {});
  if (location.hash === '#/' || !location.hash) route(); else location.hash = '#/';
};
addEventListener('hashchange', route);
route();
