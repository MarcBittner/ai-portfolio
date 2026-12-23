const $ = (id) => document.getElementById(id);

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function rows(id, data, cells, empty) {
  const body = $(id);
  body.replaceChildren();
  for (const item of data) {
    const tr = el('tr');
    for (const [value, cls] of cells(item)) tr.append(el('td', value, cls));
    body.append(tr);
  }
  if (!data.length) {
    const td = el('td', empty);
    td.colSpan = 4;
    body.append(el('tr'));
    body.lastChild.append(td);
  }
}

function render(s) {
  $('count').textContent = `(${s.findings.filter((f) => !f.done).length} open)`;
  const cards = $('findings');
  cards.replaceChildren();
  for (const f of s.findings) {
    const card = el('article', undefined, f.done ? 'done' : '');
    card.append(el('h3', f.title), el('p', `${f.time} · ${f.identity} · ${f.kind.replace('_', ' ').toLowerCase()}`, 'meta'), el('p', f.evidence));
    const button = el('button', f.done ? `Done: ${f.action}` : f.action);
    button.disabled = f.done;
    button.onclick = () => post(`/api/respond?finding=${encodeURIComponent(f.id)}`);
    card.append(button);
    cards.append(card);
  }
  rows('timeline', [...s.timeline].reverse(), (e) => [[e.time], [e.identity], [e.what],
    [e.outcome, e.outcome === 'Allowed' ? '' : 'denied']]);
  rows('posture', s.posture, (p) => [[p.severity, p.severity === 'High' ? 'denied' : ''], [p.identity], [p.problem], [p.fix]]);
  rows('audit', s.audit, (a) => [[String(a.number)], [a.time], [a.text], [a.hash, 'hash']], 'Nothing yet. Apply a response.');
  $('rules').failures.value = s.rules.failures;
  $('rules').hosts.value = s.rules.hosts;
  $('advance').disabled = s.advanced;
}

async function call(url, options) {
  const response = await fetch(url, options);
  const body = await response.json();
  if (!response.ok) throw new Error(body.error);
  return body;
}

async function show(target, work) {
  try {
    await work();
  } catch (error) {
    $(target).textContent = error.message;
  }
}

const post = (url) => show('status', async () => {
  $('status').textContent = '';
  render(await call(url, { method: 'POST' }));
});

$('advance').onclick = async () => {
  await post('/api/advance');
  const denied = document.querySelectorAll('#timeline .denied').length;
  $('status').textContent = `Five new events. ${denied} denied by your responses.`;
};
$('reset').onclick = () => {
  $('verified').textContent = '';
  $('replayed').textContent = '';
  post('/api/reset');
};
$('rules').onsubmit = (event) => {
  event.preventDefault();
  post(`/api/rules?${new URLSearchParams(new FormData(event.target))}`);
};
const verify = (query) => show('verified', async () => {
  $('verified').textContent = (await call(`/api/verify${query}`, { method: 'POST' })).message;
});
$('verify').onclick = () => verify('');
$('tamper').onclick = () => verify('?tamper=1');
$('replay').onsubmit = (event) => {
  event.preventDefault();
  $('replayed').textContent = 'Running…';
  show('replayed', async () => {
    const r = await call(`/api/replay?${new URLSearchParams(new FormData(event.target))}`, { method: 'POST' });
    $('replayed').textContent = `${r.events.toLocaleString()} events on ${r.threads} threads in ${r.seconds} s `
      + `(${r.perSecond.toLocaleString()} per second). ${r.findings} findings, `
      + (r.identical ? 'identical to the single-thread run.' : 'DIFFERENT from the single-thread run.');
  });
};

show('status', async () => render(await call('/api/state')));
