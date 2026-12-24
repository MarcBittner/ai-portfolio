import { createHmac, timingSafeEqual } from 'node:crypto';
import type { Env, Row } from 'money-flow-breaker';
import { z } from 'zod';
import { addBankingDays } from './calendar.js';

/* Two invented companies. Each keeps its own memory, and its list is the truth. */

const MINUTE = 60_000;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;

/** The company understood the request and will not do it. */
export class Refused extends Error {}

export const ReplyShape = z.object({ id: z.string(), status: z.string() });
export type Reply = z.infer<typeof ReplyShape>;

export const EventShape = z.object({
  id: z.string().min(1),
  type: z.enum([
    'charge.succeeded', 'charge.disputed', 'move.executed', 'move.rejected',
    'account.submitted', 'account.needs_document', 'account.approved', 'account.active', 'account.rejected',
    'payout.paid', 'payout.returned',
  ]),
  reference: z.string().min(1),
  object: z.string().min(1),
  at: z.iso.datetime(),
});
export type CompanyEvent = z.infer<typeof EventShape>;

const cents = z.int().positive();
export const ChargeShape = z.strictObject({ reference: z.string(), key: z.string(), cents });
export const MoveShape = z.strictObject({ reference: z.string(), key: z.string(), cents, from: z.enum(['firm', 'portfolio']), to: z.enum(['portfolio', 'account']) });
export const AccountShape = z.strictObject({ reference: z.string(), key: z.string(), student: z.string() });
export const LinkShape = z.strictObject({ reference: z.string(), linkToken: z.string() });
export const PayoutShape = z.strictObject({ reference: z.string(), key: z.string(), cents, bank: z.string() });

type Answer<T> = T | Promise<T>;
interface Searchable {
  /** What do you have under our reference? */
  find(reference: string): Answer<Reply | null>;
  /** Every message about our reference so far, in order, with the ids they were sent with. */
  events(reference: string): Answer<CompanyEvent[]>;
}
export interface Payments extends Searchable {
  charge(o: z.infer<typeof ChargeShape>): Answer<Reply>;
}
export interface Broker extends Searchable {
  move(o: z.infer<typeof MoveShape>): Answer<Reply>;
  openAccount(o: z.infer<typeof AccountShape>): Answer<Reply>;
  linkBank(o: z.infer<typeof LinkShape>): Answer<Reply>;
  payOut(o: z.infer<typeof PayoutShape>): Answer<Reply>;
}

/** How long the companies take. A run against real processes uses shorter times. */
export const NORMAL_PACE = { charge: 2 * MINUTE, dispute: 5 * DAY, move: HOUR, submitted: MINUTE, approved: DAY, active: DAY + 2 * HOUR, paid: 4 * HOUR };
export type Pace = typeof NORMAL_PACE;

type World = Pick<Env, 'now' | 'send' | 'refusesLater'>;
interface Operation {
  id: string;
  kind: 'charge' | 'move' | 'account' | 'link' | 'payout';
  reference: string;
  cents: number;
  from?: string;
  to?: string;
  at: Date;
  first: string;
  events: CompanyEvent[];
}

abstract class Company implements Searchable {
  readonly operations: Operation[] = [];
  constructor(
    protected readonly world: World,
    protected readonly pace: Pace,
    private readonly name: string,
  ) {}

  protected add(o: Omit<Operation, 'id' | 'at' | 'events'>): Operation {
    const op = { ...o, id: `${this.name}-${o.kind}-${this.operations.length + 1}`, at: this.world.now(), events: [] };
    this.operations.push(op);
    return op;
  }
  protected tell(op: Operation, row: string, type: CompanyEvent['type'], at: Date) {
    const event: CompanyEvent = { id: `evt-${op.id}-${op.events.length + 1}`, type, reference: op.reference, object: op.id, at: at.toISOString() };
    op.events.push(event);
    this.world.send({ name: `${row}/${type.replace('.', ' ').replace('_', ' ')}`, about: op.id, at, payload: event });
  }
  protected after = (ms: number) => new Date(this.world.now().getTime() + ms);
  protected past = (op: Operation) => op.events.filter((e) => new Date(e.at) <= this.world.now());
  protected status = (op: Operation) => this.past(op).at(-1)?.type.split('.')[1]!.replace('_', ' ') ?? op.first;
  protected reply = (op: Operation): Reply => ({ id: op.id, status: this.status(op) });

  find(reference: string): Reply | null {
    const op = this.operations.find((o) => o.reference === reference);
    return op ? this.reply(op) : null;
  }
  events(reference: string): CompanyEvent[] {
    return this.operations.filter((o) => o.reference === reference).flatMap(this.past);
  }
  list(): Row[] {
    return this.operations.filter((o) => o.kind !== 'link').map((o) => ({ reference: o.reference, date: o.at.toISOString().slice(0, 10), cents: o.cents, status: this.status(o) }));
  }
}

/** Honours a key for 24 hours, then forgets it. Its search is up to a minute behind. */
export class PaymentCompany extends Company implements Payments {
  static readonly KEY_LIFE = DAY;
  static readonly SEARCH_LAG = MINUTE;
  private readonly keys = new Map<string, Operation>();
  constructor(world: World, pace: Pace = NORMAL_PACE) {
    super(world, pace, 'pay');
  }
  charge(o: z.infer<typeof ChargeShape>): Reply {
    const known = this.keys.get(o.key);
    if (known && this.world.now().getTime() - known.at.getTime() < PaymentCompany.KEY_LIFE) return this.reply(known);
    const op = this.add({ kind: 'charge', reference: o.reference, cents: o.cents, first: 'pending' });
    this.keys.set(o.key, op);
    const disputed = this.world.refusesLater('charge/gift disputed after the portfolio was bought');
    this.tell(op, 'charge', 'charge.succeeded', this.after(this.pace.charge));
    if (disputed) this.tell(op, 'charge', 'charge.disputed', this.after(this.pace.dispute));
    return this.reply(op);
  }
  override find(reference: string): Reply | null {
    const op = this.operations.find((o) => o.reference === reference && this.world.now().getTime() - o.at.getTime() >= PaymentCompany.SEARCH_LAG);
    return op ? this.reply(op) : null;
  }
}

/** Ignores keys. Can be searched by our reference at once. */
export class Brokerage extends Company implements Broker {
  private readonly usedTokens = new Set<string>();
  constructor(world: World, pace: Pace = NORMAL_PACE) {
    super(world, pace, 'brk');
  }
  private gone = (o: Operation) => ['rejected', 'returned'].includes(this.status(o));
  /** What is in the student's portfolio and not already on its way out. */
  portfolio(): number {
    const live = this.operations.filter((o) => !this.gone(o));
    const into = live.filter((o) => o.to === 'portfolio' && this.status(o) === 'executed');
    const out = live.filter((o) => o.from === 'portfolio');
    const sum = (list: Operation[]) => list.reduce((n, o) => n + o.cents, 0);
    return sum(into) - sum(out);
  }
  move(o: z.infer<typeof MoveShape>): Reply {
    // The firm's own account holds the gifts of a whole class, so it does not run dry for one of them.
    if (o.from === 'portfolio') this.needs(o.cents);
    if (o.to === 'account' && !this.operations.some((a) => a.kind === 'account' && this.status(a) === 'active')) throw new Refused('there is no active account');
    const row = o.to === 'portfolio' ? 'buy' : 'handover';
    const op = this.add({ kind: 'move', reference: o.reference, cents: o.cents, from: o.from, to: o.to, first: 'accepted' });
    const rejected = this.world.refusesLater(`${row}/move rejected`);
    this.tell(op, row, rejected ? 'move.rejected' : 'move.executed', this.after(this.pace.move));
    return this.reply(op);
  }
  openAccount(o: z.infer<typeof AccountShape>): Reply {
    const op = this.add({ kind: 'account', reference: o.reference, cents: 0, first: 'accepted' });
    const rejected = this.world.refusesLater('account/account rejected');
    const document = !rejected && this.world.refusesLater('account/document needed');
    this.tell(op, 'account', 'account.submitted', this.after(this.pace.submitted));
    if (rejected) this.tell(op, 'account', 'account.rejected', this.after(this.pace.approved));
    else if (document) this.tell(op, 'account', 'account.needs_document', this.after(this.pace.approved));
    else this.approve(op);
    return this.reply(op);
  }
  private approve(op: Operation) {
    this.tell(op, 'account', 'account.approved', this.after(this.pace.approved));
    this.tell(op, 'account', 'account.active', this.after(this.pace.active));
  }
  /** The student hands the document to the brokerage directly. */
  documentArrives(reference: string) {
    const op = this.operations.find((o) => o.reference === reference && this.status(o) === 'needs document');
    if (op) this.approve(op);
  }
  linkBank(o: z.infer<typeof LinkShape>): Reply {
    if (this.usedTokens.has(o.linkToken)) throw new Refused('this link token was already used');
    this.usedTokens.add(o.linkToken);
    return this.reply(this.add({ kind: 'link', reference: o.reference, cents: 0, first: 'linked' }));
  }
  payOut(o: z.infer<typeof PayoutShape>): Reply {
    if (!this.operations.some((l) => l.kind === 'link' && l.id === o.bank)) throw new Refused('this bank is not linked');
    this.needs(o.cents);
    const op = this.add({ kind: 'payout', reference: o.reference, cents: o.cents, from: 'portfolio', to: 'bank', first: 'accepted' });
    const returned = this.world.refusesLater('handover/payout returned');
    this.tell(op, 'handover', 'payout.paid', this.after(this.pace.paid));
    if (returned) this.tell(op, 'handover', 'payout.returned', addBankingDays(this.world.now(), 2));
    return this.reply(op);
  }
  private needs(amount: number) {
    if (this.portfolio() < amount) throw new Refused('there is not enough money in the portfolio');
  }
}

/* ---- signatures over the raw body ---- */

export const SIGNATURE_LIFE = 5 * MINUTE;
const mac = (secret: string, seconds: string, body: string) => createHmac('sha256', secret).update(`${seconds}.${body}`).digest();

export function sign(secret: string, body: string, now: Date): string {
  const seconds = String(Math.floor(now.getTime() / 1000));
  return `t=${seconds},v1=${mac(secret, seconds, body).toString('hex')}`;
}
export class BadSignature extends Error {}
export function verify(secret: string, body: string, header: string, now: Date): void {
  const m = /^t=(\d{1,12}),v1=([0-9a-f]{64})$/.exec(header);
  if (!m || !timingSafeEqual(mac(secret, m[1]!, body), Buffer.from(m[2]!, 'hex'))) throw new BadSignature('wrong signature');
  if (Math.abs(now.getTime() - Number(m[1]) * 1000) > SIGNATURE_LIFE) throw new BadSignature('signature is too old');
}
