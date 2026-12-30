const $ = (s) => document.querySelector(s);
const el = (tag, text, cls) => {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
};
const settings = () => `version=${$('#version').value}&size=${$('#size').value}`;
const get = async (url, into) => {
  const r = await fetch(url);
  if (r.ok) return r.json();
  into.replaceChildren(el('p', r.status === 422 ? 'Type a question of 3 to 300 characters.' : 'That did not work. Try again.', 'alarm'));
  return null;
};
let price = 3;
let last = null;

function cost() {
  const out = $('#cost');
  if (out && last) out.textContent = `$${(last.context_tokens * price / 1e6 * 1000).toFixed(3)} per 1,000 such questions`;
}

async function ask() {
  const box = $('#answer');
  const a = await get(`/api/ask?q=${encodeURIComponent($('#q').value)}&${settings()}`, box);
  if (!a) return;
  last = a;
  box.replaceChildren();
  for (const c of a.claims) {
    const d = el('div', undefined, c.source ? 'claim' : 'claim none');
    d.append(el('p', c.text));
    if (c.document) {
      d.append(el('p', `Source: ${c.title}, chunk ${c.source}, sentence ${c.sentence + 1}. ${c.grounded ? 'The quote matches the source word for word.' : 'The quote does not match its source.'}`, 'note'));
      const det = el('details');
      det.append(el('summary', 'Show the passage'));
      const p = el('p', undefined, 'doc');
      c.document.forEach((s, i) => p.append(el(i === c.sentence ? 'mark' : 'span', s), ' '));
      det.append(p);
      d.append(det);
    } else if (c.source) d.append(el('p', `Source: ${c.source}`, 'note'));
    box.append(d);
  }
  const trace = el('details');
  trace.id = 'trace';
  trace.append(el('summary', `How the agent worked: ${a.searches} search(es)`));
  const ol = el('ol');
  for (const s of a.steps) {
    const li = el('li', s.thought);
    if (s.action) li.append(el('br'), el('code', s.action), el('br'), el('span', `→ ${s.observation}`, 'note'));
    ol.append(li);
  }
  trace.append(ol);
  const meter = el('p', `${a.ms} ms on the server. A language model would be sent about ${a.context_tokens} tokens of context. At $`, 'note');
  const input = el('input');
  input.type = 'number';
  input.min = 0;
  input.step = 0.5;
  input.value = price;
  input.setAttribute('aria-label', 'Price in dollars per million input tokens');
  input.style.width = '5em';
  input.oninput = () => { price = Number(input.value) || 0; cost(); };
  const out = el('span');
  out.id = 'cost';
  meter.append(input, ' per million input tokens: ', out, '.');
  box.append(trace, meter);
  cost();
}

const table = (head, rows) => {
  const t = el('table');
  for (const [i, row] of [head, ...rows].entries()) {
    const tr = el('tr');
    row.forEach((v) => tr.append(el(i ? 'td' : 'th', v)));
    t.append(tr);
  }
  return t;
};

async function evaluate() {
  const box = $('#eval');
  const r = await get(`/api/eval?${settings()}`, box);
  if (!r) return;
  const names = { keyword: 'Keyword (BM25)', vector: 'Vector', hybrid: 'Hybrid' };
  box.replaceChildren(table(['Search', 'Right chunk first', 'In first three'], Object.entries(r.rates).map(([m, v]) => [names[m], `${v.first}%`, `${v.top3}%`])));
  const misses = r.rows.filter((x) => x.hybrid !== 1);
  const det = el('details');
  det.append(el('summary', `Questions hybrid search did not rank first: ${misses.length} of ${r.questions}`));
  for (const m of misses) det.append(el('p', `"${m.question}" (${m.kind}). Expected ${m.expected} ${m.hybrid ? `It came at place ${m.hybrid}.` : 'It was not in the first three.'}`, 'note'));
  box.append(det);
}

async function drift() {
  const box = $('#driftout');
  const r = await get(`/api/drift?size=${$('#size').value}`, box);
  if (!r) return;
  box.replaceChildren(el('p', r.alarm ? `Alarm: the search got worse. ${r.lost.length} questions lost their first place.` : `No alarm. ${r.lost.length} question(s) lost first place.`, r.alarm ? 'alarm' : 'calm'),
    table(['Hybrid search', 'First batch', 'After second batch'], [['Right chunk first', `${r.before.first}%`, `${r.after.first}%`], ['In first three', `${r.before.top3}%`, `${r.after.top3}%`]]));
  for (const l of r.lost) box.append(el('p', `"${l.question}" now gets ${l.now_first} first.`, 'note'));
}

$('#form').onsubmit = (e) => { e.preventDefault(); ask(); };
$('#run').onclick = evaluate;
$('#drift').onclick = drift;
for (const q of ['When is my Lumen payment irreversible?', 'What happens if Harbor price feeds disagree?', 'Who is the CEO of Harbor?']) {
  const b = el('button', q, 'quiet');
  b.type = 'button';
  b.onclick = () => { $('#q').value = q; ask(); };
  $('#examples').append(b);
}

const tour = [
  ['#s-ask', 'Press Ask. The question has two parts: one is answered from a document, one from the price table. Open the passage or the agent\'s steps below the answer.'],
  ['#s-setup', 'Change the documents or the chunk size, then ask again.'],
  ['#s-eval', 'Run the test questions to see how often each kind of search finds the right source.'],
  ['#s-drift', 'Compare the two batches to see which questions broke. Try chunk sizes 1 and 3.'],
];
let at = 0;
function show() {
  document.querySelectorAll('.spot').forEach((n) => n.classList.remove('spot'));
  const [sel, text] = tour[at];
  $('#tour').hidden = false;
  $(sel).classList.add('spot');
  $(sel).scrollIntoView({ behavior: 'smooth', block: 'start' });
  $('#tour-text').textContent = `${at + 1} of ${tour.length}. ${text}`;
  $('#tour-next').textContent = at === tour.length - 1 ? 'Finish' : 'Next';
}
function close() {
  $('#tour').hidden = true;
  document.querySelectorAll('.spot').forEach((n) => n.classList.remove('spot'));
}
$('#tour-start').onclick = () => { at = 0; show(); };
$('#tour-next').onclick = () => { if (at === tour.length - 1) close(); else { at += 1; show(); } };
$('#tour-close').onclick = close;
