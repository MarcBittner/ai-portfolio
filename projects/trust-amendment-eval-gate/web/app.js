'use strict';
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const names = {'latest-mention': 'Latest mention wins', 'apply-ops': 'Candidate A', 'review-guard': 'Candidate B'};
let state;

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : {method: 'POST', headers: {'content-type': 'application/json'}, body: JSON.stringify(body)});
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
  $('hero').innerHTML = `<h1>${esc(h.name)}: at what age is each share paid out? Three amendments deep, ${ok ? 'the shipped extraction now gets it right.' : 'the shipped extraction gets it wrong.'}</h1>
    <div class="answers">
      <div class="answer ${ok ? 'good' : 'bad'}">Shipped extraction, §${esc(f.section)}<b>Age ${esc(f.value)}</b>${esc(names[state.production])}</div>
      <div class="answer good">Verified answer in the eval suite<b>Age ${esc(f.verified)}</b>The revocation brings the First Amendment back</div>
    </div>${stack(docs)}`;
}

function queue() {
  const items = state.households.flatMap(h => h.fields.filter(f => f.review && !f.reviewed).map(f => ({h, f})));
  if (!items.length) {
    $('queue').innerHTML = `<p class="hint">${state.production === 'review-guard' ? 'Nothing is waiting.' : 'The shipped version never asks. Candidate B does, once shipped.'}</p>`;
    return;
  }
  $('queue').innerHTML = items.map(({h, f}) => `<form class="item" data-trust="${h.id}" data-field="${f.key}">
    <strong>${esc(h.name)} · ${esc(f.label)} (§${esc(f.section)})</strong>
    <div>Suggestion: <b>${esc(f.value)}</b> <span class="tag review">may be out of date</span></div>
    <div>Why it is here: this paragraph touches §${esc(f.section)} and no operation was read from it.</div>
    <ul class="stack"><li>${quote(f.para)}</li></ul>
    <div class="row">
      <label>Value<input name="value" value="${esc(f.value)}" required></label>
      <label>Supporting paragraph<select name="para">${h.docs.flatMap(d => d.paras.map(p =>
        `<option value="${p.id}" ${p.id === f.para ? 'selected' : ''}>${esc(d.title)}${p.section ? ', §' + esc(p.section) : ''}</option>`)).join('')}</select></label>
    </div>
    <button>Save as verified case</button>
  </form>`).join('');
}

function households() {
  const open = new Set([...document.querySelectorAll('#households details[open]')].map(d => d.dataset.id));
  $('households').innerHTML = state.households.map(h => `<details data-id="${h.id}" ${open.has(h.id) ? 'open' : ''}><summary>${esc(h.name)}</summary>
    <ul>${h.fields.map(f => `<li>${esc(f.label)} (§${esc(f.section)}): <b>${esc(f.value)}</b> ${f.reviewed ? '<span class="tag right">verified by a reviewer</span>' : f.review ? '<span class="tag review">needs review</span>' : ''}</li>`).join('')}</ul>
    ${stack(h.docs)}</details>`).join('');
}

const cell = (a, outcome) => `${esc(a.value)} <span class="tag ${outcome}">${outcome === 'review' ? 'asks a person' : outcome}</span>`;

function report(r) {
  const rep = r.report, total = rep.rows.length, name = names[r.pipeline];
  const bad = rep.rows.filter(x => rep.regressions.includes(x.trust + '/' + x.field));
  const hn = id => state.households.find(h => h.id === id).name;
  const fl = x => state.households.find(h => h.id === x.trust).fields.find(f => f.key === x.field).label;
  const rank = x => bad.includes(x) ? 0 : x.outcome === 'review' ? 1 : x.outcome !== x.baseOutcome ? 2 : 3;
  $('report').innerHTML = `<div class="verdict ${rep.pass ? 'good' : 'bad'}">
      <strong>${name}: ${rep.pass ? 'safe to ship' : 'blocked'}.</strong>
      ${rep.right} of ${total} right (shipped: ${rep.baseRight}), ${rep.review} sent to a person, ${bad.length} newly wrong.
      <div class="hint">Read by: ${esc(r.readBy)}.${r.rejected ? ` ${r.rejected} model reading(s) failed the check and were dropped.` : ''}</div></div>
    ${bad.map(x => `<div class="item"><strong>What broke: ${esc(hn(x.trust))}, ${esc(fl(x))}.</strong>
      Now says <b>${esc(x.got.value)}</b>, verified answer is <b>${esc(x.expected)}</b>.
      <ul class="stack">${[x.got.para, x.base.para].filter((p, i, all) => p && all.indexOf(p) === i).map(p => `<li>${quote(p)}</li>`).join('')}</ul></div>`).join('')}
    <div class="box"><table><thead><tr><th>Case</th><th>Verified</th><th>Shipped</th><th>${name}</th></tr></thead><tbody>
    ${[...rep.rows].sort((a, b) => rank(a) - rank(b)).map(x => `<tr><td>${esc(hn(x.trust))}: ${esc(fl(x))}<div class="hint">${esc(x.why)}</div></td>
      <td>${esc(x.expected)}</td><td>${cell(x.base, x.baseOutcome)}</td><td>${cell(x.got, x.outcome)}</td></tr>`).join('')}
    </tbody></table></div>`;
}

async function refresh() {
  state = await api('/api/state');
  $('shipped').textContent = `Shipped: ${names[state.production]} · ${state.suiteSize} eval cases`;
  $('versions').innerHTML = state.pipelines.map(p => `<li>${esc(p.name)}. ${esc(p.what)}</li>`).join('')
    + `<li>${state.model ? 'Candidates read amendments with a model; code checks each reading.' : 'No model is configured, so candidates read amendments with plain rules.'}</li>`;
  hero(); queue(); households();
}

async function act(button, msg, work) {
  button.disabled = true;
  say(msg, 'Working…');
  try {
    say(msg, await work() || '');
  } catch (e) {
    say(msg, e.message, true);
  } finally {
    button.disabled = false;
  }
}

for (const [id, pipeline] of [['runA', 'apply-ops'], ['runB', 'review-guard']]) {
  $(id).onclick = () => act($(id), 'gatemsg', async () => report(await api('/api/runs', {pipeline})));
}
for (const [id, pipeline] of [['shipA', 'apply-ops'], ['shipB', 'review-guard']]) {
  $(id).onclick = () => act($(id), 'gatemsg', async () => {
    await api('/api/ship', {pipeline});
    $('report').innerHTML = '';
    await refresh();
    return `${names[pipeline]} is now the shipped version. The answer at the top and the review queue below use it.`;
  });
}
$('queue').onsubmit = e => {
  e.preventDefault();
  const form = e.target, data = new FormData(form);
  act(e.submitter, 'reviewmsg', async () => {
    const value = data.get('value').trim();
    await api('/api/reviews', {trust: form.dataset.trust, field: form.dataset.field, value, para: data.get('para')});
    await refresh();
    return `Saved ${value} as a verified case. The suite now has ${state.suiteSize} cases, and every later run is scored on it.`;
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
