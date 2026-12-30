const h = React.createElement;
const { useState, useEffect, useRef } = React;
const money = (n) => '$' + n.toLocaleString('en-US');

const TOUR = [
  ['records', 'Three systems spell the same customers differently. They are joined by email domain or name. One invoice could not be matched: link it.', 'Link it'],
  ['actions', 'Each card is work that falls between two systems. As a coordinator, try to approve the $7,400 invoice. The policy refuses it.', 'Try as coordinator'],
  ['actions', 'Switch to the finance manager and approve it. One write goes back to accounting.', 'Approve as finance'],
  ['events', 'The service desk reports a finished job by webhook. It is sent twice; the second copy changes nothing.', 'Send it twice'],
  ['audit', 'Every step, accepted or refused, is in a log where each entry is chained to the one before.', null],
];

function App() {
  const [state, setState] = useState(null);
  const [role, setRole] = useState('coordinator');
  const [step, setStep] = useState(0);
  const [error, setError] = useState('');
  const [minutes, setMinutes] = useState(15);
  const ops = useRef([]);

  async function run(added) {
    const next = added === null ? [] : ops.current.concat(added);
    ops.current = next;
    try {
      const r = await fetch('/api/replay', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ops: next }) });
      const body = await r.json();
      if (!r.ok) throw new Error(body.reason);
      setState(body); setError('');
    } catch (e) {
      ops.current = next.slice(0, next.length - (added || []).length);
      setError('That did not go through: ' + e.message);
    }
  }
  useEffect(() => { run([]); }, []);
  if (!state) return h('main', null, error || 'Loading…');

  const act = (op, a, as) => run([{ op, action: a, role: as || role }]);
  const hook = () => run([{ op: 'event', id: 'evt-9001', job: 'JOB-104' }, { op: 'event', id: 'evt-9001', job: 'JOB-104' }]);
  const doStep = () => {
    if (step === 0) run([{ op: 'link', record: 'INV-208', customer: 'C3', role: 'coordinator' }]);
    if (step === 1) { setRole('coordinator'); act('approve', 'invoice-JOB-101', 'coordinator'); }
    if (step === 2) { setRole('finance'); act('approve', 'invoice-JOB-101', 'finance'); }
    if (step === 3) hook();
  };
  const go = (n) => { setStep(n); document.getElementById(TOUR[n][0]).scrollIntoView({ behavior: 'smooth' }); };
  const panel = (id, title, ...kids) => h('section', { id, className: step >= 0 && TOUR[step][0] === id ? 'on' : '' }, h('h2', null, title), ...kids);
  const last = state.audit[state.audit.length - 1];
  const num = (v, label) => h('div', { className: 'card' }, h('b', null, v), label);

  return h('main', null,
    h('h1', null, 'One operating record'),
    h('p', null, 'A made-up commercial repair company keeps customers in a CRM, money in accounting and work in a service desk. This joins them, finds the work that falls in the gaps, and writes nothing until the right person approves.'),
    h('p', { className: 'muted' }, 'All names and figures are invented. The three systems are stand-ins inside this demo; nothing is sent. Drafts come from fixed rules, not a language model.'),
    h('div', { className: 'row' },
      h('label', null, 'Acting as ', h('select', { value: role, onChange: (e) => setRole(e.target.value) },
        h('option', { value: 'coordinator' }, 'Coordinator'), h('option', { value: 'finance' }, 'Finance manager'))),
      h('button', { onClick: () => { setRole('coordinator'); setStep(0); run(null); } }, 'Start over'),
      step < 0 && h('button', { onClick: () => go(0) }, 'Guided tour')),
    error && h('p', { className: 'no', role: 'alert' }, error),
    last && h('p', { className: last.ok ? 'muted' : 'no', role: 'status' }, 'Last step: ' + last.text),

    panel('impact', 'Effect so far',
      h('div', { className: 'nums' },
        num(state.impact.waiting, 'waiting for a person'), num(state.impact.decided, 'decided'),
        num(money(state.impact.invoiced), 'found and invoiced'), num(state.impact.held, 'reminders held back'),
        num(state.impact.decided * minutes, 'minutes saved (estimate)')),
      h('label', { className: 'muted' }, 'Assumed minutes by hand per item: ',
        h('select', { value: minutes, onChange: (e) => setMinutes(+e.target.value) }, [5, 10, 15, 30].map((m) => h('option', { key: m, value: m }, m))))),

    panel('records', 'Joined customer records',
      state.unmatched.map((u) => h('div', { key: u.id, className: 'card' },
        h('span', { className: 'tag warn' }, 'needs a person'), ' ', u.id + ' "' + u.typed + '" ' + money(u.amount) + ' (' + u.email + ') matches no customer. ',
        h('button', { className: 'go', onClick: () => run([{ op: 'link', record: u.id, customer: 'C3', role }]) }, 'Link to Juniper Veterinary Group'))),
      h('div', { className: 'grid' }, state.customers.map((c) => h('details', { key: c.id, className: 'card' },
        h('summary', null, h('strong', null, c.name), ' · ' + c.records.length + ' records'),
        h('ul', null, c.records.map((r) => h('li', { key: r.system + r.id }, r.system + ' ' + r.id + ' "' + r.typed + '" (' + r.how + ')'))))))),

    panel('actions', 'Proposed actions',
      h('p', { className: 'muted' }, 'Policy: anything over ' + money(state.finance_over) + ' needs the finance manager.'),
      h('div', { className: 'grid' }, state.actions.map((a) => h('div', { key: a.id, className: 'card ' + a.status },
        h('span', { className: 'tag' + (a.needs === 'finance' ? ' warn' : '') }, a.needs === 'finance' ? 'finance approval' : 'coordinator'), ' ', h('strong', null, a.name),
        h('div', null, a.title), h('div', { className: 'muted' }, a.why),
        h('details', null, h('summary', null, 'Draft and system change'), h('p', null, a.draft), h('p', { className: 'muted' }, a.write)),
        a.status === 'waiting'
          ? h('div', { className: 'row' },
              h('button', { className: 'go', onClick: () => act('approve', a.id) }, 'Approve'),
              h('button', { onClick: () => act('reject', a.id) }, 'Reject'))
          : h('strong', null, a.status === 'done' ? 'Approved and written' : 'Rejected, nothing written'))))),

    panel('events', 'Integrations',
      h('p', null, state.open_jobs.length ? 'Open job: ' + state.open_jobs.map((j) => j.id + ' ' + j.work + ' for ' + j.typed + ' (' + money(j.value) + ')').join('; ') : 'JOB-104 is done. Its invoice is now among the proposed actions.'),
      h('button', { onClick: hook }, 'Send "job done" webhook twice'),
      h('h2', { style: { marginTop: 12 } }, 'Writes back to the systems'),
      state.writes.length ? h('ul', null, state.writes.map((w) => h('li', { key: w.key }, w.text + ' ', h('code', null, 'key ' + w.key)))) : h('p', { className: 'muted' }, 'None yet. Approve an action.')),

    panel('audit', 'Audit log',
      state.audit.length
        ? h(React.Fragment, null,
            h('p', { className: 'muted' }, state.chain_ok ? 'Chain checked: every entry matches the one before.' : 'Chain broken.'),
            h('ul', null, state.audit.map((e) => h('li', { key: e.n, className: e.ok ? '' : 'no' }, e.who + ': ' + e.text + ' ', h('code', null, e.hash)))))
        : h('p', { className: 'muted' }, 'Empty. Every step you take is listed here.')),

    step >= 0 && h('div', { className: 'tour' }, h('div', null,
      h('p', null, 'Step ' + (step + 1) + ' of ' + TOUR.length + '. ' + TOUR[step][1]),
      h('div', { className: 'row' },
        TOUR[step][2] && h('button', { onClick: doStep }, TOUR[step][2]),
        step < TOUR.length - 1 ? h('button', { onClick: () => go(step + 1) }, 'Next') : h('button', { onClick: () => setStep(-1) }, 'Finish tour'),
        step < TOUR.length - 1 && h('button', { onClick: () => setStep(-1) }, 'Close tour')))));
}

ReactDOM.createRoot(document.getElementById('root')).render(h(App));
