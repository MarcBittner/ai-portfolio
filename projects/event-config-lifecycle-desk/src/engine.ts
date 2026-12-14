import { createHash } from "node:crypto";

export type Tier = { name: string; price: number; qty: number };
export type Config = {
  name: string;
  venue: string;
  eventDate: string;
  onSale: string;
  feePct: number;
  refund: string;
  tiers: Tier[];
};
export type State = "draft" | "configured" | "on_sale" | "closed" | "cancelled";
export type Issue = { rule: string; field: string; msg: string; needsApproval?: boolean };
export type Version = { v: number; config: Config; by: string; at: string; approvedBy?: string };
export type EventRec = {
  id: number;
  sponsor: string;
  state: State;
  versions: Version[];
  sold: Record<string, number>;
  keys: Record<string, { tier: string; qty: number }>;
};
export type Audit = { seq: number; at: string; actor: string; action: string; event: number; detail: string; hash: string };

export const VENUES: Record<string, { capacity: number }> = {
  "Harbor Amphitheatre": { capacity: 1200 },
  "Metro Arena": { capacity: 18000 },
  "Playhouse Main Stage": { capacity: 650 },
};

export class ApiError extends Error {
  status: number;
  issues: Issue[];
  constructor(status: number, message: string, issues: Issue[] = []) {
    super(message);
    this.status = status;
    this.issues = issues;
  }
}

export const cfgOf = (e: EventRec) => e.versions[e.versions.length - 1].config;
const totalQty = (c: Config) => c.tiers.reduce((n, t) => n + t.qty, 0);

export function validate(c: Config, others: EventRec[], self: number | null, now: Date): Issue[] {
  const out: Issue[] = [];
  const add = (rule: string, field: string, msg: string) => out.push({ rule, field, msg });
  if (!c.name?.trim()) add("name-required", "name", "Event needs a name.");
  const venue = VENUES[c.venue];
  if (!venue) add("venue-known", "venue", `Unknown venue "${c.venue}".`);
  const date = Date.parse(c.eventDate);
  const sale = Date.parse(c.onSale);
  if (Number.isNaN(date)) add("date-valid", "eventDate", "Event date is not a date.");
  if (Number.isNaN(sale)) add("date-valid", "onSale", "On-sale date is not a date.");
  if (!Number.isNaN(date) && !Number.isNaN(sale)) {
    if (sale >= date) add("sale-before-event", "onSale", "Tickets cannot go on sale on or after the event date.");
    if (sale < now.getTime() - 86_400_000) add("sale-in-past", "onSale", "On-sale date is already past.");
  }
  if (!Array.isArray(c.tiers) || c.tiers.length === 0) add("tier-required", "tiers", "At least one ticket tier is required.");
  else {
    const names = new Set<string>();
    for (const t of c.tiers) {
      if (names.has(t.name)) add("tier-duplicate", "tiers", `Tier "${t.name}" appears twice.`);
      names.add(t.name);
      if (!(t.price > 0)) add("tier-price", "tiers", `Tier "${t.name}" needs a price above zero.`);
      if (!Number.isInteger(t.qty) || t.qty <= 0) add("tier-qty", "tiers", `Tier "${t.name}" needs a whole quantity above zero.`);
    }
    if (venue && totalQty(c) > venue.capacity)
      add("capacity", "tiers", `Tiers total ${totalQty(c)} tickets; ${c.venue} holds ${venue.capacity}.`);
  }
  if (!(c.feePct >= 0 && c.feePct <= 25)) add("fee-range", "feePct", "Service fee must be between 0 and 25 percent.");
  if (!c.refund?.trim()) add("refund-required", "refund", "A refund policy is required before an event can be published.");
  if (venue && !Number.isNaN(date)) {
    const clash = others.find(
      (o) => o.id !== self && o.state !== "cancelled" && cfgOf(o).venue === c.venue && cfgOf(o).eventDate === c.eventDate,
    );
    if (clash) add("venue-double-booked", "venue", `${c.venue} is already booked on ${c.eventDate} by event #${clash.id}.`);
  }
  return out;
}

export function liveChangeIssues(e: EventRec, next: Config): Issue[] {
  const prev = cfgOf(e);
  const out: Issue[] = [];
  const gate = (rule: string, field: string, msg: string, needsApproval = false) => out.push({ rule, field, msg, needsApproval });
  if (next.venue !== prev.venue) gate("venue-locked", "venue", "Venue cannot change after tickets are on sale; cancel and re-create the event.");
  if (next.eventDate !== prev.eventDate)
    gate("date-move", "eventDate", `Moving the date of an on-sale event (${prev.eventDate} to ${next.eventDate}) needs a second person's approval.`, true);
  for (const t of prev.tiers) {
    const n = next.tiers.find((x) => x.name === t.name);
    const sold = e.sold[t.name] ?? 0;
    if (!n) {
      if (sold > 0) gate("tier-removed-sold", "tiers", `Tier "${t.name}" has ${sold} tickets sold and cannot be removed.`);
      continue;
    }
    if (n.qty < sold) gate("qty-below-sold", "tiers", `Tier "${t.name}": ${sold} sold, quantity cannot drop to ${n.qty}.`);
    if (Math.abs(n.price - t.price) / t.price > 0.1)
      gate("price-jump", "tiers", `Tier "${t.name}": price change of more than 10% (${t.price} to ${n.price}) needs approval.`, true);
  }
  return out;
}

export function diff(a: Config, b: Config): string[] {
  const out: string[] = [];
  for (const k of ["name", "venue", "eventDate", "onSale", "feePct", "refund"] as const)
    if (a[k] !== b[k]) out.push(`${k}: ${a[k]} -> ${b[k]}`);
  const names = new Set([...a.tiers.map((t) => t.name), ...b.tiers.map((t) => t.name)]);
  for (const n of names) {
    const x = a.tiers.find((t) => t.name === n);
    const y = b.tiers.find((t) => t.name === n);
    if (!x) out.push(`tier ${n}: added (${y!.qty} at ${y!.price})`);
    else if (!y) out.push(`tier ${n}: removed`);
    else {
      if (x.price !== y.price) out.push(`tier ${n} price: ${x.price} -> ${y.price}`);
      if (x.qty !== y.qty) out.push(`tier ${n} qty: ${x.qty} -> ${y.qty}`);
    }
  }
  return out;
}

const SEED: [string, Config][] = [
  ["Coastline Live", { name: "Harbor Lights Festival", venue: "Harbor Amphitheatre", eventDate: "2027-07-17", onSale: "2027-03-01", feePct: 12, refund: "Full refund until 14 days before; credit after.", tiers: [{ name: "General", price: 85, qty: 800 }, { name: "VIP", price: 240, qty: 150 }] }],
  ["Metro Hoops Group", { name: "Metro Hoops Opening Night", venue: "Metro Arena", eventDate: "2027-10-22", onSale: "2027-06-15", feePct: 14, refund: "", tiers: [{ name: "Upper Bowl", price: 55, qty: 9000 }, { name: "Courtside", price: 600, qty: 400 }] }],
];

export class Desk {
  events: EventRec[] = [];
  audit: Audit[] = [];
  logs: object[] = [];
  counters = { writes: 0, rejected: 0, conflicts: 0, published: 0, sold: 0 };
  clock: () => Date;
  constructor(clock: () => Date = () => new Date("2026-12-14T18:00:00Z")) {
    this.clock = clock;
    SEED.forEach(([sponsor, c], i) => {
      const e = this.make(sponsor, structuredClone(c), "seed");
      if (i === 0) e.state = "on_sale";
      e.sold = i === 0 ? { General: 312, VIP: 40 } : {};
    });
    this.counters = { writes: 0, rejected: 0, conflicts: 0, published: 0, sold: 0 };
    this.audit = [];
    this.logs = [];
  }

  private make(sponsor: string, config: Config, by: string): EventRec {
    const e: EventRec = { id: this.events.length + 1, sponsor, state: "draft", versions: [], sold: {}, keys: {} };
    e.versions.push({ v: 1, config, by, at: this.clock().toISOString() });
    this.events.push(e);
    return e;
  }

  log(level: "info" | "warn" | "error", msg: string, extra: object = {}) {
    this.logs.push({ ts: this.clock().toISOString(), level, msg, ...extra });
    if (this.logs.length > 60) this.logs.shift();
  }

  record(actor: string, action: string, event: number, detail: string) {
    const prev = this.audit[this.audit.length - 1]?.hash ?? "genesis";
    const seq = this.audit.length + 1;
    const at = this.clock().toISOString();
    const hash = createHash("sha256").update(`${prev}|${seq}|${actor}|${action}|${event}|${detail}`).digest("hex").slice(0, 16);
    this.audit.push({ seq, at, actor, action, event, detail, hash });
  }

  get(id: number) {
    const e = this.events.find((x) => x.id === id);
    if (!e) throw new ApiError(404, `No event ${id}.`);
    return e;
  }

  reject(e: number | null, issues: Issue[], status = 422): never {
    this.counters.rejected++;
    this.log("warn", "change rejected", { event: e, rules: issues.map((i) => i.rule) });
    throw new ApiError(status, `${issues.length} rule${issues.length > 1 ? "s" : ""} failed.`, issues);
  }

  create(sponsor: string, config: Config, actor: string) {
    const e = this.make(sponsor, config, actor);
    this.counters.writes++;
    this.record(actor, "create", e.id, `draft v1 for ${sponsor}`);
    this.log("info", "event created", { event: e.id });
    return e;
  }

  update(id: number, config: Config, ifMatch: number, actor: string, approvedBy?: string) {
    const e = this.get(id);
    if (e.state === "closed" || e.state === "cancelled") throw new ApiError(409, `Event is ${e.state}; it can no longer be edited.`);
    const cur = e.versions[e.versions.length - 1];
    if (ifMatch !== cur.v) {
      this.counters.conflicts++;
      this.log("warn", "stale edit", { event: id, sent: ifMatch, current: cur.v });
      throw new ApiError(409, `Someone saved v${cur.v} since you opened v${ifMatch}. Reload and re-apply your change.`);
    }
    let issues = validate(config, this.events, id, this.clock());
    if (e.state === "on_sale") {
      issues = issues.filter((i) => i.rule !== "sale-in-past");
      let live = liveChangeIssues(e, config);
      if (approvedBy && approvedBy !== actor) live = live.filter((i) => !i.needsApproval);
      issues = issues.concat(live);
    }
    if (issues.length) this.reject(id, issues);
    e.versions.push({ v: cur.v + 1, config, by: actor, at: this.clock().toISOString(), approvedBy });
    if (e.state === "configured") e.state = "draft";
    this.counters.writes++;
    this.record(actor, "update", id, `v${cur.v + 1}: ${diff(cur.config, config).join("; ") || "no field change"}${approvedBy ? ` (approved by ${approvedBy})` : ""}`);
    this.log("info", "event updated", { event: id, v: cur.v + 1 });
    return e;
  }

  transition(id: number, to: State, actor: string) {
    const e = this.get(id);
    const ok: Record<State, State[]> = { draft: ["configured", "cancelled"], configured: ["on_sale", "draft", "cancelled"], on_sale: ["closed", "cancelled"], closed: [], cancelled: [] };
    if (!ok[e.state].includes(to)) throw new ApiError(409, `Cannot go from ${e.state} to ${to}.`);
    if (to === "configured" || to === "on_sale") {
      const issues = validate(cfgOf(e), this.events, id, this.clock());
      if (issues.length) this.reject(id, issues);
    }
    if (to === "cancelled" && Object.values(e.sold).some((n) => n > 0))
      this.reject(id, [{ rule: "cancel-with-sales", field: "state", msg: "Tickets are sold; cancelling needs the refund run first." }], 409);
    e.state = to;
    if (to === "on_sale") this.counters.published++;
    this.counters.writes++;
    this.record(actor, "transition", id, `-> ${to}`);
    this.log("info", "state change", { event: id, to });
    return e;
  }

  sell(id: number, tier: string, qty: number, key: string) {
    const e = this.get(id);
    if (e.state !== "on_sale") throw new ApiError(409, "Event is not on sale.");
    if (!key) throw new ApiError(400, "Idempotency-Key header is required.");
    const seen = e.keys[key];
    if (seen) return { replay: true, sold: e.sold };
    const t = cfgOf(e).tiers.find((x) => x.name === tier);
    if (!t) throw new ApiError(404, `No tier ${tier}.`);
    if (!Number.isInteger(qty) || qty <= 0) throw new ApiError(400, "qty must be a whole number above zero.");
    if ((e.sold[tier] ?? 0) + qty > t.qty) throw new ApiError(409, `Only ${t.qty - (e.sold[tier] ?? 0)} left in ${tier}.`);
    e.sold[tier] = (e.sold[tier] ?? 0) + qty;
    e.keys[key] = { tier, qty };
    this.counters.sold += qty;
    return { replay: false, sold: e.sold };
  }

  alerts() {
    const c = this.counters;
    const out: { name: string; firing: boolean; why: string }[] = [];
    const rr = c.writes + c.rejected ? c.rejected / (c.writes + c.rejected) : 0;
    const cr = c.writes + c.conflicts ? c.conflicts / (c.writes + c.conflicts) : 0;
    out.push({ name: "rule-rejection-rate", firing: rr > 0.3, why: `${(rr * 100).toFixed(0)}% of change attempts rejected (fires above 30%)` });
    out.push({ name: "edit-contention", firing: cr > 0.2, why: `${(cr * 100).toFixed(0)}% of saves hit a stale version (fires above 20%)` });
    return out;
  }
}
