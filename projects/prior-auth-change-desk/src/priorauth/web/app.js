'use strict';
const {createElement: h, useState, useEffect, useRef} = React;

const READY = `Member ID: RVB-204817
Request: MRI left knee. CPT: 73721
Dx M23.221
Physical therapy: 8 weeks.
X-ray: done 11/02, no fracture.
Exam: McMurray positive.`;
const SENTENCES = `Member ID: RVB-118303
CPT 73721, M17.11.
She completed 7 weeks of physical therapy.
Radiographs from 10/14 are unremarkable.
Knee locking reported.`;
const TRAP = `Member #: RVB-550912
CPT: 73721
Dx M25.561
Pain began 9 weeks ago. No physical therapy yet.
No locking or instability.`;

const TOUR = [
  ['find', 'Step 1 of 4: the ranking is computed from a logged workflow. Change the monthly volume and see the hours move.'],
  ['try', 'Step 2 of 4: press "Read the note". Each value quotes the note. Then try the trap note.'],
  ['approve', 'Step 3 of 4: sign in as the nurse reviewer to approve. The coordinator is refused.'],
  ['release', 'Step 4 of 4: test v2 and v3. Only a version that passes can be released, and it can be rolled back.'],
];

async function call(path, body, token) {
  const headers = token ? {authorization: 'Bearer ' + token} : {};
  if (body) headers['content-type'] = 'application/json';
  const res = await fetch(path, body ? {method: 'POST', headers, body: JSON.stringify(body)} : {headers});
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(typeof data.detail === 'string' ? data.detail : 'Check the value: ' + (data.detail?.[0]?.msg || res.status));
    err.status = res.status;
    throw err;
  }
  return data;
}

function Tag({ok, yes, no}) {
  return h('span', {className: 'tag ' + (ok ? 'good' : 'bad')}, ok ? yes : no);
}

function App() {
  const [volume, setVolume] = useState('600');
  const [flow, setFlow] = useState(null);
  const [flowError, setFlowError] = useState('');
  const [me, setMe] = useState(null);
  const token = useRef('');
  const [note, setNote] = useState(READY);
  const [useModel, setUseModel] = useState(false);
  const [result, setResult] = useState(null);
  const [message, setMessage] = useState({});
  const [audit, setAudit] = useState([]);
  const [active, setActive] = useState('v1');
  const [report, setReport] = useState(null);
  const [busy, setBusy] = useState(false);
  const [tour, setTour] = useState(-1);

  useEffect(() => {
    const n = Number(volume);
    if (!Number.isInteger(n) || n < 10 || n > 100000) {
      setFlowError('Requests per month must be a whole number from 10 to 100000.');
      return;
    }
    let stale = false;
    call('/api/workflow?per_month=' + n).then(d => { if (!stale) { setFlow(d); setFlowError(''); } })
      .catch(e => { if (!stale) setFlowError(e.message); });
    return () => { stale = true; };
  }, [volume]);

  async function signIn(role) {
    const data = await call('/api/signin', {role, token: token.current});
    token.current = data.token;
    setMe(data.role);
    setAudit(data.audit);
    setActive(data.active);
    return data;
  }
  useEffect(() => { signIn('coordinator').catch(e => setMessage({read: e.message})); }, []);

  async function act(where, work) {
    setBusy(true);
    setMessage({});
    try {
      try {
        await work();
      } catch (e) {
        if (e.status !== 401) throw e;
        await signIn(me || 'coordinator');
        await work();
      }
    } catch (e) {
      setMessage({[where]: e.message});
    }
    setBusy(false);
  }

  const readNote = () => act('read', async () => {
    const data = await call('/api/read', {note, use_model: useModel}, token.current);
    setResult(data);
    setAudit(data.audit);
  });
  const approve = () => act('approve', async () => {
    const data = await call('/api/approve', {note, seen: result.seen}, token.current);
    setAudit(data.audit);
    setMessage({approve: 'Approved. Request ' + data.approved + ' is in the audit log.'});
  });
  const test = v => act('release', async () => setReport(await call('/api/eval?version=' + v)));
  const change = (path, body) => act('release', async () => {
    const data = await call(path, body, token.current);
    setActive(data.active);
    setAudit(data.audit);
    setResult(null);
    setMessage({release: 'Reader in use: ' + data.active + '.'});
  });
  const edit = text => { setNote(text); setResult(null); setMessage({}); };
  const goto = i => {
    setTour(i);
    if (i >= 0) document.getElementById(TOUR[i][0]).scrollIntoView({behavior: 'smooth'});
  };
  const panel = (id, ...kids) => h('section', {id, className: tour >= 0 && TOUR[tour][0] === id ? 'lit' : ''}, ...kids);
  const msg = key => message[key] && h('p', {className: 'msg', role: 'status'}, message[key]);
  const top = flow && flow.steps[0];

  return h('main', null,
    h('h1', null, 'Prior auth change desk'),
    h('p', null, 'Decide which step of a prior authorization workflow to change, try the change on a note, approve it, and release it only when it passes its tests.'),
    h('p', {className: 'note'}, 'All data here is made up: no real patients, plans or clinics. It is not medical advice.'),

    panel('find', h('h2', null, '1. Which step to change'),
      h('label', {className: 'row'}, 'Requests per month',
        h('input', {type: 'number', value: volume, min: 10, max: 100000, onChange: e => setVolume(e.target.value)})),
      flowError && h('p', {className: 'msg', role: 'alert'}, flowError),
      !flow ? h('p', null, 'Loading the case log…') : h('div', null,
        h('p', null, h('strong', null, 'Change first: ' + top.name + '. '), 'About ' + top.saved + ' staff hours a month could be saved.'),
        h('ul', null, flow.steps.map(s => h('li', {key: s.id},
          h('strong', null, s.name), h('br'),
          h('span', {className: 'tag'}, s.action), s.saved + ' of ' + s.hours + ' hours a month',
          h('div', {className: 'note'}, s.minutes + ' min of work, ' + s.wait_hours + ' h waiting, ' + s.sent_back + '% sent back. ' + s.why)))),
        h('p', {className: 'note'}, 'From ' + flow.cases + ' made-up logged cases. The share saved per kind of step is an assumption to test in a pilot.'))),

    panel('try', h('h2', null, '2. Try the new reading step'),
      h('p', {className: 'note'}, 'Request: knee MRI. Edit the note freely. Reader in use: ' + active + '.'),
      h('div', {className: 'row'},
        [['Complete note', READY], ['Written in sentences', SENTENCES], ['Trap note', TRAP]].map(([label, text]) =>
          h('button', {key: label, className: 'alt', onClick: () => edit(text)}, label))),
      h('textarea', {'aria-label': 'Clinic note', value: note, maxLength: 4000, onChange: e => edit(e.target.value)}),
      h('label', {className: 'row'}, h('input', {type: 'checkbox', checked: useModel, onChange: e => setUseModel(e.target.checked)}),
        'Ask a language model (up to 90 s; values not found in the note are thrown out)'),
      h('button', {onClick: readNote, disabled: busy || !me || !note.trim()}, busy ? 'Working…' : 'Read the note'),
      !note.trim() && h('p', {className: 'note'}, 'Paste or choose a note first.'),
      msg('read'),
      result && h('div', null,
        result.warning && h('p', {className: 'msg'}, result.warning),
        h('h3', null, 'Values read by ' + result.reader),
        h('ul', null, result.fields.map(f => h('li', {key: f.name},
          h('strong', null, f.name + ': '),
          f.value || h('span', {className: 'tag bad'}, f.rejected ? 'thrown out, not in the note' : 'not found'),
          f.quote && h('div', null, h('q', null, f.quote))))),
        h('h3', null, 'Coverage criteria, checked by code'),
        h('ul', null, result.checks.map(c => h('li', {key: c.rule}, h(Tag, {ok: c.met, yes: 'met', no: 'not met'}), c.rule))),
        h('h3', null, 'Draft, not sent'),
        h('p', null, result.draft))),

    panel('approve', h('h2', null, '3. A person approves'),
      h('p', {className: 'note'}, 'Each role gets its own signed token (JWT). The server checks it; the model has no token.'),
      h('div', {className: 'row'},
        [['coordinator', 'Intake coordinator'], ['nurse', 'Nurse reviewer']].map(([id, label]) =>
          h('button', {key: id, className: me === id ? '' : 'alt', 'aria-pressed': me === id, onClick: () => act('approve', () => signIn(id))}, 'Sign in: ' + label))),
      h('button', {onClick: approve, disabled: busy || !result || !result.ready}, 'Approve request'),
      !result ? h('p', {className: 'note'}, 'Read a note first.') : !result.ready && h('p', {className: 'note'}, 'A criterion is not met, so there is nothing to approve.'),
      msg('approve'),
      h('h3', null, 'Audit log'),
      audit.length ? h('ul', null, audit.slice(0, 8).map((a, i) => h('li', {key: i}, a.at + ' · ' + a.who + ' ' + a.what)))
        : h('p', {className: 'note'}, 'Nothing yet.')),

    panel('release', h('h2', null, '4. Release only what passes'),
      h('p', {className: 'note'}, 'Twenty labelled notes. Go needs no wrong value and at least 90% of the facts found. Reader in use: ' + active + '.'),
      h('div', {className: 'row'}, ['v1', 'v2', 'v3'].map(v =>
        h('button', {key: v, className: 'alt', onClick: () => test(v)}, 'Test ' + v))),
      report && h('div', null,
        h('p', null, h(Tag, {ok: report.go, yes: 'GO', no: 'NO GO'}), report.version + ': ' + report.about),
        h('p', null, report.recall + '% of facts found, ' + report.wrong.length + ' wrong values.'),
        h('ul', null, report.fields.map(f => h('li', {key: f.field}, f.field + ': ' + f.right + ' of ' + report.cases + ' right'))),
        report.wrong.length > 0 && h('p', {className: 'msg'}, 'Example: note ' + report.wrong[0].case + ', ' + report.wrong[0].field + ' read as “' + report.wrong[0].got + '”, which the note does not support.')),
      h('div', {className: 'row'},
        h('button', {onClick: () => change('/api/release', {version: report.version}), disabled: busy || !report || !report.go || report.version === active},
          'Release tested version'),
        h('button', {className: 'alt', onClick: () => change('/api/rollback', {}), disabled: busy}, 'Roll back')),
      msg('release')),

    h('div', {className: 'tour'}, h('div', null,
      tour < 0 ? h('button', {onClick: () => goto(0)}, 'Start the guided tour') : [
        h('p', {key: 'p', style: {margin: '0 0 6px'}}, TOUR[tour][1]),
        h('div', {key: 'b', className: 'row', style: {margin: 0}},
          h('button', {className: 'alt', disabled: tour === 0, onClick: () => goto(tour - 1)}, 'Back'),
          tour < TOUR.length - 1 ? h('button', {onClick: () => goto(tour + 1)}, 'Next') : null,
          h('button', {className: 'alt', onClick: () => goto(-1)}, 'Close tour'))])));
}

ReactDOM.createRoot(document.getElementById('root')).render(h(App));
