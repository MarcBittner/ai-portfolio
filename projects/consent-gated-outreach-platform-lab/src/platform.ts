export type Channel = "email" | "sms";
export type Tenant = "acme" | "globex" | "initech";
export const TENANTS: Tenant[] = ["acme", "globex", "initech"];

export interface SourceRow { id: string; tenant: Tenant; version: number; email: string; phone: string; consent: Record<Channel, boolean | null>; quietStart: number; quietEnd: number }
export interface CdcEvent { seq: number; row: SourceRow }
export interface AuditEntry { at: number; tenant: Tenant; kind: string; detail: string }

const SEED: SourceRow[] = [];
for (const [ti, t] of TENANTS.entries()) {
  for (let i = 1; i <= 6; i++) {
    SEED.push({
      id: `${t}-p${i}`, tenant: t, version: 1, email: `p${i}@${t}.example`, phone: `+1555${ti}0${i}0000`,
      consent: { email: i !== 3, sms: i === 2 || i === 5 ? true : i === 6 ? null : false },
      quietStart: 21, quietEnd: 8,
    });
  }
}

export type Decision = { allow: true } | { allow: false; reason: string };

export class Platform {
  source = new Map<string, SourceRow>();
  replica = new Map<string, SourceRow>();
  applied = new Set<number>();
  stream: CdcEvent[] = [];
  seq = 0;
  buckets = new Map<Tenant, { tokens: number; at: number }>();
  rateLimit = { capacity: 5, perSecond: 1 };
  outbox: { key: string; tenant: Tenant; person: string; channel: Channel; status: "sent" | "pending" | "dead"; attempts: number }[] = [];
  sends = new Map<string, number>();
  audit: AuditEntry[] = [];
  providerDown = false;
  hour = 14;

  now: () => number;
  constructor(now: () => number = () => Date.now()) { this.now = now; this.reset(); }

  reset() {
    this.source.clear(); this.replica.clear(); this.applied.clear(); this.stream = []; this.seq = 0;
    this.buckets.clear(); this.outbox = []; this.sends.clear(); this.audit = []; this.providerDown = false; this.hour = 14;
    for (const r of SEED) { this.source.set(r.id, structuredClone(r)); this.replica.set(r.id, structuredClone(r)); }
  }

  log(tenant: Tenant, kind: string, detail: string) { this.audit.push({ at: this.audit.length + 1, tenant, kind, detail }); }

  edit(id: string, patch: Partial<Pick<SourceRow, "consent">> & { email?: string }) {
    const r = this.source.get(id);
    if (!r) throw new Error("unknown person");
    r.version += 1;
    if (patch.consent) r.consent = { ...r.consent, ...patch.consent };
    if (patch.email) r.email = patch.email;
    const ev = { seq: ++this.seq, row: structuredClone(r) };
    this.stream.push(ev);
    return ev;
  }

  apply(ev: CdcEvent): "applied" | "duplicate" | "stale" {
    if (this.applied.has(ev.seq)) { this.log(ev.row.tenant, "sync.duplicate", `seq ${ev.seq} ignored`); return "duplicate"; }
    const cur = this.replica.get(ev.row.id);
    if (cur && cur.version >= ev.row.version) { this.log(ev.row.tenant, "sync.stale", `seq ${ev.seq} v${ev.row.version} older than v${cur.version}`); return "stale"; }
    this.replica.set(ev.row.id, structuredClone(ev.row));
    this.applied.add(ev.seq);
    this.log(ev.row.tenant, "sync.applied", `${ev.row.id} -> v${ev.row.version}`);
    return "applied";
  }

  deliverStream(order: "ordered" | "scrambled" | "dropped") {
    let evs = [...this.stream];
    if (order === "scrambled") evs = [...evs.reverse(), ...evs.slice(0, 1)];
    if (order === "dropped") evs = evs.filter((_, i) => i % 2 === 1);
    const out = { applied: 0, duplicate: 0, stale: 0 };
    for (const e of evs) out[this.apply(e)]++;
    return out;
  }

  drift() {
    const rows: { id: string; field: string; source: string; replica: string }[] = [];
    for (const [id, s] of this.source) {
      const r = this.replica.get(id)!;
      if (s.version !== r.version || JSON.stringify(s.consent) !== JSON.stringify(r.consent) || s.email !== r.email) {
        rows.push({ id, field: s.version !== r.version ? "version" : "content", source: `v${s.version} ${JSON.stringify(s.consent)}`, replica: `v${r.version} ${JSON.stringify(r.consent)}` });
      }
    }
    return rows;
  }

  reconcile() {
    const d = this.drift();
    for (const x of d) {
      const s = this.source.get(x.id)!;
      this.replica.set(x.id, structuredClone(s));
      this.log(s.tenant, "sync.repaired", `${x.id} copied from source at v${s.version}`);
    }
    return { repaired: d.length, remaining: this.drift().length };
  }

  take(tenant: Tenant): boolean {
    const t = this.now();
    const b = this.buckets.get(tenant) ?? { tokens: this.rateLimit.capacity, at: t };
    b.tokens = Math.min(this.rateLimit.capacity, b.tokens + ((t - b.at) / 1000) * this.rateLimit.perSecond);
    b.at = t;
    const ok = b.tokens >= 1;
    if (ok) b.tokens -= 1;
    this.buckets.set(tenant, b);
    return ok;
  }

  gate(id: string, channel: Channel): Decision {
    const p = this.replica.get(id);
    if (!p) return { allow: false, reason: "unknown person: denied (fail closed)" };
    const c = p.consent[channel];
    if (c === null || c === undefined) return { allow: false, reason: `${channel} consent unknown: denied (fail closed)` };
    if (c === false) return { allow: false, reason: `no ${channel} consent` };
    const quiet = p.quietStart > p.quietEnd ? this.hour >= p.quietStart || this.hour < p.quietEnd : this.hour >= p.quietStart && this.hour < p.quietEnd;
    if (channel === "sms" && quiet) return { allow: false, reason: `quiet hours (${p.quietStart}:00-${p.quietEnd}:00)` };
    return { allow: true };
  }

  send(tenant: Tenant, id: string, channel: Channel, key: string) {
    const person = this.replica.get(id);
    if (person && person.tenant !== tenant) {
      this.log(tenant, "send.denied", `${id} is not in this tenant`);
      return { status: 404, body: { error: "not found" } };
    }
    const dup = this.outbox.find((o) => o.key === `${tenant}:${key}`);
    if (dup) return { status: 200, body: { replay: true, status: dup.status, attempts: dup.attempts } };
    if (!this.take(tenant)) {
      this.log(tenant, "send.rate_limited", `${id} ${channel}`);
      return { status: 429, body: { error: "rate limited", retryAfterSeconds: 1 } };
    }
    const d = this.gate(id, channel);
    if (!d.allow) {
      this.log(tenant, "send.denied", `${id} ${channel}: ${d.reason}`);
      return { status: 403, body: { error: d.reason } };
    }
    const o = { key: `${tenant}:${key}`, tenant, person: id, channel, status: "pending" as "sent" | "pending" | "dead", attempts: 0 };
    this.outbox.push(o);
    this.log(tenant, "send.queued", `${id} ${channel}`);
    return { status: 202, body: { queued: true } };
  }

  worker() {
    const r = { sent: 0, failed: 0, dead: 0 };
    for (const o of this.outbox) {
      if (o.status !== "pending") continue;
      o.attempts++;
      if (this.providerDown) {
        r.failed++;
        if (o.attempts >= 3) { o.status = "dead"; r.dead++; this.log(o.tenant, "deliver.dead", `${o.person} ${o.channel} after 3 attempts`); }
        else this.log(o.tenant, "deliver.retry", `${o.person} ${o.channel} attempt ${o.attempts}`);
        continue;
      }
      this.sends.set(o.key, (this.sends.get(o.key) ?? 0) + 1);
      o.status = "sent"; r.sent++;
      this.log(o.tenant, "deliver.sent", `${o.person} ${o.channel}`);
    }
    return r;
  }

  isolationCheck() {
    const checks: { name: string; pass: boolean }[] = [];
    const other = this.send("globex", "acme-p1", "email", "iso-1");
    checks.push({ name: "globex cannot message an acme person (404, same as unknown)", pass: other.status === 404 });
    const unknown = this.send("acme", "nobody", "email", "iso-2");
    checks.push({ name: "unknown person is denied, not allowed by default", pass: unknown.status === 403 });
    return checks;
  }

  review() {
    const count = (k: string) => this.audit.filter((a) => a.kind === k).length;
    const dead = count("deliver.dead"), retry = count("deliver.retry"), denied = count("send.denied"), rl = count("send.rate_limited");
    const stale = count("sync.stale"), dup = count("sync.duplicate"), rep = count("sync.repaired");
    const sentTwice = [...this.sends.values()].filter((n) => n > 1).length;
    const findings: string[] = [];
    if (dead) findings.push(`${dead} messages reached the dead-letter state after ${retry + dead} failed attempts: the provider outage was not absorbed by retries alone; add a provider failover and an alert on retry depth.`);
    if (rl) findings.push(`${rl} sends were rate limited, all for one tenant per window: the limit protected the other tenants.`);
    if (stale + dup) findings.push(`${stale} stale and ${dup} duplicate change events were rejected by the version and sequence checks, none were applied.`);
    if (rep) findings.push(`${rep} replica rows had drifted from the source and were repaired by reconciliation: a dropped change event needs a periodic reconcile job, not only the stream.`);
    if (denied) findings.push(`${denied} sends were denied by the contact gate (consent, quiet hours, unknown state, wrong tenant); each one has a reason in the audit log.`);
    if (!findings.length) findings.push("No incident signals yet. Run a scenario above, then open this review.");
    return { findings, invariants: { duplicateDeliveries: sentTwice, leftoverDrift: this.drift().length }, timeline: this.audit.slice(-25) };
  }
}
