const $ = id => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids); return n; };
const done = new Set(), met = new Set(), openNotes = new Set();
let examples = {};

async function api(path, body) {
  const r = await fetch(path, body ? { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) } : {});
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(Array.isArray(j.detail) ? j.detail.map(d => `${d.loc.at(-1)}: ${d.msg}`).join('; ') : j.error || `error ${r.status}`);
  return j;
}

function fill(key) {
  const f = $('f').elements;
  for (const [k, v] of Object.entries(examples[key])) if (f[k]) f[k].value = v === null ? '' : String(v);
  $('result').replaceChildren(el('p', { className: 'mute', textContent: 'Press “Check this pilot” to see the verdict.' }));
  $('err').textContent = '';
}

function form() {
  const f = $('f').elements, num = n => f[n].value === '' ? null : Number(f[n].value);
  const out = { decision: f.decision.value, metric: f.metric.value, approval: f.approval.value, use: f.use.value,
    sponsor: f.sponsor.value === 'true', human_review: f.human_review.value === 'true' };
  for (const n of ['baseline', 'target', 'patients', 'smallest_group', 'freshness_weeks', 'weeks']) out[n] = num(n);
  return out;
}

const copyButton = text => {
  const b = el('button', { textContent: 'Copy' });
  b.onclick = () => navigator.clipboard.writeText(text).then(() => { b.textContent = 'Copied'; }, () => { b.textContent = 'Select the text to copy'; });
  return b;
};

async function check() {
  $('err').textContent = '';
  try {
    const r = await api('/api/scope', form());
    const label = { pass: 'OK', fix: 'Fix', stop: 'Stop' }, order = { stop: 0, fix: 1, pass: 2 };
    $('result').replaceChildren(
      el('p', { className: 'verdict ' + r.verdict.split(' ')[0], textContent: r.verdict }),
      el('ul', {}, ...[...r.checks].sort((a, b) => order[a.status] - order[b.status]).map(c => el('li', {},
        el('span', { className: 'tag ' + c.status, textContent: label[c.status] }), ` ${c.title}: ${c.why}`,
        ...(c.fix ? [el('div', { className: 'mute', textContent: 'Do: ' + c.fix })] : [])))),
      el('h3', { textContent: 'Scope sheet to send the client' }), el('pre', { textContent: r.sheet }), copyButton(r.sheet));
    $('result').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  } catch (e) { $('err').textContent = e.message; }
}

async function portfolio() {
  const q = new URLSearchParams([...[...done].map(v => ['done', v]), ...[...met].map(v => ['met', v])]);
  let rows;
  try { rows = await api('/api/portfolio?' + q); }
  catch (e) { $('list').replaceChildren(el('p', { className: 'stop', textContent: 'Could not load: ' + e.message })); return; }
  $('list').replaceChildren(...rows.map(card));
}

function card(r) {
  const act = (text, fn) => { const b = el('button', { textContent: text }); b.onclick = () => { fn(); portfolio(); }; return b; };
  const note = el('details', { open: openNotes.has(r.id) }, el('summary', { textContent: 'Weekly client note' }), el('pre', { textContent: r.note }), copyButton(r.note));
  note.ontoggle = () => note.open ? openNotes.add(r.id) : openNotes.delete(r.id);
  const m = r.metric;
  return el('article', { className: 'card' },
    el('h2', {}, r.client + ' ', el('span', { className: 'tag ' + r.status.split(' ')[0], textContent: r.status })),
    el('p', { textContent: r.pilot }),
    el('p', { className: 'mute', textContent: `${m.name}: ${m.current}${m.unit}, from ${m.baseline} to a target of ${m.target}. Renewal in ${r.renewal_days} days. Sponsor met ${r.quiet_days} days ago.` }),
    ...(r.renewal_flag ? [el('p', { className: 'stop', textContent: 'Renewal at risk: fix this before the renewal talk.' })] : []),
    ...(r.expansion ? [el('p', { className: 'pass', textContent: 'Room to grow: ' + r.expansion })] : []),
    el('ul', {}, ...r.reasons.map(t => el('li', { textContent: t }))),
    el('p', {}, el('strong', { textContent: 'Next: ' }), r.next),
    el('div', { className: 'row' },
      ...r.milestones.filter(x => !x.done).map(x => act(`Mark done: ${x.name}${x.overdue ? ' (late)' : ''}`, () => done.add(x.id))),
      ...(r.quiet_days > 0 ? [act('Log sponsor meeting today', () => met.add(r.id))] : [])),
    note);
}

function tab(name) {
  for (const [t, s] of [['t-scope', 'scope'], ['t-port', 'port']]) { $(t).setAttribute('aria-selected', s === name); $(s).hidden = s !== name; }
  if (name === 'port') return portfolio();
}

const steps = [
  ['scope', 'inputs', 'Start from a client ask. Pick one of the three examples or type your own.'],
  ['scope', 'check', '“Check this pilot” applies the same rules every time: sponsor, measure, patient counts, data age, approval, human review and length.'],
  ['scope', 'result', 'The verdict comes with what to fix first, a week-by-week plan and a sheet you can send the client.'],
  ['port', 'list', 'All engagements, the one in most trouble first, each with its reasons and one next step.'],
  ['port', 'list', 'Mark work done or log a sponsor meeting and the status is worked out again. Open “Weekly client note” for a draft.'],
];
let at = 0;
async function step(i) {
  at = i;
  const [name, target, text] = steps[i];
  await tab(name);
  document.querySelector('.hl')?.classList.remove('hl');
  $(target).classList.add('hl');
  if (target === 'result') await check();
  $(target).scrollIntoView({ block: 'start' });
  $('tour').hidden = false;
  document.body.classList.add('touring');
  $('tour-text').textContent = `${i + 1} of ${steps.length}. ${text}`;
  $('tour-back').disabled = i === 0;
  $('tour-next').textContent = i === steps.length - 1 ? 'Finish' : 'Next';
}
function endTour() { $('tour').hidden = true; document.body.classList.remove('touring'); document.querySelector('.hl')?.classList.remove('hl'); }

$('check').onclick = check;
$('f').onsubmit = e => { e.preventDefault(); check(); };
$('t-scope').onclick = () => tab('scope');
$('t-port').onclick = () => tab('port');
$('start-tour').onclick = () => step(0);
$('tour-next').onclick = () => at === steps.length - 1 ? endTour() : step(at + 1);
$('tour-back').onclick = () => step(at - 1);
$('tour-end').onclick = endTour;

api('/api/meta').then(m => {
  examples = m.examples;
  $('asof').textContent = `As of ${m.today} (a made-up date). Worst first.`;
  for (const [key, e] of Object.entries(examples)) {
    const b = el('button', { textContent: e.label }); b.onclick = () => fill(key); $('examples').append(b);
  }
  fill('typical');
}, e => { $('err').textContent = 'Could not load: ' + e.message; });
