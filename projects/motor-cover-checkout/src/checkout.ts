import { createHmac } from 'node:crypto';
import type { Pool, PoolClient } from 'pg';
import { tx } from './db';
import { assertMove, MAX_ISSUE_ATTEMPTS, quotes, Refused, verified } from './domain';
import { cancelPolicy, charge, InsurerUnavailable, issuePolicy, refund, type Delivery } from './sim';
import type { Board, Fault, Order, OrderEvent, Status } from './types';

const FAULTS: Fault[] = ['none', 'webhook_twice', 'webhook_lost', 'insurer_timeout', 'insurer_down'];

interface Row {
  id: string;
  status: Status;
  insurer: string;
  premium_cents: number;
  issue_attempts: number;
}

function text(value: unknown, pattern: RegExp, message: string): string {
  const s = typeof value === 'string' ? value.trim() : '';
  if (!pattern.test(s)) throw new Refused(400, message);
  return s;
}

export class Checkout {
  constructor(
    private readonly pool: Pool,
    private readonly secret: string,
  ) {}

  private async log(c: Pool | PoolClient, orderId: string, actor: OrderEvent['actor'], message: string, requestId: string): Promise<void> {
    await c.query('INSERT INTO order_events (order_id, actor, message, request_id) VALUES ($1, $2, $3, $4)', [orderId, actor, message, requestId]);
    console.log(JSON.stringify({ requestId, orderId, actor, message }));
  }

  private async locked(c: PoolClient, orderId: string): Promise<Row> {
    const { rows } = await c.query('SELECT id, status, insurer, premium_cents, issue_attempts FROM orders WHERE id = $1 FOR UPDATE', [orderId]);
    if (!rows[0]) throw new Refused(404, 'No such order.');
    return rows[0];
  }

  private async move(c: PoolClient, row: Row, to: Status, policyNo: string | null = null): Promise<void> {
    assertMove(row.status, to);
    await c.query('UPDATE orders SET status = $2, policy_no = $3 WHERE id = $1', [row.id, to, policyNo]);
    row.status = to;
  }

  /** The id comes from the browser, so a double click or a retried request makes one order. */
  async createOrder(input: Record<string, unknown>, requestId: string): Promise<string> {
    const id = text(input.id, /^[a-z0-9-]{8,40}$/, 'Order id is missing.');
    const buyer = text(input.buyer, /^[\p{L}][\p{L} .'-]{1,59}$/u, 'Enter the driver name.');
    const plate = text(input.plate, /^[A-Za-z]{1,3} ?\d{1,4} ?[A-Za-z]?$/, 'Enter a plate such as WXY 4821.').toUpperCase();
    const quote = quotes(Number(input.carValue), Number(input.claimFreeYears)).find((q) => q.insurer === input.insurer);
    if (!quote) throw new Refused(400, 'Choose one of the quoted insurers.');
    const { rows } = await this.pool.query('SELECT count(*)::int AS n FROM orders');
    if (rows[0].n >= 500) throw new Refused(429, 'The demo is full. Press Reset sample data.');
    await tx(this.pool, async (c) => {
      const made = await c.query(
        `INSERT INTO orders (id, buyer, plate, insurer, kind, premium_cents, status) VALUES ($1,$2,$3,$4,$5,$6,'QUOTED') ON CONFLICT (id) DO NOTHING`,
        [id, buyer, plate, quote.insurer, quote.kind, quote.premiumCents],
      );
      if (made.rowCount) await this.log(c, id, 'buyer', `Chose ${quote.insurer}, ${quote.kind.toLowerCase()}. Price fixed by the server.`, requestId);
    });
    return id;
  }

  /** Stand-in identity provider. Only a hash and the last four digits are kept. */
  async checkIdentity(orderId: string, idNumber: unknown, requestId: string): Promise<void> {
    const digits = text(typeof idNumber === 'string' ? idNumber.replace(/[ -]/g, '') : '', /^\d{12}$/, 'The ID number has 12 digits.');
    await tx(this.pool, async (c) => {
      const row = await this.locked(c, orderId);
      if (row.status !== 'QUOTED') return;
      await c.query('UPDATE orders SET id_hash = $2, id_last4 = $3 WHERE id = $1', [
        orderId,
        createHmac('sha256', this.secret).update(digits).digest('hex'),
        digits.slice(-4),
      ]);
      const review = digits.endsWith('0000');
      await this.move(c, row, review ? 'ID_REVIEW' : 'ID_CHECKED');
      await this.log(c, orderId, 'id-check', review ? 'Could not match the ID automatically. Sent to a person.' : 'Identity matched. ID number stored only as a hash.', requestId);
    });
  }

  async approveIdentity(orderId: string, requestId: string): Promise<void> {
    await tx(this.pool, async (c) => {
      const row = await this.locked(c, orderId);
      if (row.status !== 'ID_REVIEW') throw new Refused(409, 'This order is not waiting for review.');
      await this.move(c, row, 'ID_CHECKED');
      await this.log(c, orderId, 'id-check', 'A reviewer approved the identity.', requestId);
    });
  }

  async pay(orderId: string, fault: unknown, requestId: string): Promise<void> {
    if (!FAULTS.includes(fault as Fault)) throw new Refused(400, 'Unknown fault.');
    const row = await tx(this.pool, async (c) => {
      const r = await this.locked(c, orderId);
      if (r.status === 'QUOTED' || r.status === 'ID_REVIEW') throw new Refused(409, 'Check identity before taking money.');
      if (r.status === 'ID_CHECKED' && fault !== 'none') {
        await c.query('INSERT INTO sim_faults (order_id, fault) VALUES ($1, $2) ON CONFLICT (order_id) DO UPDATE SET fault = $2', [orderId, fault]);
      }
      return r;
    });
    if (row.status !== 'ID_CHECKED') return;
    const delivery = await charge(this.pool, this.secret, orderId, row.premium_cents);
    await this.log(this.pool, orderId, 'gateway', 'Card charged.', requestId);
    if (fault === 'webhook_lost') {
      await this.log(this.pool, orderId, 'gateway', 'The payment notice was lost on the way to us.', requestId);
      return;
    }
    await this.webhook(delivery, requestId);
    if (fault === 'webhook_twice') await this.webhook(delivery, requestId);
  }

  async webhook({ body, signature }: Delivery, requestId: string): Promise<void> {
    if (!verified(body, signature, this.secret)) throw new Refused(401, 'Bad webhook signature.');
    const event = JSON.parse(body) as { eventId: string; orderId: string; amountCents: number };
    const fresh = await tx(this.pool, async (c) => {
      const row = await this.locked(c, event.orderId);
      const seen = await c.query('INSERT INTO webhooks_seen (event_id, order_id) VALUES ($1, $2) ON CONFLICT (event_id) DO NOTHING', [event.eventId, row.id]);
      if (!seen.rowCount || row.status !== 'ID_CHECKED') {
        await this.log(c, row.id, 'checkout', 'Same payment notice again. Ignored.', requestId);
        return false;
      }
      if (event.amountCents !== row.premium_cents) throw new Refused(409, 'The amount paid is not the price quoted.');
      await this.move(c, row, 'PAID');
      await this.log(c, row.id, 'checkout', 'Payment notice verified. Order is paid.', requestId);
      return true;
    });
    if (fresh) await this.issue(event.orderId, requestId);
  }

  /**
   * Safe to run any number of times. A short lease lets one caller at a time talk to the insurer,
   * so no row lock is held across that call, and a crashed caller's lease simply runs out.
   */
  async issue(orderId: string, requestId: string): Promise<void> {
    const claim = await tx(this.pool, async (c) => {
      const row = await this.locked(c, orderId);
      const leased = await c.query(
        `UPDATE orders SET issuing_until = now() + interval '30 seconds', issue_attempts = LEAST(issue_attempts + 1, $2)
         WHERE id = $1 AND status = 'PAID' AND (issuing_until IS NULL OR issuing_until < now()) RETURNING issue_attempts`,
        [orderId, MAX_ISSUE_ATTEMPTS],
      );
      return leased.rowCount ? { insurer: row.insurer, spent: row.issue_attempts >= MAX_ISSUE_ATTEMPTS, attempt: leased.rows[0].issue_attempts } : null;
    });
    if (!claim) return;

    let policyNo: string | null = null;
    let failure = '';
    if (!claim.spent) {
      try {
        policyNo = await issuePolicy(this.pool, orderId, claim.insurer);
      } catch (e) {
        if (!(e instanceof InsurerUnavailable)) throw e;
        failure = e.message;
      }
    }
    const giveUp = !policyNo && claim.attempt >= MAX_ISSUE_ATTEMPTS;
    if (giveUp) {
      // Cancel first: a timed-out attempt may have left a policy behind.
      await cancelPolicy(this.pool, orderId);
      await refund(this.pool, orderId);
    }

    await tx(this.pool, async (c) => {
      const row = await this.locked(c, orderId);
      await c.query('UPDATE orders SET issuing_until = NULL WHERE id = $1', [orderId]);
      if (row.status !== 'PAID') return;
      if (policyNo) {
        await this.move(c, row, 'COVERED', policyNo);
        await this.log(c, orderId, 'insurer', `Policy ${policyNo} issued. Buyer is covered.`, requestId);
        return;
      }
      if (failure) await this.log(c, orderId, 'insurer', `Attempt ${claim.attempt} of ${MAX_ISSUE_ATTEMPTS}: ${failure}`, requestId);
      if (giveUp) {
        await this.move(c, row, 'REFUNDED');
        await this.log(c, orderId, 'checkout', 'Gave up after the last attempt. Any policy cancelled, money refunded in full.', requestId);
      }
    });
  }

  /** The job a scheduler would run: compare the gateway's charges with our orders and finish what is stuck. */
  async recover(requestId: string): Promise<number> {
    const { rows } = await this.pool.query(
      `SELECT o.id, o.status, c.charge_id, c.amount_cents FROM orders o JOIN sim_charges c ON c.order_id = o.id
       WHERE o.status = 'PAID' OR (o.status = 'ID_CHECKED' AND NOT c.refunded) ORDER BY o.seq`,
    );
    for (const row of rows) {
      if (row.status === 'PAID') {
        await this.log(this.pool, row.id, 'recovery', 'Paid but not covered. Asking the insurer again.', requestId);
        await this.issue(row.id, requestId);
      } else {
        await this.log(this.pool, row.id, 'recovery', 'The gateway shows a charge we never heard about. Applying it.', requestId);
        const delivery = await charge(this.pool, this.secret, row.id, row.amount_cents);
        await this.webhook(delivery, requestId);
      }
    }
    return rows.length;
  }

  async board(): Promise<Board> {
    const orders = await this.pool.query(
      `SELECT o.*, COALESCE(c.amount_cents, 0) AS charged, CASE WHEN c.refunded THEN c.amount_cents ELSE 0 END AS refunded
       FROM orders o LEFT JOIN sim_charges c ON c.order_id = o.id ORDER BY o.seq DESC LIMIT 25`,
    );
    const events = await this.pool.query('SELECT * FROM order_events WHERE order_id = ANY($1) ORDER BY seq', [orders.rows.map((r) => r.id)]);
    const checks = await this.pool.query(`
      SELECT 'Charged, but cover not confirmed' AS name, count(*)::int AS broken FROM sim_charges c
        JOIN orders o ON o.id = c.order_id WHERE NOT c.refunded AND o.status <> 'COVERED'
      UNION ALL SELECT 'Policy at the insurer that the order does not show', count(*)::int FROM sim_policies p
        JOIN orders o ON o.id = p.order_id WHERE o.status <> 'COVERED'
      UNION ALL SELECT 'Refunded buyer who still holds a policy', count(*)::int FROM sim_policies p
        JOIN sim_charges c ON c.order_id = p.order_id WHERE c.refunded
      UNION ALL SELECT 'Charged a different amount from the quote', count(*)::int FROM sim_charges c
        JOIN orders o ON o.id = c.order_id WHERE o.premium_cents <> c.amount_cents`);
    return {
      checks: checks.rows,
      paidNotCovered: checks.rows[0].broken,
      orders: orders.rows.map(
        (r): Order => ({
          id: r.id,
          buyer: r.buyer,
          plate: r.plate,
          idLast4: r.id_last4,
          insurer: r.insurer,
          kind: r.kind,
          premiumCents: r.premium_cents,
          status: r.status,
          policyNo: r.policy_no,
          issueAttempts: r.issue_attempts,
          chargedCents: r.charged,
          refundedCents: r.refunded,
          events: events.rows
            .filter((e) => e.order_id === r.id)
            .map((e) => ({ at: e.at.toISOString(), actor: e.actor, message: e.message, requestId: e.request_id })),
        }),
      ),
    };
  }

  async reset(): Promise<void> {
    await this.pool.query('TRUNCATE orders, order_events, webhooks_seen, sim_charges, sim_policies, sim_faults');
    const seed: [string, string, string, number, number, string, Fault][] = [
      ['seed-covered-01', 'Aina Rahman', 'WXY 4821', 68000, 3, 'Kapas Takaful', 'none'],
      ['seed-review-002', 'Daniel Teo', 'PKR 77', 42000, 1, 'Harbour Mutual', 'none'],
      ['seed-stuck-0003', 'Mei Ling Wong', 'JHB 2093', 91000, 5, 'Northgate General', 'insurer_timeout'],
    ];
    for (const [id, buyer, plate, carValue, claimFreeYears, insurer, fault] of seed) {
      await this.createOrder({ id, buyer, plate, carValue, claimFreeYears, insurer }, 'seed');
      await this.checkIdentity(id, id === 'seed-review-002' ? '900101100000' : '900101105523', 'seed');
      if (id !== 'seed-review-002') await this.pay(id, fault, 'seed');
    }
  }
}
