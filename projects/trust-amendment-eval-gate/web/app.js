'use strict';
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const names = {'latest-mention': 'Latest mention wins', 'apply-ops': 'Candidate A', 'review-guard': 'Candidate B'};
let state;

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : {method: 'POST', headers: {'content-type': 'application/json'}, body: JSON.stringify(body)})
    .catch(() => { throw new Error('The server did not answer. Try again in a moment.'); });
  const data = await res.json().catch(() => ({error: 'The server did not answer.'}));
  if (!res.ok) throw new Error(data.error);
  return data;
}

const say = (id, text, bad) => { $(id).textContent = text; $(id).className = bad ? 'msg err' : 'msg'; };
const paraInfo = id => {
  for (const h of state.households) for (const d of h.docs) for (const p of d.paras) if (p.id === id) return {h, d, p};
};
const quote = id => {
  const x = paraInfo(id);
  return x ? `<small>${esc(x.d.title)}, ${esc(x.d.dated)}</small><q>${esc(x.p.text)}</q>` : '';
};
const stack = docs => `<ol class="stack">${docs.map(d => `<li class="${d.status ? 'dead' : ''}">
  <small>${esc(d.title)} · ${esc(d.dated)} ${d.status ? `<span class="tag wrong">${esc(d.status)}</span>` : ''}</small>
  ${d.paras.map(p => `<div><q>${esc(p.text)}</q></div>`).join('')}</li>`).join('')}</ol>`;

function hero() {
  const h = state.households.find(h => h.id === 'hollis');
  const f = h.fields.find(f => f.key === 'age');
  const ok = f.value === f.verified && !f.review;
  const docs = h.docs.map(d => ({...d, paras: d.paras.filter(p => p.section === f.section || !p.section)}));
  $('hero').innerHTML = `<h1>${esc(h.name)}, payout age: the shipped version ${ok ? `says ${esc(f.value)}, the verified answer.` : `says ${esc(f.value)}. The verified answer is ${esc(f.verified)}.`}</h1>
    <div class="answers">
      <div class="answer ${ok ? 'good' : 'bad'}">Shipped, §${esc(f.section)}<b>Age ${esc(f.value)}</b><small>${esc(names[state.production])}. Read by: ${esc(state.readBy)}</small></div>
      <div class="answer good">Verified answer<b>Age ${esc(f.verified)}</b><small>Revoking the Second Amendment brings the First back</small></div>
    </div>`;
  $('stack').innerHTML = stack(docs);
}

function queue() {
  const items = state.households.flatMap(h => h.fields.filter(f => f.review && !f.reviewed).map(f => ({h, f})));
  if (!items.length) {
    $('queue').innerHTML = `<p class="hint">${state.production === 'review-guard' ? 'Nothing is waiting.' : 'Empty. The shipped version never asks a person. Ship candidate B and its questions show here.'}</p>`;
    return;
  }
  $('queue').innerHTML = items.map(({h, f}) => `<form class="item" data-trust="${h.id}" data-field="${f.key}">
    <strong>${esc(h.name)} · ${esc(f.label)} (§${esc(f.section)})</strong>
    <div>Suggestion: <b>${esc(f.value)}</b> <span class="tag review">may be out of date</span></div>
    <div>The reader could not tell what this paragraph does to §${esc(f.section)}:</div>
    <ul class="stack"><li>${quote(f.para)}</li></ul>
    <div class="row">
      <label>Value<input name="value" placeholder="Type the value that holds" maxlength="60" autocomplete="off" autocapitalize="words" spellcheck="false" required></label>
      <label>Supporting paragraph<select name="para">${h.docs.flatMap(d => d.paras.map(p =>
        `<option value="${p.id}" ${p.id === f.para ? 'selected' : ''}>${esc(d.title)}${p.section ? ', §' + esc(p.section) : ''}</option>`)).join('')}</select></label>
    </div>
    <button>Save as verified case</button>
    <p class="msg" role="status"></p>
  </form>`).join('');
}

function households() {
  const open = new Set([...document.querySelectorAll('#households details[open]')].map(d => d.dataset.id));
  $('households').innerHTML = state.households.map(h => `<details data-id="${h.id}" ${open.has(h.id) ? 'open' : ''}><summary>${esc(h.name)}</summary>
    <ul>${h.fields.map(f => `<li>${esc(f.label)} (§${esc(f.section)}): <b>${esc(f.value)}</b> ${f.reviewed ? '<span class="tag right">verified by a reviewer</span>' : f.review ? '<span class="tag review">needs review</span>' : ''}</li>`).join('')}</ul>
    ${stack(h.docs)}</details>`).join('');
}

const cell = (label, a, outcome) => `<td data-label="${esc(label)}">${esc(a.value)} <span class="tag ${outcome}">${outcome === 'review' ? 'asks a person' : outcome}</span></td>`;

function report(r) {
  const rep = r.report, total = rep.rows.length, name = names[r.pipeline];
  const bad = rep.rows.filter(x => rep.regressions.includes(x.trust + '/' + x.field));
  const hn = id => state.households.find(h => h.id === id).name;
  const fl = x => state.households.find(h => h.id === x.trust).fields.find(f => f.key === x.field).label;
  const rank = x => bad.includes(x) ? 0 : x.outcome === 'review' ? 1 : x.outcome !== x.baseOutcome ? 2 : 3;
  $('report').innerHTML = `<div class="verdict ${rep.pass ? 'good' : 'bad'}">
      <strong>${name}: ${rep.pass ? 'can ship' : 'blocked'}.</strong>
      ${rep.right} of ${total} right (shipped: ${rep.baseRight}), ${rep.review} sent to a person, ${bad.length} newly wrong.
      <div class="hint">Read by: ${esc(r.readBy)}.${r.rejected ? ` ${r.rejected} model reading(s) failed the check and were dropped.` : ''}</div></div>
    ${bad.map(x => `<div class="item"><strong>What broke: ${esc(hn(x.trust))}, ${esc(fl(x))}.</strong>
      ${name} says <b>${esc(x.got.value)}</b>. The verified answer is <b>${esc(x.expected)}</b>.
      <ul class="stack">${[x.got.para, x.base.para].filter((p, i, all) => p && all.indexOf(p) === i).map(p => `<li>${quote(p)}</li>`).join('')}</ul></div>`).join('')}
    <div class="box"><table><thead><tr><th>Case</th><th>Verified answer</th><th>Shipped</th><th>${name}</th></tr></thead><tbody>
    ${[...rep.rows].sort((a, b) => rank(a) - rank(b)).map(x => `<tr><td>${esc(hn(x.trust))}: ${esc(fl(x))}<div class="hint">${esc(x.why)}</div></td>
      <td data-label="Verified answer">${esc(x.expected)}</td>${cell('Shipped', x.base, x.baseOutcome)}${cell(name, x.got, x.outcome)}</tr>`).join('')}
    </tbody></table></div>`;
  $('report').scrollIntoView({block: 'nearest'});
}

async function refresh() {
  state = await api('/api/state');
  $('shipped').textContent = `Shipped: ${names[state.production]} · ${state.suiteSize} eval cases`;
  $('versions').innerHTML = state.pipelines.map(p => `<li><b>${esc(p.name)}.</b> ${esc(p.what)}</li>`).join('')
    + `<li>${state.model ? 'A and B ask a model to read the amendments. Code checks each reading.' : 'No model is configured, so A and B read amendments with plain rules.'}</li>`;
  hero(); queue(); households();
}

// msg is an element, or the id of one.
async function act(button, msg, work) {
  const show = (text, bad) => {
    const el = typeof msg === 'string' ? $(msg) : msg;
    el.textContent = text;
    el.className = bad ? 'msg err' : 'msg';
    if (text) el.scrollIntoView({block: 'nearest'});
  };
  button.disabled = true;
  show('Working…');
  try {
    const out = await work();
    show(out || '');
    return true;
  } catch (e) {
    show(e.message, true);
    return false;
  } finally {
    button.disabled = false;
  }
}

for (const [id, pipeline] of [['runA', 'apply-ops'], ['runB', 'review-guard']]) {
  $(id).onclick = () => act($(id), 'gatemsg', async () => {
    $('report').innerHTML = '';
    const r = await api('/api/runs', {pipeline});
    await refresh();
    report(r);
  });
}
for (const [id, pipeline] of [['shipA', 'apply-ops'], ['shipB', 'review-guard']]) {
  $(id).onclick = async () => {
    const ok = await act($(id), 'gatemsg', async () => {
      await api('/api/ship', {pipeline});
      $('report').innerHTML = '';
      await refresh();
    });
    // Another visitor may have reset or shipped since this page was drawn.
    if (!ok) await refresh().catch(() => {});
    if (ok) $('gatemsg').innerHTML = `${names[pipeline]} is now the shipped version. The answer at the top uses it. <a href="#review">Go to the review queue</a>.`;
    if (ok) { $('gatemsg').className = 'msg'; $('gatemsg').scrollIntoView({block: 'nearest'}); }
  };
}
$('queue').onsubmit = e => {
  e.preventDefault();
  const form = e.target, data = new FormData(form), inside = form.querySelector('.msg');
  act(form.querySelector('button'), inside, async () => {
    say('gatemsg', '');
    const value = data.get('value').trim();
    const res = await api('/api/reviews', {trust: form.dataset.trust, field: form.dataset.field, value, para: data.get('para')});
    await refresh();
    say('reviewmsg', res.added
      ? `Saved ${value} as a verified case. The suite now has ${state.suiteSize} cases, and later runs are scored on it.`
      : `${value} matches the case already in the suite. The field is now marked verified.`);
    $('reviewmsg').scrollIntoView({block: 'nearest'});
  });
};
$('reset').onclick = () => act($('reset'), 'gatemsg', async () => {
  await api('/api/reset', {});
  $('report').innerHTML = '';
  say('reviewmsg', '');
  await refresh();
  return 'Sample data is back to the start.';
});

refresh().catch(e => say('gatemsg', e.message, true));
