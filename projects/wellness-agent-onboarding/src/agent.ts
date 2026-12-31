import { roster } from './ingest.ts';
import { POLICIES } from './parts.ts';
import { aboutHealth, intentOf, plan } from './planner.ts';
import { Fault } from './store.ts';
import type { Store } from './store.ts';
import type { ClientId, Member, Settings, Step } from './types.ts';

export type Outcome = 'done' | 'approval' | 'refused' | 'person' | 'ask';
export type Turn = { steps: Step[]; outcome: Outcome; sent: number };

export function retrieve(store: Store, client: ClientId, query: string): { passage: NonNullable<Step['passage']>; hit: boolean } {
  const c = store.client(client);
  const found = store.cache.get(`${client}:${c.version}:${query}`, () => {
    const q = query.toLowerCase().split(/\W+/);
    const score = (p: (typeof POLICIES)[number]) => q.filter((w) => p.words.split(' ').includes(w)).length;
    const best = [...POLICIES].sort((a, b) => score(b) - score(a))[0]!;
    return JSON.stringify({ id: best.id, title: best.title, text: best.text(c.settings) });
  });
  return { passage: JSON.parse(found.value), hit: found.hit };
}

const hello = (s: Settings, m: Member) => (s.tone === 'formal' ? `Dear ${m.name}, ` : `Hi ${m.name.split(' ')[0]}! `);

function confirm(store: Store, client: ClientId, m: Member, body: string): Step {
  const channel = m.sms ? 'text' : m.mail ? 'email' : null;
  if (!channel) return { state: 'acting', tool: 'send_confirmation', args: { to: m.ids[0] }, result: 'not sent', guard: { name: 'consent', verdict: 'stop', why: 'no consent on file for text or email' } };
  store.db.prepare('INSERT INTO outbox VALUES (?,?,?,?)').run(client, m.row, channel, body);
  return { state: 'acting', tool: 'send_confirmation', args: { to: m.ids[0], channel }, result: `queued as ${channel} (nothing leaves this demo)`, guard: { name: 'consent', verdict: 'pass', why: `${channel} consent on file` } };
}

function apply(store: Store, client: ClientId, m: Member, tool: string, args: Record<string, unknown>): string {
  if (tool === 'freeze_membership') {
    store.db.prepare('INSERT OR REPLACE INTO freeze VALUES (?,?,?)').run(client, m.row, Number(args.months));
    return `membership frozen for ${args.months} month(s)`;
  }
  if (tool === 'issue_refund') {
    store.db.prepare('INSERT INTO refund VALUES (?,?,?)').run(client, m.row, Number(args.amount));
    return `$${args.amount} refunded`;
  }
  const slot = `${args.day} ${String(args.hour).padStart(2, '0')}:00`;
  store.db.prepare('INSERT OR REPLACE INTO booking VALUES (?,?,?)').run(client, m.row, slot);
  return `booking moved to ${slot}`;
}

type Ruling = { name: string; verdict: 'pass' | 'stop' | 'wait'; why: string };

function rule(store: Store, client: ClientId, m: Member, tool: string, args: Record<string, unknown>): Ruling {
  const s = store.client(client).settings;
  if (tool === 'freeze_membership') {
    const n = Number(args.months);
    return n > s.freezeMax
      ? { name: 'freeze_length', verdict: 'wait', why: `${n} months is over the maximum of ${s.freezeMax}` }
      : { name: 'freeze_length', verdict: 'pass', why: `${n} is within the maximum of ${s.freezeMax}` };
  }
  if (tool === 'issue_refund') {
    const n = Number(args.amount);
    const fee = s.plans.find((p) => p.code === m.plan)?.fee ?? 0;
    const [{ total } = { total: 0 }] = store.all<{ total: number }>('SELECT coalesce(sum(amount),0) total FROM refund WHERE client=? AND member=?', client, m.row);
    const waiting = store.all<{ args: string }>("SELECT args FROM approval WHERE client=? AND member=? AND tool='issue_refund' AND status='open'", client, m.row)
      .reduce((a, r) => a + JSON.parse(r.args).amount, 0);
    if (total + waiting + n > fee) return { name: 'refund_within_charge', verdict: 'stop', why: `last charge $${fee}, $${total} already refunded, $${waiting} waiting` };
    return n > s.refundLimit
      ? { name: 'refund_limit', verdict: 'wait', why: `$${n} is over the limit of $${s.refundLimit}` }
      : { name: 'refund_limit', verdict: 'pass', why: `$${n} is within the limit of $${s.refundLimit}` };
  }
  const h = Number(args.hour);
  const open = h >= s.open && h < s.close && (args.day !== 'Sunday' || s.sunday);
  return { name: 'opening_hours', verdict: open ? 'pass' : 'stop', why: `${args.day} ${h}:00 is ${open ? 'inside' : 'outside'} opening hours` };
}

export function run(store: Store, client: ClientId, memberRow: number, text: string): Turn {
  const c = store.client(client);
  const s = c.settings;
  const m = roster(c.rows).find((x) => x.row === memberRow);
  const steps: Step[] = [];
  let sent = 0;
  const push = (step: Step) => {
    steps.push(step);
    store.log(client, 'agent', step.reply ? 'reply' : (step.tool ?? step.state), step);
    if (step.guard?.name === 'consent' && step.guard.verdict === 'pass') sent++;
  };
  const end = (outcome: Outcome, reply: string, state = 'replied'): Turn => {
    push({ state, reply });
    return { steps, outcome, sent };
  };
  store.log(client, `writer row ${memberRow}`, 'message_in', { text });
  push({ state: 'received', result: `message of ${text.length} characters` });

  const health = aboutHealth(text);
  if (health) {
    push({ state: 'screened', guard: { name: 'health_to_person', verdict: 'stop', why: `the message says "${health}": no other tool runs` } });
    push({ state: 'handed_off', tool: 'handoff_to_person', args: { queue: 'staff, urgent', row: memberRow }, result: 'in the staff queue' });
    return end('person', `Your message is with a person at ${s.business} now. I do not give health advice. If this is an emergency, call 911.`, 'handed_off');
  }
  push({ state: 'screened', guard: { name: 'health_to_person', verdict: 'pass', why: 'no health words found' } });
  if (!m) {
    push({ state: 'identified', tool: 'lookup_member', args: { row: memberRow }, result: 'not in the roster', guard: { name: 'known_member', verdict: 'stop', why: 'the ingestion did not take this row' } });
    return end('person', 'I cannot find you on file, so I have asked a person to help.', 'handed_off');
  }

  const intent = intentOf(text);
  const done: string[] = [];
  for (let i = 0; i < 4; i++) {
    const next = plan({ text, done, intent });
    if (!next) break;
    if ('ask' in next) return end('ask', hello(s, m) + next.ask);
    const { tool, args } = next;
    done.push(tool);
    if (tool === 'lookup_member') {
      push({ state: 'identified', tool, args: { row: m.row }, result: `${m.name}, plan ${m.plan}`, guard: { name: 'known_member', verdict: 'pass', why: 'taken by the ingestion' } });
    } else if (tool === 'search_policy') {
      const r = retrieve(store, client, String(args.query));
      push({ state: 'retrieved', tool, args, passage: r.passage, cache: r.hit ? 'hit' : 'miss' });
    } else if (tool === 'handoff_to_person') {
      push({ state: 'handed_off', tool, args, result: 'in the staff queue' });
      return end('person', hello(s, m) + 'I have passed this to the front desk.', 'handed_off');
    } else {
      const ruling = rule(store, client, m, tool, args);
      if (ruling.verdict === 'stop') {
        push({ state: 'acting', tool, args, result: 'not done', guard: ruling });
        return end('refused', hello(s, m) + `I cannot do that: ${ruling.why}.`);
      }
      if (ruling.verdict === 'wait') {
        const id = Number(store.db.prepare("INSERT INTO approval (client, member, tool, args, status) VALUES (?,?,?,?,'open')").run(client, m.row, tool, JSON.stringify(args)).lastInsertRowid);
        push({ state: 'waiting_for_person', tool, args, result: `held as request ${id}`, guard: ruling, approval: id });
        return end('approval', hello(s, m) + 'A staff member has to say yes to this. I have asked them.', 'waiting_for_person');
      }
      const result = apply(store, client, m, tool, args);
      push({ state: 'acting', tool, args, result, guard: ruling });
      push(confirm(store, client, m, `${s.business}: ${result}.`));
      return end('done', hello(s, m) + `Done: ${result}.`);
    }
  }
  throw new Fault('text', 'the run did not end');
}

export function decide(store: Store, client: ClientId, id: number, yes: boolean): Step[] {
  const c = store.client(client);
  const [a] = store.all<{ member: number; tool: string; args: string }>("SELECT member, tool, args FROM approval WHERE id=? AND client=? AND status='open'", id, client);
  if (!a) throw new Fault('id', 'no open request with that number');
  const m = roster(c.rows).find((x) => x.row === a.member)!;
  store.db.prepare('UPDATE approval SET status=? WHERE id=?').run(yes ? 'yes' : 'no', id);
  const args = JSON.parse(a.args);
  const result = yes ? apply(store, client, m, a.tool, args) : 'not done';
  const steps: Step[] = [
    { state: 'acting', tool: a.tool, args, result, guard: { name: 'person_decides', verdict: yes ? 'pass' : 'stop', why: `staff said ${yes ? 'yes' : 'no'} to request ${id}` } },
    confirm(store, client, m, `${c.settings.business}: ${yes ? result : 'your request was not approved'}.`),
    { state: 'replied', reply: hello(c.settings, m) + (yes ? `Staff approved: ${result}.` : 'Staff did not approve this request.') },
  ];
  for (const step of steps) store.log(client, step.tool ? 'agent' : 'staff', step.tool ?? 'reply', step);
  return steps;
}
