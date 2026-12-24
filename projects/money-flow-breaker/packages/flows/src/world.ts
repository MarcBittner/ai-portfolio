import { randomBytes, randomUUID } from 'node:crypto';
import { defineFlow, formatCents, isUndone } from 'money-flow-breaker';
import type { Flow, Problem, Process, Question, Row, World } from 'money-flow-breaker';
import { isEighteen } from './calendar.js';
import { Brokerage, NORMAL_PACE, PaymentCompany, sign } from './companies.js';
import { sharedConnections } from './db.js';
import type { Connection, Connections, Db } from './db.js';
import type { Job } from './generated/client.js';
import { answer, choose, GIFT_CENTS, give, nextDue, receive, work } from './flow.js';
import type { Context, GiftForm } from './flow.js';
import type { Guards } from './guards.js';
import { isFinished, ourRows, tell } from './records.js';

export const ROWS = [
  { id: 'charge', title: 'Charge the gift' },
  { id: 'buy', title: 'Buy the portfolio' },
  { id: 'account', title: "Open the student's account" },
  { id: 'handover', title: 'Hand it over' },
];

/** The student turns 18 on Friday 12 March 2027 in Denver. */
export const STUDENT: GiftForm = { formKey: 'gift-form', student: 'Sample student', bornOn: '2009-03-12', timeZone: 'America/Denver', finishedOn: '2027-03-01' };
const CHOICE_AT = new Date('2027-03-12T16:00:00Z');
/** 23:30 on the evening before in Denver. In UTC it is already the birthday. */
const TOO_EARLY = new Date('2027-03-12T06:30:00Z');

export interface GiftFlowOptions {
  connections?: Connections;
  /** Keep the rows after the run, under this browser. */
  keep?: { browserId: string; runId: string; caseId: string; answers: string[] };
}

export interface GiftView {
  told: { text: string; done: string | null };
  ours: Row[];
  questions: Question[];
  finished: boolean;
}

/** What our own records say. The companies are not asked here. */
export async function ownView(db: Db, runId: string): Promise<GiftView> {
  const [gift, jobs, entries, questions] = [
    await db.gift.findFirst({ where: { runId }, orderBy: { id: 'asc' } }),
    await db.job.findMany({ where: { runId }, orderBy: { seq: 'asc' } }),
    await db.entry.findMany({ where: { runId }, orderBy: { seq: 'asc' } }),
    await db.question.findMany({ where: { runId }, orderBy: { at: 'asc' } }),
  ];
  const first = jobs.filter((j) => j.giftId === gift?.id);
  return {
    told: tell(first, questions, gift?.accountStatus ?? null),
    ours: ourRows(entries, jobs, gift?.accountStatus ?? null),
    questions: questions
      .filter((q) => !q.answer)
      .map((q) => ({ key: q.key, who: q.who, title: q.title, facts: q.facts as string[], actions: q.actions as Question['actions'] })),
    finished: isFinished(first),
  };
}

export const giftFlow = (name: string, guards: Guards, options: GiftFlowOptions = {}): Flow =>
  defineFlow({
    name,
    scenarios: ['account', 'cash'],
    rows: ROWS,
    async open(env): Promise<World> {
      const connections = options.connections ?? sharedConnections();
      const { keep } = options;
      const runId = keep?.runId ?? randomUUID();
      const payments = new PaymentCompany(env, NORMAL_PACE);
      const broker = new Brokerage(env, NORMAL_PACE);
      const secret = randomBytes(16).toString('hex');
      const own = new Map<string, Connection>();
      const reader = connections.take();
      const { db } = reader;
      await db.run.create({ data: { id: runId, browserId: keep?.browserId ?? null, caseId: keep?.caseId ?? '', guards, answers: keep?.answers ?? [] } });

      // The jobs as they were after the last commit. Read again when something may have changed them.
      let jobs: Promise<Job[]> | null = null;
      const readJobs = () => (jobs = db.job.findMany({ where: { runId }, orderBy: { seq: 'asc' } }));
      /** Each process works on its own connection. A process that dies in the middle never gives it back: `drop` kills it. */
      const as = async <T>(process: Process, step: (ctx: Context) => Promise<T>): Promise<T> => {
        const connection = connections.take();
        own.set(process.id, connection);
        jobs = null;
        try {
          return await step({ db: connection.db, runId, guards, process, payments, broker, secret });
        } finally {
          own.delete(process.id);
          connection.giveBack();
        }
      };
      const theirs = () => [...payments.list(), ...broker.list()];

      return {
        due: async () => nextDue(await (jobs ?? readJobs())),
        work: (worker) => as(worker, work),
        async receive(process, payload) {
          const body = JSON.stringify(payload);
          return as(process, (ctx) => receive(ctx, body, sign(secret, body, env.now())));
        },
        clicks: [
          { name: 'charge/give 1,000.00', at: env.now(), do: (page) => as(page, (ctx) => give(ctx, STUDENT)) },
          env.scenario === 'account'
            ? { name: 'account/open my account', at: CHOICE_AT, tooEarly: TOO_EARLY, do: (page) => as(page, (ctx) => choose(ctx, { formKey: 'choice', into: 'account' })) }
            : { name: 'handover/pay me out', at: CHOICE_AT, tooEarly: TOO_EARLY, do: (page) => as(page, (ctx) => choose(ctx, { formKey: 'choice', into: 'cash', linkToken: 'link-token-1' })) },
        ],
        async answer(page, text) {
          const at = text.lastIndexOf('=');
          const { kind, reference } = await as(page, (ctx) => answer(ctx, text.slice(0, at), text.slice(at + 1)));
          if (kind === 'document') broker.documentArrives(reference);
        },
        view: async () => ({ ...(await ownView(db, runId)), theirs: theirs() }),
        async glance() {
          const now = await readJobs();
          return { told: tell(now.filter((j) => j.giftId === now[0]?.giftId), [], null), theirs: theirs() };
        },
        rules: () => rules(db, runId, payments, broker),
        async drop(process) {
          await own.get(process.id)?.kill();
          own.delete(process.id);
        },
        async close() {
          if (!keep) await db.run.deleteMany({ where: { id: runId } });
          reader.giveBack();
        },
      };
    },
  });

/** What must hold at the end of every run, checked against the companies' own memory. */
export async function rules(db: Db, runId: string, payments: PaymentCompany, broker: Brokerage): Promise<Problem[]> {
  const problems: Problem[] = [];
  const refs = (list: Row[]) => [...new Set(list.map((r) => r.reference))];
  const sum = (list: { cents: number }[]) => list.reduce((n, o) => n + o.cents, 0);
  const charges = payments.list();
  if (sum(charges) > GIFT_CENTS) problems.push({ verdict: 'twice', says: `The donor was charged ${formatCents(sum(charges))}.`, about: refs(charges) });
  const live = broker.list().filter((r) => !isUndone(r.status));
  const kinds = (kind: string) => live.filter((r) => r.reference.includes(`/${kind}`));
  if (sum(kinds('buy')) > GIFT_CENTS) problems.push({ verdict: 'twice', says: `The brokerage put ${formatCents(sum(kinds('buy')))} into the portfolio of one student.`, about: refs(kinds('buy')) });
  const out = sum(kinds('move')) + sum(kinds('payout'));
  if (out > GIFT_CENTS) problems.push({ verdict: 'twice', says: `The student got ${formatCents(out)}.`, about: refs([...kinds('move'), ...kinds('payout')]) });
  if (kinds('account').length > 1) problems.push({ verdict: 'twice', says: `The brokerage has ${kinds('account').length} accounts for one student.`, about: refs(kinds('account')) });

  const [gift, jobs, entries] = [
    await db.gift.findFirst({ where: { runId }, orderBy: { id: 'asc' } }),
    await db.job.findMany({ where: { runId }, orderBy: { seq: 'asc' } }),
    await db.entry.findMany({ where: { runId } }),
  ];
  if (isFinished(jobs) && jobs.at(-1)!.state === 'confirmed') {
    if (sum(charges) !== GIFT_CENTS) problems.push({ verdict: 'lost', says: `The run is finished, and the donor was charged ${formatCents(sum(charges))}.` });
    if (out < GIFT_CENTS) problems.push({ verdict: 'false "done"', says: `The run is finished, and the student got ${formatCents(out)}.` });
  }
  const lines = new Map<string, number[]>();
  for (const e of entries) lines.set(e.movement, [...(lines.get(e.movement) ?? []), e.cents]);
  if ([...lines.values()].some((l) => l.length !== 2 || l[0]! + l[1]! !== 0)) problems.push({ verdict: 'lost', says: 'Our records do not balance to zero.' });
  const moved = broker.operations.filter((o) => o.from === 'portfolio' || o.kind === 'account' || o.kind === 'link');
  if (gift && moved.some((o) => !gift.finishedOn || !isEighteen(gift.bornOn, gift.timeZone, o.at))) {
    problems.push({ verdict: 'lost', says: 'Something moved before the student was 18 and had finished the program.' });
  }
  return problems;
}
