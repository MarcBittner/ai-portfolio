import { NoAnswer } from 'money-flow-breaker';
import type { Process } from 'money-flow-breaker';
import { addBankingDays, isEighteen } from './calendar.js';
import { EventShape, Refused, verify } from './companies.js';
import type { Broker, CompanyEvent, Payments, Reply } from './companies.js';
import type { Db } from './db.js';
import type { Job } from './generated/client.js';
import type { Guards } from './guards.js';
import { post, reverse } from './records.js';
import type { Tx } from './records.js';

/* The flow: gift, portfolio, account, handover. Six outside calls, each of them one job. */

export const GIFT_CENTS = 100_000;
const SECOND = 1000;
const MINUTE = 60 * SECOND;
const DAY = 24 * 60 * MINUTE;

export const NORMAL_TIMING = { lease: 30 * SECOND, retry: 5 * SECOND };

export interface Context {
  db: Db;
  runId: string;
  guards: Guards;
  process: Process;
  payments: Payments;
  broker: Broker;
  secret: string;
  timing?: typeof NORMAL_TIMING;
}

type JobKind = 'charge' | 'buy' | 'account' | 'link' | 'move' | 'payout';
const STEPS: Record<JobKind, { row: string; name: string; call: string; silentFor: number }> = {
  charge: { row: 'charge', name: 'charge', call: 'create the charge', silentFor: 10 * MINUTE },
  buy: { row: 'buy', name: 'purchase', call: 'move the money to the portfolio', silentFor: DAY },
  account: { row: 'account', name: 'account', call: 'open the account', silentFor: 2 * DAY },
  link: { row: 'handover', name: 'bank link', call: 'exchange the bank link token', silentFor: DAY },
  move: { row: 'handover', name: 'move', call: 'move the portfolio to the account', silentFor: DAY },
  payout: { row: 'handover', name: 'payout', call: 'pay out to the bank', silentFor: DAY },
};
const stepOf = (job: Pick<Job, 'kind'>) => STEPS[job.kind as JobKind];

const RANK: Record<string, number> = { todo: 0, asked: 1, accepted: 2, paid: 3, confirmed: 4, failed: 4, refused: 5 };
const ACCOUNT_RANK: Record<string, number> = { submitted: 1, 'needs document': 2, approved: 3, active: 4, rejected: 5 };
/** After this look nobody asks about the charge again. A later dispute is known only from its message. */
const LAST_LOOK_AT_CHARGE = 7 * DAY;
const MAX_FAILURES = 5;
const MAX_SILENT_CHECKS = 5;

const plus = (d: Date, ms: number) => new Date(d.getTime() + ms);

/* ---- clicks ---- */

export interface GiftForm {
  formKey: string;
  student: string;
  bornOn: string;
  timeZone: string;
  finishedOn: string | null;
}

export async function give({ db, runId, guards, process }: Context, form: GiftForm): Promise<void> {
  await db.$transaction(async (tx) => {
    const id = `gift-${(await tx.gift.count({ where: { runId } })) + 1}`;
    const { formKey, ...student } = form;
    const key = guards.sameKey ? formKey : null;
    const { count } = await tx.gift.createMany({ data: [{ runId, id, formKey: key, cents: GIFT_CENTS, ...student }], skipDuplicates: true });
    if (count) await tx.job.create({ data: { runId, giftId: id, kind: 'charge', reference: `${id}/charge`, dueAt: process.now() } });
    await process.saving('charge/save the gift');
  });
  await process.saved('charge/save the gift');
}

export type Choice = { formKey: string; into: 'account' } | { formKey: string; into: 'cash'; linkToken: string };

/** The student chooses. False means "not yet": not 18, not finished, or the portfolio is not there. */
export async function choose({ db, runId, guards, process }: Context, choice: Choice): Promise<boolean> {
  const kind = choice.into === 'account' ? 'account' : 'link';
  const name = `${stepOf({ kind }).row}/save the choice: ${choice.into}`;
  const allowed = await db.$transaction(async (tx) => {
    const gift = await tx.gift.findFirst({ where: { runId }, orderBy: { id: 'asc' } });
    if (!gift || !gift.finishedOn || !isEighteen(gift.bornOn, gift.timeZone, process.now())) return false;
    const ready = await tx.job.count({ where: { runId, giftId: gift.id, kind: 'buy', state: 'confirmed' } });
    if (!ready) return false;
    await tx.job.createMany({
      data: [{ runId, giftId: gift.id, kind, reference: `${gift.id}/${kind}`, formKey: guards.sameKey ? choice.formKey : null, detail: choice.into === 'cash' ? choice.linkToken : null, dueAt: process.now() }],
      skipDuplicates: true,
    });
    await process.saving(name);
    return true;
  });
  if (allowed) await process.saved(name);
  return allowed;
}

/* ---- the worker ---- */

const OPEN = ['todo', 'asked', 'accepted', 'paid'];

/** When a job can next be taken, or null when nothing is planned. */
export function nextDue(jobs: Job[]): Date | null {
  const times = jobs.filter((j) => j.dueAt && OPEN.includes(j.state)).map((j) => Math.max(j.dueAt!.getTime(), j.leaseUntil?.getTime() ?? 0));
  return times.length ? new Date(Math.min(...times)) : null;
}

/** The turn of this worker ran out while it stood still. It may not send any more. */
class TurnIsOver extends Error {}

/** One pass: take a job, call the company, write the answer. The call is never inside a transaction. */
export async function work(ctx: Context): Promise<boolean> {
  const { runId, guards, process } = ctx;
  const timing = ctx.timing ?? NORMAL_TIMING;
  const taken = await take(ctx, timing.lease);
  if (!taken) return false;
  const { job, before } = taken;
  const step = stepOf(job);

  if (before === 'accepted' || before === 'paid') {
    await lookForMessages(ctx, job);
    return true;
  }
  if (job.kind === 'move' && !(await accountIsActive(ctx, job))) return true;
  try {
    let reply: Reply | null = null;
    if (guards.askFirst && before === 'asked') {
      const company = job.kind === 'charge' ? ctx.payments : ctx.broker;
      reply = await process.call(`${step.row}/ask whether it already exists: ${step.name}`, () => company.find(job.reference));
    }
    reply ??= await process.call(`${step.row}/${step.call}`, () => {
      // Checked in the same moment as the request leaves. A worker that stood still stops here.
      if (guards.forwardOnly && process.now() >= job.leaseUntil!) throw new TurnIsOver('its turn is over, so it does not send');
      return send(ctx, job);
    });
    const answer = reply;
    await write(ctx, job, `${step.row}/write the answer down: ${step.name}`, async (tx, own) => {
      if (await own(acceptedData(ctx, job, answer))) await accepted(tx, ctx, job, answer);
    });
  } catch (error) {
    if (error instanceof TurnIsOver) return true;
    if (error instanceof Refused) {
      await write(ctx, job, `${step.row}/write the refusal down: ${step.name}`, async (tx, own) => {
        const done = await own({ state: guards.writeFirst ? 'refused' : 'failed', dueAt: null });
        if (done && guards.writeFirst) await ask(tx, ctx, job, 'refused', `The company said no: ${error.message}`);
      });
      return true;
    }
    if (!(error instanceof NoAnswer)) throw error;
    await write(ctx, job, `${step.row}/plan another try: ${step.name}`, async (tx, own) => {
      const last = job.failures + 1 >= MAX_FAILURES;
      const next = last ? { state: guards.writeFirst ? job.state : 'failed', dueAt: null } : { dueAt: plus(process.now(), timing.retry) };
      if ((await own({ ...next, failures: job.failures + 1 })) && last && guards.writeFirst) await ask(tx, ctx, job, 'silent', 'The company does not answer');
    });
  }
  return true;

  async function take({ db: d }: Context, lease: number) {
    const now = process.now();
    let name = '';
    const result = await d.$transaction(async (tx) => {
      // Raw SQL, because Prisma's query API has no `for update skip locked`: two workers never wait for, or take, the same row.
      const [free] = await tx.$queryRaw<{ seq: number; state: string }[]>`
        select seq, state from jobs
        where run_id = ${runId}::uuid and state in ('todo', 'asked', 'accepted', 'paid')
          and due_at <= ${now} and (lease_until is null or lease_until <= ${now})
        order by due_at, seq limit 1
        for update skip locked`;
      if (!free) return null;
      const intent = guards.writeFirst && free.state === 'todo';
      const claimed = await tx.job.update({
        where: { seq: free.seq },
        data: { leaseUntil: plus(now, lease), leaseBy: process.id, version: { increment: 1 }, ...(intent ? { state: 'asked' } : {}) },
      });
      name = `${stepOf(claimed).row}/${intent ? 'write the request down' : 'take the job'}: ${stepOf(claimed).name}`;
      await process.saving(name);
      return { job: claimed, before: free.state };
    });
    if (result) await process.saved(name);
    return result;
  }
}

function send({ guards, payments, broker }: Context, job: Job): Reply | Promise<Reply> {
  const { reference } = job;
  const key = guards.sameKey ? reference : globalThis.crypto.randomUUID();
  const cents = GIFT_CENTS;
  switch (job.kind as JobKind) {
    case 'charge': return payments.charge({ reference, key, cents });
    case 'buy': return broker.move({ reference, key, cents, from: 'firm', to: 'portfolio' });
    case 'account': return broker.openAccount({ reference, key, student: job.giftId });
    case 'link': return broker.linkBank({ reference, linkToken: job.detail! });
    case 'move': return broker.move({ reference, key, cents, from: 'portfolio', to: 'account' });
    case 'payout': return broker.payOut({ reference, key, cents, bank: job.detail! });
  }
}

type JobChange = Partial<Pick<Job, 'state' | 'dueAt' | 'theirId' | 'failures' | 'silentChecks'>>;

/** Save under this worker's turn. With "only move forward" the write carries the version it was taken with. */
async function write({ db, guards, process }: Context, job: Job, name: string, body: (tx: Tx, own: (data: JobChange) => Promise<boolean>) => Promise<void>) {
  let refused = false;
  await db.$transaction(async (tx) => {
    await body(tx, async (data) => {
      const { count } = await tx.job.updateMany({
        where: { seq: job.seq, ...(guards.forwardOnly ? { version: job.version } : {}) },
        data: { ...data, leaseUntil: null, leaseBy: null, version: { increment: 1 } },
      });
      refused = count === 0;
      return !refused;
    });
    if (!refused) await process.saving(name);
  });
  if (refused) process.note(`${process.id}'s write is refused: the job has moved on without it`);
  else await process.saved(name);
}

const acceptedData = ({ guards, process }: Context, job: Job, reply: Reply): JobChange => ({
  theirId: reply.id,
  ...(job.kind === 'link'
    ? { state: 'confirmed', dueAt: null }
    : { state: 'accepted', dueAt: guards.askWhenSilent ? plus(process.now(), stepOf(job).silentFor) : null }),
});

/** The company has taken the request. The charge is posted later, when its message says the money is there. */
async function accepted(tx: Tx, { runId, process }: Context, job: Job, reply: Reply) {
  const { reference, giftId } = job;
  const cents = GIFT_CENTS;
  const now = process.now();
  if (job.kind === 'buy') await post(tx, runId, now, { from: 'our pot', to: 'portfolio', cents, reference, memo: 'Portfolio bought' });
  if (job.kind === 'move') await post(tx, runId, now, { from: 'portfolio', to: 'student account', cents, reference, memo: 'Portfolio handed over' });
  if (job.kind === 'payout') await post(tx, runId, now, { from: 'portfolio', to: 'student bank', cents, reference, memo: 'Paid out to the bank' });
  if (job.kind === 'link') await tx.job.create({ data: { runId, giftId, kind: 'payout', reference: reference.replace('/link', '/payout'), detail: reply.id, dueAt: now } });
}

/** The brokerage can stop an account at any time, so our newest status decides, not the job. */
async function accountIsActive(ctx: Context, job: Job): Promise<boolean> {
  const { db, runId, guards, process } = ctx;
  const gift = await db.gift.findUniqueOrThrow({ where: { runId_id: { runId, id: job.giftId } } });
  if (gift.accountStatus === 'active') return true;
  await write(ctx, job, 'handover/wait for the account', async (tx, own) => {
    const last = job.silentChecks + 1 >= MAX_SILENT_CHECKS;
    const mine = await own({ silentChecks: job.silentChecks + 1, dueAt: last || !guards.askWhenSilent ? null : plus(process.now(), DAY) });
    if (mine && last && guards.askWhenSilent) await ask(tx, ctx, job, 'silent', 'The account is not active');
  });
  return false;
}

/** No message came in time, or it is time for the last look at money that could still come back. */
async function lookForMessages(ctx: Context, job: Job) {
  const { db, process } = ctx;
  const step = stepOf(job);
  const company = job.kind === 'charge' ? ctx.payments : ctx.broker;
  let events: CompanyEvent[];
  try {
    events = await process.call(`${step.row}/ask for missed messages: ${step.name}`, () => company.events(job.reference));
  } catch (error) {
    if (!(error instanceof NoAnswer)) throw error;
    events = [];
  }
  const known = job.state === 'paid' ? ['charge.succeeded', 'payout.paid'] : [];
  for (const event of events) if (!known.includes(event.type)) await useEvent(ctx, event);
  const now = await db.job.findUniqueOrThrow({ where: { seq: job.seq } });
  if (now.version !== job.version) return;
  if (job.state === 'paid' && events.length) {
    await write(ctx, job, `${step.row}/nothing came back: ${step.name}`, async (_tx, own) => void (await own({ state: 'confirmed', dueAt: null })));
    return;
  }
  await write(ctx, job, `${step.row}/plan another look: ${step.name}`, async (tx, own) => {
    const last = job.silentChecks + 1 >= MAX_SILENT_CHECKS;
    const mine = await own({ silentChecks: job.silentChecks + 1, dueAt: last ? null : plus(process.now(), DAY) });
    if (mine && last) await ask(tx, ctx, job, 'silent', 'The company has not decided for days');
  });
}

/* ---- messages ---- */

/** Body and signature exactly as they arrived. False asks the company to send it again later. */
export async function receive(ctx: Context, body: string, signature: string): Promise<boolean> {
  verify(ctx.secret, body, signature, ctx.process.now());
  return useEvent(ctx, EventShape.parse(JSON.parse(body)));
}

async function useEvent(ctx: Context, event: CompanyEvent): Promise<boolean> {
  const { db, runId, guards, process } = ctx;
  const [company, what] = event.type.split('.') as [string, string];
  let name = '';
  const taken = await db.$transaction(async (tx) => {
    const [job] = await tx.$queryRaw<Job[]>`
      select seq, run_id as "runId", gift_id as "giftId", kind, state, reference, form_key as "formKey", detail, their_id as "theirId", due_at as "dueAt",
             lease_until as "leaseUntil", lease_by as "leaseBy", version, failures, silent_checks as "silentChecks"
      from jobs where run_id = ${runId}::uuid and reference = ${event.reference} order by seq desc limit 1 for update`;
    if (!job) return false;
    if (guards.messageOnce) {
      const { count } = await tx.message.createMany({ data: [{ runId, eventId: event.id, type: event.type, at: process.now() }], skipDuplicates: true });
      if (!count) return true;
    }
    if (!(await applyEvent(tx, ctx, job, event))) {
      // Its predecessor has not arrived. Forget that this one was seen, so it can come again.
      await tx.message.deleteMany({ where: { runId, eventId: event.id } });
      return false;
    }
    name = `${stepOf(job).row}/use the message: ${company} ${what.replace('_', ' ')}`;
    await process.saving(name);
    return true;
  });
  if (name) await process.saved(name);
  return taken;
}

async function applyEvent(tx: Tx, ctx: Context, found: Job, event: CompanyEvent): Promise<boolean> {
  const { runId, guards, process } = ctx;
  const now = process.now();
  const { reference, giftId } = found;
  let job = found;
  const set = async (data: JobChange) => {
    job = await tx.job.update({ where: { seq: job.seq }, data: { ...data, leaseUntil: null, leaseBy: null, version: { increment: 1 } } });
  };
  const forward = (state: string) => !guards.forwardOnly || RANK[state]! > RANK[job.state]!;

  // The message can be faster than the answer, or the answer was lost. Either way the request did arrive.
  if (guards.writeFirst && (job.state === 'todo' || job.state === 'asked')) {
    const reply = { id: event.object, status: event.type };
    await set(acceptedData(ctx, job, reply));
    await accepted(tx, ctx, job, reply);
  }

  switch (event.type) {
    case 'charge.succeeded':
      await post(tx, runId, now, { from: 'donor', to: 'our pot', cents: GIFT_CENTS, reference, memo: 'Gift received' });
      if (forward(guards.askWhenSilent ? 'paid' : 'confirmed')) {
        // The donor's bank can still take it back, and that message can be lost too. So the charge is looked at once more.
        await set(guards.askWhenSilent ? { state: 'paid', dueAt: plus(now, LAST_LOOK_AT_CHARGE) } : { state: 'confirmed', dueAt: null });
        await tx.job.create({ data: { runId, giftId, kind: 'buy', reference: `${giftId}/buy`, dueAt: now } });
      }
      return true;

    case 'move.executed':
      if (forward('confirmed')) await set({ state: 'confirmed', dueAt: null });
      return true;

    case 'payout.paid':
      if (!guards.askWhenSilent) {
        if (forward('confirmed')) await set({ state: 'confirmed', dueAt: null });
      } else if (forward('paid')) {
        await set({ state: 'paid', dueAt: plus(addBankingDays(new Date(event.at), 2), 60 * MINUTE) });
      }
      return true;

    case 'account.submitted':
    case 'account.needs_document':
    case 'account.approved':
    case 'account.active':
    case 'account.rejected': {
      const status = event.type.split('.')[1]!.replace('_', ' ');
      const gift = await tx.gift.findUniqueOrThrow({ where: { runId_id: { runId, id: giftId } } });
      if (guards.forwardOnly && gift.accountStatus && ACCOUNT_RANK[status]! <= ACCOUNT_RANK[gift.accountStatus]!) return true;
      await tx.gift.update({ where: { runId_id: { runId, id: giftId } }, data: { accountStatus: status } });
      if (status === 'active') {
        await set({ state: 'confirmed', dueAt: null });
        await tx.job.create({ data: { runId, giftId, kind: 'move', reference: `${giftId}/move`, dueAt: now } });
      } else if (guards.writeFirst && status === 'rejected') {
        await set({ state: 'refused', dueAt: null });
        await ask(tx, ctx, job, 'refused', 'The brokerage rejected the account');
      } else {
        await set({ dueAt: guards.askWhenSilent && status !== 'needs document' ? plus(now, stepOf(job).silentFor) : null });
        if (guards.writeFirst && status === 'needs document') await ask(tx, ctx, job, 'document', 'The brokerage needs a document');
      }
      return true;
    }

    case 'move.rejected':
    case 'payout.returned': {
      if (!guards.writeFirst) return true; // Nothing here knows which request this undoes.
      if (!forward('refused')) return true;
      await reverse(tx, runId, now, reference, event.type === 'payout.returned' ? 'The bank sent it back' : 'The brokerage rejected it');
      await set({ state: 'refused', dueAt: null });
      if (event.type === 'payout.returned') await ask(tx, ctx, job, 'returned', 'The payout came back');
      else await ask(tx, ctx, job, 'refused', 'The brokerage rejected the move');
      return true;
    }

    case 'charge.disputed': {
      if (!guards.writeFirst) return true;
      if (!(await reverse(tx, runId, now, reference, "The donor's bank took the gift back"))) return false;
      await set({ state: 'refused', dueAt: null });
      const { count: stopped } = await tx.job.updateMany({ where: { runId, giftId, kind: 'buy', state: 'todo' }, data: { state: 'held', dueAt: null } });
      await ask(tx, ctx, job, stopped ? 'unbought' : 'dispute', stopped ? 'Gift disputed before the portfolio was bought' : 'Gift disputed after the portfolio was bought');
      return true;
    }
  }
}

/* ---- questions for a person ---- */

type QuestionKind = 'dispute' | 'unbought' | 'returned' | 'refused' | 'silent' | 'document';
const QUESTIONS: Record<QuestionKind, { who: string; facts: (job: Job) => string[]; actions: { id: string; label: string }[] }> = {
  dispute: {
    who: 'a person in the office',
    facts: () => ["The donor's bank took 1,000.00 back from us.", 'The student already has the portfolio. Nothing was taken from the student.'],
    actions: [{ id: 'cover', label: 'Cover it from our reserve' }, { id: 'contest', label: "Claim it back from the donor's bank" }],
  },
  unbought: {
    who: 'a person in the office',
    facts: () => ["The donor's bank took 1,000.00 back from us.", 'The portfolio was not bought yet.'],
    actions: [{ id: 'cover', label: 'Cover it from our reserve' }, { id: 'cancel', label: 'Cancel the gift' }],
  },
  returned: {
    who: 'the student',
    facts: () => ['The bank did not accept the account number.', 'The 1,000.00 is back in the portfolio.'],
    actions: [{ id: 'corrected', label: 'Send corrected number' }],
  },
  refused: {
    who: 'a person in the office',
    facts: (job) => [`Request: ${job.reference}.`, 'The company did not do it, and no money has moved because of it.'],
    actions: [{ id: 'again', label: 'Ask again with a new request' }],
  },
  silent: {
    who: 'a person in the office',
    facts: (job) => [`Request: ${job.reference}.`, 'We asked several times and do not know the result.'],
    actions: [{ id: 'look', label: 'Look again now' }],
  },
  document: {
    who: 'the student',
    facts: () => ['The brokerage stopped the check until it has the document.', 'The portfolio is untouched.'],
    actions: [{ id: 'sent', label: 'The document is sent' }],
  },
};

async function ask(tx: Tx, { runId, process }: Context, job: Job, kind: QuestionKind, title: string) {
  const { who, facts, actions } = QUESTIONS[kind];
  const question = { runId, key: `${kind}:${job.reference}`, jobSeq: job.seq, who, title, facts: facts(job), actions, at: process.now() };
  await tx.question.createMany({ data: [question], skipDuplicates: true });
}

/** A person decides. An answered question cannot be answered again. */
export async function answer({ db, runId, process }: Context, key: string, action: string): Promise<{ kind: string; reference: string }> {
  const now = process.now();
  const kind = key.split(':')[0] as QuestionKind;
  if (!QUESTIONS[kind]?.actions.some((a) => a.id === action)) throw new Error('This question has no such action.');
  return db.$transaction(async (tx) => {
    const { count } = await tx.question.updateMany({ where: { runId, key, answer: null }, data: { answer: action } });
    if (!count) throw new Error('This question is not open.');
    const { jobSeq } = await tx.question.findUniqueOrThrow({ where: { runId_key: { runId, key } } });
    const job = await tx.job.findUniqueOrThrow({ where: { seq: jobSeq } });
    const own = { cents: GIFT_CENTS, reference: `own/${job.reference}` };
    if (action === 'cover') await post(tx, runId, now, { from: 'reserve', to: 'our pot', ...own, memo: 'Covered from our reserve' });
    if (action === 'contest') await post(tx, runId, now, { from: 'claim at the donor bank', to: 'our pot', ...own, memo: "Claimed back from the donor's bank" });
    if (kind === 'unbought') {
      await tx.job.updateMany({ where: { runId, giftId: job.giftId, kind: 'buy', state: 'held' }, data: action === 'cover' ? { state: 'todo', dueAt: now } : { state: 'cancelled' } });
    }
    if (action === 'corrected' || action === 'again') {
      const again = action === 'corrected' ? 'link' : job.kind;
      const n = (await tx.job.count({ where: { runId, giftId: job.giftId, kind: again } })) + 1;
      const detail = again === 'link' ? `link-token-${n}` : job.detail;
      if (again === 'account') await tx.gift.update({ where: { runId_id: { runId, id: job.giftId } }, data: { accountStatus: null } });
      await tx.job.create({ data: { runId, giftId: job.giftId, kind: again, reference: `${job.giftId}/${again}-${n}`, detail, dueAt: now } });
    }
    if (action === 'look') await tx.job.update({ where: { seq: job.seq }, data: { dueAt: now, silentChecks: 0, failures: 0 } });
    if (action === 'sent') await tx.job.update({ where: { seq: job.seq }, data: { dueAt: plus(now, stepOf(job).silentFor) } });
    return { kind, reference: job.reference };
  });
}
