const $ = s => document.querySelector(s);
const el = (tag, props = {}, ...kids) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids);
  return node;
};
const money = n => (n < 0 ? '-$' : '+$') + Math.abs(n).toLocaleString('en-US');
const badge = (text, kind = text) => el('span', { className: 'badge ' + kind.split(' ')[0], textContent: text });
const get = async (url, init) => {
  const res = await fetch(url, init);
  const body = await res.json();
  if (!res.ok) throw new Error(body.error || 'Request failed');
  return body;
};

function findingNode(f) {
  return el('div', { className: 'finding' },
    el('div', {}, badge(f.severity), ' ', el('strong', { textContent: `${f.standard} ${f.title}` })),
    el('p', {}, el('code', { textContent: f.resource })),
    el('p', { textContent: 'Incident behind the rule: ' + f.postMortem }),
    el('p', { textContent: (f.autoFix ? 'Fix: ' : 'Needs a person: ') + f.fix }));
}

function reviewNode(r, actions = []) {
  const counts = `Resources in the plan: ${r.resourceCount}. Estimated cost ${money(r.monthlyDelta)} a month.`;
  const comment = el('pre', { textContent: r.comment });
  return el('div', { className: 'card' },
    el('h2', { textContent: `${r.id === 'pasted' ? '' : r.id + ': '}${r.title}` }),
    el('p', {}, badge(r.verdict), ` ${r.account} / ${r.region}, tier ${r.tier}. ${counts}`),
    el('div', { className: 'row' }, ...actions),
    ...(r.findings.length ? r.findings.map(findingNode)
      : [el('p', { textContent: 'No findings. This change meets every standard the desk checks.' })]),
    el('details', {}, el('summary', { textContent: 'Review comment for the author' }), comment));
}

async function open(id, fixed = false) {
  const r = await get(`api/changes/${id}${fixed ? '?fixed=true' : ''}`);
  document.querySelectorAll('#rows tr').forEach(tr => tr.classList.toggle('sel', tr.dataset.id === id));
  const actions = [];
  if (fixed) {
    actions.push(el('strong', { textContent: 'Preview with automatic fixes applied.' }),
      el('button', { textContent: 'Show original plan', onclick: () => open(id) }));
  } else if (r.findings.some(f => f.autoFix)) {
    actions.push(el('button', { className: 'primary', textContent: 'Apply automatic fixes', onclick: () => open(id, true) }));
  }
  $('#detail').replaceChildren(reviewNode(r, actions));
}

async function load() {
  const queue = await get('api/changes');
  $('#rows').replaceChildren(...queue.map(r => {
    const tr = el('tr', { onclick: () => open(r.id) },
      el('td', {}, el('button', { textContent: `${r.id} ${r.title}` }), el('div', { textContent: r.author })),
      el('td', { textContent: r.account }),
      el('td', {}, badge(r.verdict)),
      el('td', { textContent: r.findings.length }),
      el('td', { textContent: money(r.monthlyDelta) }));
    tr.dataset.id = r.id;
    return tr;
  }));
  await open(queue[0].id);
  const rules = await get('api/standards');
  $('#rules').replaceChildren(...rules.map(s => el('tr', {},
    el('td', {}, el('strong', { textContent: s.id }), ' ', badge(s.severity)),
    el('td', { textContent: s.area }),
    el('td', {}, el('div', { textContent: s.title }), el('small', { textContent: s.postMortem })),
    el('td', { textContent: s.openChanges.join(', ') || 'none' }))));
}

document.querySelectorAll('nav button').forEach(b => b.onclick = () => {
  document.querySelectorAll('nav button').forEach(x => x.classList.toggle('on', x === b));
  document.querySelectorAll('main section').forEach(s => s.hidden = s.id !== b.dataset.view);
});
$('#sample').onclick = async () => { $('#plan').value = JSON.stringify(await get('sample-plan.json'), null, 2); };
$('#run').onclick = async () => {
  try {
    const r = await get(`api/review?account=${$('#account').value}&tier=${$('#tier').value}`
      + `&region=${$('#account').value === 'prod-eu' ? 'eu-central-1' : 'us-east-1'}`,
    { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: $('#plan').value });
    $('#result').replaceChildren(reviewNode(r));
  } catch (e) {
    $('#result').replaceChildren(el('p', { className: 'error', textContent: e.message }));
  }
};
load();
