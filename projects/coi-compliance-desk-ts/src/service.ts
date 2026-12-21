import { createHash } from "node:crypto";
import { TENANTS, seedCertificates } from "./data.ts";
import { evaluate, statusFilter } from "./rules.ts";
import type { Evaluation } from "./rules.ts";
import { memoryStore } from "./store.ts";
import type { Explain, Filter, Store } from "./store.ts";
import type { AuditEvent, Certificate, Status, Tenant } from "./types.ts";

export interface Row extends Certificate, Evaluation {}

export interface Ctx {
  svc: Service;
  loader: VendorLoader;
}

export class VendorLoader {
  batches = 0;
  private pending = new Map<string, ((rows: Certificate[]) => void)[]>();
  private scheduled = false;
  private svc: Service;
  constructor(svc: Service) {
    this.svc = svc;
  }
  load(tenantId: string, vendor: string): Promise<Certificate[]> {
    const key = `${tenantId}\u0001${vendor}`;
    return new Promise((resolve) => {
      const list = this.pending.get(key);
      if (list) list.push(resolve);
      else this.pending.set(key, [resolve]);
      if (!this.scheduled) {
        this.scheduled = true;
        queueMicrotask(() => void this.flush());
      }
    });
  }
  private async flush() {
    const batch = this.pending;
    this.pending = new Map();
    this.scheduled = false;
    this.batches++;
    const byTenant = new Map<string, string[]>();
    for (const key of batch.keys()) {
      const [t, v] = key.split("\u0001");
      byTenant.set(t, [...(byTenant.get(t) ?? []), v]);
    }
    for (const [tenantId, vendors] of byTenant) {
      const rows = await this.svc.store.certificates.find({ tenantId, vendor: { $in: vendors } });
      for (const v of vendors) {
        const mine = rows.filter((r) => r.vendor === v);
        for (const done of batch.get(`${tenantId}\u0001${v}`) ?? []) done(mine);
      }
    }
  }
}

export interface Summary {
  total: number;
  counts: Record<Status, number>;
  renewalsRequested: number;
}

export interface BenchRow {
  label: string;
  index: string | null;
  docsExamined: number;
  docsReturned: number;
  ms: number;
}

export class Service {
  store: Store;
  today: string;
  queries = 0;
  private tails = new Map<string, string>();
  private seq = 0;

  constructor(store: Store, today: string) {
    this.store = store;
    this.today = today;
  }

  static async create(opts: { store?: Store; today?: string; seed?: boolean } = {}): Promise<Service> {
    const svc = new Service(opts.store ?? memoryStore(), opts.today ?? new Date().toISOString().slice(0, 10));
    await svc.store.certificates.createIndex(["tenantId", "expiresOn"]);
    await svc.store.audit.createIndex(["tenantId"]);
    if (opts.seed !== false) await svc.store.certificates.insertMany(seedCertificates(svc.today));
    return svc;
  }

  tenant(id: string): Tenant {
    const t = TENANTS.find((x) => x.id === id);
    if (!t) throw new Error(`unknown tenant ${id}`);
    return t;
  }

  row(c: Certificate, t: Tenant): Row {
    return { ...c, ...evaluate(c, t, this.today) };
  }

  async page(tenantId: string, status: Status | null, first: number, after: number): Promise<{ total: number; rows: Row[] }> {
    const t = this.tenant(tenantId);
    const pushed = status ? statusFilter(status, t, this.today) : null;
    const filter: Filter = { tenantId, ...(pushed ?? {}) };
    const docs = await this.store.certificates.find(filter, { sort: { expiresOn: 1 } });
    const rows = docs.map((c) => this.row(c, t)).filter((r) => !status || r.status === status);
    return { total: rows.length, rows: rows.slice(after, after + Math.min(first, 100)) };
  }

  async summary(tenantId: string): Promise<Summary> {
    const t = this.tenant(tenantId);
    const docs = await this.store.certificates.find({ tenantId });
    const counts: Record<Status, number> = { compliant: 0, expiring: 0, expired: 0, non_compliant: 0 };
    let renewalsRequested = 0;
    for (const c of docs) {
      counts[evaluate(c, t, this.today).status]++;
      if (c.renewalRequestedOn) renewalsRequested++;
    }
    return { total: docs.length, counts, renewalsRequested };
  }

  async certificate(tenantId: string, id: string): Promise<Row | null> {
    const t = this.tenant(tenantId);
    const [c] = await this.store.certificates.find({ tenantId, _id: id });
    return c ? this.row(c, t) : null;
  }

  async requestRenewal(tenantId: string, id: string, actor: string): Promise<Row> {
    const t = this.tenant(tenantId);
    const row = await this.certificate(tenantId, id);
    if (!row) throw new Error(`certificate ${id} not found for ${t.name}`);
    if (row.status === "compliant") throw new Error("certificate is compliant: nothing to renew");
    if (row.renewalRequestedOn) throw new Error(`renewal already requested on ${row.renewalRequestedOn}`);
    await this.store.certificates.updateOne(id, { renewalRequestedOn: this.today });
    await this.record(tenantId, actor, "renewal_requested", id, `${row.vendor}: ${row.reasons.join("; ")}`);
    return { ...row, renewalRequestedOn: this.today };
  }

  async requestRenewals(tenantId: string, status: Status, actor: string, max = 200): Promise<{ requested: number; skipped: number }> {
    const { rows } = await this.page(tenantId, status, 100_000, 0);
    const todo = rows.filter((r) => !r.renewalRequestedOn).slice(0, max);
    for (const r of todo) await this.requestRenewal(tenantId, r._id, actor);
    return { requested: todo.length, skipped: rows.length - todo.length };
  }

  private async record(tenantId: string, actor: string, action: string, certificateId: string, detail: string) {
    const prev = this.tails.get(tenantId) ?? "genesis";
    const at = new Date().toISOString();
    const hash = digest(prev, tenantId, at, actor, action, certificateId, detail);
    await this.store.audit.insertOne({ _id: `${tenantId}-${String(++this.seq).padStart(6, "0")}`, tenantId, at, actor, action, certificateId, detail, prev, hash });
    this.tails.set(tenantId, hash);
  }

  async auditTrail(tenantId: string, certificateId: string | null, first: number): Promise<AuditEvent[]> {
    this.tenant(tenantId);
    const filter: Filter = { tenantId, ...(certificateId ? { certificateId } : {}) };
    return this.store.audit.find(filter, { sort: { _id: -1 }, limit: Math.min(first, 100) });
  }

  async verifyAudit(tenantId: string): Promise<{ events: number; intact: boolean }> {
    const all = await this.store.audit.find({ tenantId }, { sort: { _id: 1 } });
    let prev = "genesis";
    for (const e of all) {
      if (e.prev !== prev || e.hash !== digest(prev, e.tenantId, e.at, e.actor, e.action, e.certificateId, e.detail)) return { events: all.length, intact: false };
      prev = e.hash;
    }
    return { events: all.length, intact: true };
  }

  async benchmark(tenantId: string): Promise<{ queries: BenchRow[]; nPlusOne: { calls: number; ms: number }; batched: { calls: number; ms: number }; vendors: number; documents: number; store: string }> {
    const t = this.tenant(tenantId);
    const horizon = statusFilter("expiring", t, this.today) as Filter;
    const filter = { tenantId, ...horizon };
    const toBench = (label: string, e: Explain): BenchRow => ({ label, index: e.index, docsExamined: e.docsExamined, docsReturned: e.docsReturned, ms: round(e.ms) });
    const col = this.store.certificates;
    const queries = [toBench("Expiring soon, full collection scan", await col.explain(filter, undefined, true)), toBench("Expiring soon, tenantId + expiresOn index", await col.explain(filter))];

    const sample = (await col.find(filter, { limit: 40 })).map((c) => c.vendor);
    const vendors = [...new Set(sample)];
    let t0 = performance.now();
    for (const v of vendors) await col.find({ tenantId, vendor: v });
    const nPlusOne = { calls: vendors.length, ms: round(performance.now() - t0) };
    const loader = new VendorLoader(this);
    t0 = performance.now();
    await Promise.all(vendors.map((v) => loader.load(tenantId, v)));
    const batched = { calls: loader.batches, ms: round(performance.now() - t0) };
    return { queries, nPlusOne, batched, vendors: vendors.length, documents: await col.count({}), store: this.store.kind };
  }
}

function round(n: number) {
  return Math.round(n * 100) / 100;
}

function digest(...parts: string[]): string {
  return createHash("sha256").update(parts.join("\u0001")).digest("hex").slice(0, 16);
}
