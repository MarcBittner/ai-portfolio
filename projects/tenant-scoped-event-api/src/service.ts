import type { PGlite } from "@electric-sql/pglite";
import { openDb, LEGACY_PROCEDURE, MIGRATED_FUNCTION } from "./db.ts";
import { AUDIENCE, ISSUER, sign, verify, type Claims } from "./jwt.ts";
import { Queue, MAX_RECEIVES, VISIBILITY_SECONDS } from "./queue.ts";

export const TENANTS = [
  { id: "harbor-fuel", label: "Harbor Fuel (8.25% tax)", rateBp: 825 },
  { id: "northline-stores", label: "Northline Stores (7% tax)", rateBp: 700 },
  { id: "tidewater-oil", label: "Tidewater Oil (tax not configured yet)", rateBp: null },
];

export const calcTax = (amount: number, rateBp: number) => Math.floor((amount * rateBp + 5000) / 10000);
const truncatingPort = (amount: number, rateBp: number) => Math.trunc((amount * rateBp) / 10000);

export class HttpError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export type Check = { name: string; expected: string; got: string; pass: boolean };

export class Platform {
  db: PGlite;
  queue = new Queue();
  secret: string;
  clock: () => number;
  private tail: Promise<unknown> = Promise.resolve();

  constructor(db: PGlite, secret: string, clock: () => number) {
    this.db = db;
    this.secret = secret;
    this.clock = clock;
  }

  static async create(secret: string, clock: () => number = () => Math.floor(Date.now() / 1000)) {
    const p = new Platform(await openDb(), secret, clock);
    for (const t of TENANTS) if (t.rateBp !== null) await p.db.query("insert into tenant_tax values ($1,$2)", [t.id, t.rateBp]);
    await p.seed();
    return p;
  }

  private async seed() {
    const a = this.token("harbor-fuel", "orders:read orders:write");
    const b = this.token("northline-stores", "orders:read orders:write");
    await this.createOrder(a, "seed-1", { order_no: "HF-1001", amount_cents: 18450 });
    await this.createOrder(a, "seed-2", { order_no: "HF-1002", amount_cents: 2599 });
    await this.createOrder(b, "seed-1", { order_no: "NL-2001", amount_cents: 7200 });
    await this.runWorker();
  }

  locked<T>(fn: () => Promise<T>): Promise<T> {
    const next = this.tail.then(fn);
    this.tail = next.catch(() => {});
    return next;
  }

  token(tenant: string, scope: string, ttl = 900): Claims {
    return { iss: ISSUER, aud: AUDIENCE, sub: `user@${tenant}`, tenant, scope, exp: this.clock() + ttl };
  }

  mint(tenant: string, scope = "orders:read orders:write"): { token: string; claims: Claims } {
    if (!TENANTS.some((t) => t.id === tenant)) throw new HttpError(400, "unknown tenant");
    const claims = this.token(tenant, scope);
    return { token: sign(claims, this.secret), claims };
  }

  authenticate(header: string | undefined, scope: string): Claims {
    const m = /^Bearer (.+)$/.exec(header ?? "");
    if (!m) throw new HttpError(401, "missing bearer token");
    const v = verify(m[1], this.secret, this.clock());
    if (!v.ok) throw new HttpError(401, v.reason);
    if (!v.claims.scope.split(" ").includes(scope)) throw new HttpError(403, `scope ${scope} required`);
    return v.claims;
  }

  async createOrder(claims: Claims, idemKey: string, body: any) {
    const amount = Number(body?.amount_cents);
    const orderNo = String(body?.order_no ?? "").slice(0, 40);
    if (!orderNo || !Number.isInteger(amount) || amount <= 0 || amount > 100_000_000) throw new HttpError(400, "order_no and a positive integer amount_cents are required");
    if (!idemKey || idemKey.length > 80) throw new HttpError(400, "Idempotency-Key header is required");
    return this.locked(async () => {
      const ins = await this.db.query<any>(
        "insert into orders (tenant_id, idem_key, order_no, amount_cents) values ($1,$2,$3,$4) on conflict (tenant_id, idem_key) do nothing returning id, order_no, amount_cents, status",
        [claims.tenant, idemKey, orderNo, amount],
      );
      if (ins.rows.length === 0) {
        const old = await this.db.query<any>("select id, order_no, amount_cents, status from orders where tenant_id=$1 and idem_key=$2", [claims.tenant, idemKey]);
        return { replay: true, order: old.rows[0] };
      }
      const order = ins.rows[0];
      this.queue.send(claims.tenant, { type: "order.created", order_id: order.id }, `order-${order.id}`);
      return { replay: false, order };
    });
  }

  listOrders(claims: Claims) {
    return this.locked(async () =>
      (await this.db.query<any>("select id, order_no, amount_cents, status from orders where tenant_id=$1 order by id", [claims.tenant])).rows,
    );
  }

  getOrder(claims: Claims, id: number) {
    return this.locked(async () => {
      const r = await this.db.query<any>("select id, order_no, amount_cents, status from orders where tenant_id=$1 and id=$2", [claims.tenant, id]);
      if (r.rows.length === 0) throw new HttpError(404, "order not found");
      return r.rows[0];
    });
  }

  ledger(claims: Claims) {
    return this.locked(async () =>
      (await this.db.query<any>("select order_id, account, debit_cents, credit_cents from ledger where tenant_id=$1 order by order_id, account", [claims.tenant])).rows,
    );
  }

  deadLetters(claims: Claims) {
    return this.queue.dlq.filter((m) => m.tenant === claims.tenant).map((m) => ({ id: m.id, body: m.body, receives: m.receiveCount }));
  }

  private async post(tenant: string, orderId: number) {
    const rate = await this.db.query<any>("select rate_bp from tenant_tax where tenant_id=$1", [tenant]);
    if (rate.rows.length === 0) throw new Error("no tax configuration for this tenant");
    const o = await this.db.query<any>("select amount_cents from orders where tenant_id=$1 and id=$2", [tenant, orderId]);
    if (o.rows.length === 0) throw new Error("order not found for this tenant");
    const amount: number = o.rows[0].amount_cents;
    const tax = calcTax(amount, rate.rows[0].rate_bp);
    const lines: [string, number, number][] = [["receivable", amount + tax, 0], ["revenue", 0, amount], ["tax_payable", 0, tax]];
    for (const [account, debit, credit] of lines) {
      await this.db.query("insert into ledger values ($1,$2,$3,$4,$5) on conflict do nothing", [tenant, orderId, account, debit, credit]);
    }
    await this.db.query("update orders set status='posted' where tenant_id=$1 and id=$2", [tenant, orderId]);
  }

  runWorker() {
    return this.locked(async () => {
      const dlqBefore = this.queue.dlq.length;
      const got = this.queue.receive(10);
      const log: { message: number; tenant: string; receive: number; result: string }[] = [];
      for (const m of got) {
        try {
          await this.post(m.tenant, Number(m.body.order_id));
          this.queue.delete(m.id);
          log.push({ message: m.id, tenant: m.tenant, receive: m.receiveCount, result: "posted" });
        } catch (e: any) {
          log.push({ message: m.id, tenant: m.tenant, receive: m.receiveCount, result: `failed: ${e.message}; retried after ${VISIBILITY_SECONDS}s` });
        }
      }
      return { log, movedToDeadLetter: this.queue.dlq.length - dlqBefore, depth: this.queue.depth() };
    });
  }

  waitSeconds(s: number) {
    this.queue.wait(s);
    return this.queue.depth();
  }

  async parity(port: "faithful" | "truncating") {
    const fn = port === "truncating" ? truncatingPort : calcTax;
    const amounts = [1, 99, 100, 999, 1250, 2599, 7200, 18450, 99999, 250000, 1000001];
    const rates = [0, 50, 625, 700, 825, 950, 1000];
    const examples: any[] = [];
    let cases = 0;
    let mismatches = 0;
    for (const a of amounts) {
      for (const r of rates) {
        const sql = (await this.db.query<any>("select calc_tax($1::int,$2::int) as t", [a, r])).rows[0].t;
        const ts = fn(a, r);
        cases += 1;
        if (sql !== ts) {
          mismatches += 1;
          if (examples.length < 5) examples.push({ amount_cents: a, rate_bp: r, sql, ts });
        }
      }
    }
    return { port, cases, mismatches, examples, legacy: LEGACY_PROCEDURE, migrated: MIGRATED_FUNCTION };
  }

  async isolationChecks(): Promise<Check[]> {
    const out: Check[] = [];
    const add = (name: string, expected: string, got: string) => out.push({ name, expected, got, pass: expected === got });
    const a = this.token("harbor-fuel", "orders:read orders:write");
    const b = this.token("northline-stores", "orders:read orders:write");
    const mine = await this.listOrders(a);
    const theirs = await this.listOrders(b);
    add("list returns only the caller's orders", "0 foreign rows", `${mine.filter((o) => theirs.some((t) => t.id === o.id)).length} foreign rows`);
    const foreign = theirs[0]?.id;
    let st = "200";
    try { await this.getOrder(a, foreign); } catch (e: any) { st = String(e.status); }
    add("reading another tenant's order by id", "404", st);
    const led = await this.ledger(a);
    const foreignLedger = led.filter((l) => theirs.some((t) => t.id === l.order_id)).length;
    add("ledger contains only the caller's postings", "0 foreign rows", `${foreignLedger} foreign rows`);
    const forged = await this.createOrder({ ...a, tenant: "harbor-fuel" }, "iso-probe", { order_no: "X", amount_cents: 100, tenant_id: "northline-stores" } as any);
    const owner = await this.db.query<any>("select tenant_id from orders where id=$1", [forged.order.id]);
    add("a tenant_id in the request body is ignored", "harbor-fuel", owner.rows[0].tenant_id);
    const expiredTok = sign({ ...a, exp: this.clock() - 5 }, this.secret);
    const wrongSig = sign(a, "another-secret");
    const none = `${Buffer.from('{"alg":"none"}').toString("base64url")}.${Buffer.from(JSON.stringify(a)).toString("base64url")}.`;
    const noTenant = sign({ ...a, tenant: "" }, this.secret);
    const wrongAud = sign({ ...a, aud: "someone-else" }, this.secret);
    for (const [name, tok] of [["expired token", expiredTok], ["token signed with another key", wrongSig], ["alg none token", none], ["token without a tenant claim", noTenant], ["token for another audience", wrongAud]]) {
      let s = "200";
      try { this.authenticate(`Bearer ${tok}`, "orders:read"); } catch (e: any) { s = String(e.status); }
      add(`${name} is rejected`, "401", s);
    }
    const ro = sign(this.token("harbor-fuel", "orders:read"), this.secret);
    let s2 = "200";
    try { this.authenticate(`Bearer ${ro}`, "orders:write"); } catch (e: any) { s2 = String(e.status); }
    add("read-only token cannot write", "403", s2);
    const dl = this.deadLetters(a).filter((m: any) => this.queue.dlq.find((x) => x.id === m.id)?.tenant !== "harbor-fuel").length;
    add("dead-letter view shows only the caller's messages", "0 foreign rows", `${dl} foreign rows`);
    return out;
  }

  queueInfo() {
    return { depth: this.queue.depth(), maxReceives: MAX_RECEIVES, visibilitySeconds: VISIBILITY_SECONDS, clockSeconds: this.queue.now };
  }
}
