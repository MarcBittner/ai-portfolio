const $ = id => document.getElementById(id);
const review = {
  idempotency: 'Review catch: a retry needs an idempotency key, because a timeout does not mean the batch failed.',
  correctness: 'Review catch: save the checkpoint after the channel confirms, not before the send.',
  privacy: 'Review catch: read opt-outs at send time, and send removals for people already uploaded.',
  concurrency: 'Review catch: version the rule, drop late batches and remove who no longer matches.',
};

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

const num = n => n.toLocaleString('en-US');

async function run(repair) {
  const body = {
    audience: $('audience').value, destination: $('destination').value, worker: $('worker').value,
    timeout: $('timeout').checked, crash: $('crash').checked, optOut: $('optOut').checked,
    ruleChange: $('ruleChange').checked, repair,
  };
  const res = await fetch('/api/runs', { method: 'POST', body: JSON.stringify(body) });
  const r = await res.json();
  if (!res.ok) { $('headline').textContent = r.error; return; }

  const wrong = (r.desired - r.inSync) + (r.holds - r.inSync);
  let line = `The channel holds ${num(r.holds)} people and should hold ${num(r.desired)}. `;
  line += wrong ? `${num(wrong)} are wrong.` : 'They match.';
  if (r.repaired) line += ` Repair added ${num(r.repaired.added)} and removed ${num(r.repaired.removed)}.`;
  $('headline').textContent = line;
  $('repair').disabled = wrong === 0;

  $('checks').replaceChildren(...r.checks.map(c => {
    const box = el('section', undefined, c.pass ? 'check' : 'check fail');
    box.append(el('h3', c.name), el('p', c.pass ? 'PASS' : 'FAIL', 'verdict'), el('p', c.says));
    if (!c.pass) box.append(el('p', 'For example: ' + c.sample.join(', '), 'catch'));
    box.append(el('p', review[c.id], 'catch'));
    return box;
  }));
  $('funnel').replaceChildren(...r.funnel.map(s => {
    const tr = el('tr');
    tr.append(el('td', s.label), el('td', num(s.left)));
    return tr;
  }));
  $('log').replaceChildren(...r.log.map(l => el('li', l)));
}

function fill(select, options) {
  select.replaceChildren(...options.map(o => new Option(o.name, o.id)));
}

$('form').addEventListener('submit', e => { e.preventDefault(); run(false); });
$('repair').addEventListener('click', () => run(true));
$('form').addEventListener('change', () => { $('repair').disabled = true; });

(async () => {
  const options = await (await fetch('/api/options')).json();
  fill($('audience'), options.audiences);
  fill($('destination'), options.destinations);
  await run(false);
  const src = await (await fetch('/api/source')).json();
  $('src-draft').textContent = src.draft;
  $('src-reviewed').textContent = src.reviewed;
})();
