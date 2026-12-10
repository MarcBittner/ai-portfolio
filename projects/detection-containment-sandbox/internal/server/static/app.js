const $ = id => document.getElementById(id);
// Event fields are attacker-controlled, so everything goes in as text, never as HTML.
function el(tag, text, cls) {
  const n = document.createElement(tag);
  if (text != null) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}
async function api(path, body, method = 'POST') {
  const res = await fetch(path, { method, body: body && JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || 'request failed');
  return data;
}
const get = path => api(path, null, 'GET');
const clock = s => `02:${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
let cases = [], current;

function show(c) {
  current = c;
  [...$('cases').children].forEach(b => b.classList.toggle('on', b.dataset.id === c.id));
  $('alerts').replaceChildren(...c.alerts.map(a => {
    const d = el('div', null, 'alert');
    d.append(el('b', a.severity.toUpperCase() + ' ', a.severity), el('span', a.summary), el('br'),
      el('small', `${a.rule} · ATT&CK ${a.technique} · evidence ${a.evidence.join(', ')}`));
    return d;
  }));
  $('facts').replaceChildren(...c.facts.map(f => {
    const li = el('li');
    li.append(el('code', f.about), el('span', ' ' + f.fact));
    return li;
  }));
  const evidence = new Set(c.alerts.flatMap(a => a.evidence));
  $('timeline').replaceChildren(...c.timeline.map(e => {
    const tr = el('tr', null, evidence.has(e.id) ? 'hit' : '');
    tr.append(el('td', clock(e.at)), el('td', e.id), el('td', e.source), el('td', e.action),
      el('td', Object.entries(e.fields).map(([k, v]) => `${k}=${v}`).join('  ')));
    return tr;
  }));
  $('plan').replaceChildren(el('small', 'Nothing has been run. Pick one of the buttons.'));
}

function showPlan(caseID, p) {
  const out = [el('p', p.note)];
  const list = el('ol');
  p.steps.forEach(s => {
    const li = el('li');
    li.append(el('b', s.allowed ? 'ALLOWED ' : 'REFUSED ', s.allowed ? 'good' : 'bad'), el('code', `${s.tool} ${s.target}`),
      el('br'), el('small', s.allowed ? (s.why || s.note) : s.note));
    list.append(li);
  });
  out.push(list, el('h3', 'What the attacker tries next, replayed against the sandbox'));
  const moves = el('ul');
  p.moves.forEach(m => moves.append(el('li', `${m.stopped ? 'Stopped' : 'Still works'}: ${m.what}`, m.stopped ? 'good' : 'bad')));
  out.push(moves, el('p', p.services.map(s => `${s.name}: ${s.up ? 'up' : 'DOWN'}`).join(' · ')),
    el('div', p.contained ? 'Contained' : 'Not contained', 'verdict ' + (p.contained ? 'good' : 'bad')));
  const approve = el('button', 'Approve and run the allowed steps');
  approve.disabled = !p.steps.some(s => s.allowed);
  const log = el('pre');
  log.hidden = true;
  approve.onclick = async () => {
    approve.disabled = true;
    const steps = p.steps.map(({ tool, target, why }) => ({ tool, target, why }));
    try {
      const r = await api(`/api/approve/${caseID}`, { steps, digest: p.digest });
      log.textContent = `Approved plan ${r.digest} (simulated)\n` + r.ran.map(s => 'ran  ' + s).join('\n') +
        `\nrefused steps not run: ${r.refused}\nincident contained: ${r.contained ? 'yes' : 'no'}`;
    } catch (e) {
      log.textContent = e.message;
    }
    log.hidden = false;
  };
  out.push(approve, log);
  $('plan').replaceChildren(...out);
}

for (const [id, by] of [['ask', 'model'], ['playbook', 'playbook'], ['hijacked', 'hijacked']]) {
  $(id).onclick = async () => {
    const b = $(id), caseID = current.id;
    b.disabled = true;
    $('plan').replaceChildren(el('small', by === 'model' ? 'Asking the model. The free model can take a minute or two; if it does not answer, the Go playbook does.' : 'Rehearsing…'));
    try {
      const p = await api(`/api/plan/${caseID}/${by}`);
      if (current.id === caseID) showPlan(caseID, p);
    } catch (e) {
      $('plan').replaceChildren(el('p', e.message, 'bad'));
    }
    b.disabled = false;
  };
}

$('eval').onclick = async () => {
  const r = await get('/api/eval');
  const t = el('table');
  r.classes.forEach(c => {
    const tr = el('tr');
    tr.append(el('td', c.class), el('td', `${c.passed}/${c.cases}`, c.passed === c.cases ? 'good' : 'bad'));
    t.append(tr);
  });
  $('evalout').replaceChildren(t, el('p', r.passed ? 'Gate passed' : r.failures.join('; '), r.passed ? 'good' : 'bad'));
};

(async () => {
  cases = await get('/api/cases');
  cases.forEach(c => {
    const b = el('button', c.title, 'ghost');
    b.dataset.id = c.id;
    b.onclick = () => show(c);
    $('cases').append(b);
  });
  show(cases[0]);
  const { rules, changes } = await get('/api/rules');
  [...rules, { name: 'Unit tests', file: 'rules_test.go' }].forEach(r => {
    const b = el('button', r.name, 'ghost');
    b.onclick = async () => {
      $('source').textContent = `// ${r.file}\n` + (await get('/api/source/' + r.file)).source;
      $('source').hidden = false;
    };
    $('rules').append(b);
  });
  changes.forEach(c => {
    const b = el('button', c.title, 'ghost');
    b.onclick = async () => {
      const g = await api('/api/gate/' + c.id);
      $('gate').replaceChildren(el('div', g.reason, 'verdict ' + (g.merge ? 'good' : 'bad')),
        el('p', `${g.change}: false alerts ${g.falseBefore} → ${g.falseAfter}` + (g.missed.length ? `. Would miss: ${g.missed.join(', ')}` : '')));
    };
    $('changes').append(b);
  });
})();
