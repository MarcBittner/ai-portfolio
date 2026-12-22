import { CUSTOMERS, DRAFT, NOW } from "./customers.js";
import { readSlots, writePrice } from "./connector.js";
import { quote } from "./engine.js";
import type { Check, Customer, CustomerView, Plan, Settings, State } from "./types.js";

type Deployment = { customer: Customer; settings: Settings; rows: Record<string, string>[]; before: Record<string, string>[] | null; plan: Plan | null; log: string[] };

export function plan(customer: Customer, settings: Settings, rows: Record<string, string>[]): Plan {
  const { slots, duplicates } = readSlots(customer, settings, rows);
  const quotes = quote(slots, { floor: customer.floor, ceiling: customer.ceiling, now: NOW, skipHeld: settings.holds === "skip", keepPromos: settings.promos === "keep" });
  const byId = new Map(slots.map((s) => [s.id, s]));
  const odd = slots.filter((s) => !s.held && (s.price < customer.floor * 0.75 || s.price > customer.ceiling * 1.25));
  const wrongColumn = settings.priceColumn !== customer.publicPriceColumn;
  const cancelledSold = settings.cancelled === "sold" ? slots.reduce((n, s) => n + (s.starts >= NOW ? s.cancelled : 0), 0) : 0;
  const held = quotes.filter((q) => byId.get(q.id)?.held);
  const promo = quotes.filter((q) => byId.get(q.id)?.promo);
  const outside = quotes.filter((q) => q.price < customer.floor || q.price > customer.ceiling);
  const example = odd[0] ? `, for example $${odd[0].price}` : "";
  const checks: Check[] = [
    {
      name: "Public price is read correctly",
      ok: odd.length === 0 && !wrongColumn,
      detail: wrongColumn ? `"${settings.priceColumn}" is not the price the public pays` : odd.length ? `${odd.length} prices are far outside $${customer.floor} to $${customer.ceiling}${example}` : `every price looks like a ${customer.name} price`,
    },
    { name: "Cancelled bookings are back on sale", ok: cancelledSold === 0, detail: cancelledSold ? `${cancelledSold} cancelled bookings still count as sold` : "cancellations free their place" },
    { name: "Private holds are left alone", ok: held.length === 0, detail: held.length ? `${held.length} held slot would get a public price` : "no held slot is priced" },
    { name: "Marketing offer keeps its price", ok: promo.length === 0, detail: promo.length ? `${customer.promo.name} would change from its advertised price` : `${customer.promo.name} stays at $${customer.promo.price}` },
    { name: "New prices stay inside the owner's limits", ok: quotes.length > 0 && outside.length === 0, detail: outside.length || !quotes.length ? "nothing safe to publish" : `all between $${customer.floor} and $${customer.ceiling}` },
  ];
  return { quotes, checks, duplicates, passed: checks.every((c) => c.ok) };
}

export class Rollout {
  private deployments = new Map<string, Deployment>();
  private playbook: State["playbook"] = null;

  constructor() {
    this.reset();
  }

  reset(): void {
    this.playbook = null;
    for (const customer of CUSTOMERS) {
      this.deployments.set(customer.id, { customer, settings: { ...DRAFT[customer.id] }, rows: structuredClone(customer.rows), before: null, plan: null, log: [] });
    }
  }

  private get(id: string): Deployment {
    const d = this.deployments.get(id);
    if (!d) throw new Error("unknown customer");
    return d;
  }

  setSettings(id: string, patch: Partial<Settings>): void {
    const d = this.get(id);
    if (d.before) throw new Error("Roll back before changing a live connection");
    const next = { ...d.settings };
    const allowed: { [K in keyof Settings]: readonly string[] } = {
      priceColumn: d.customer.priceColumns,
      priceUnit: ["dollars", "cents"],
      cancelled: ["sold", "free"],
      holds: ["price", "skip"],
      promos: ["ignore", "keep"],
    };
    for (const key of Object.keys(allowed) as (keyof Settings)[]) {
      const value = patch[key];
      if (value === undefined) continue;
      if (!allowed[key].includes(value)) throw new Error(`bad value for ${key}`);
      Object.assign(next, { [key]: value });
    }
    d.settings = next;
    d.plan = null;
  }

  dryRun(id: string): void {
    const d = this.get(id);
    if (d.before) throw new Error("Already live. Roll back to run again");
    d.plan = plan(d.customer, d.settings, d.rows);
    const ok = d.plan.checks.filter((c) => c.ok).length;
    d.log.unshift(`Dry run: ${ok} of ${d.plan.checks.length} checks pass. Nothing written.`);
  }

  goLive(id: string): void {
    const d = this.get(id);
    if (d.before) {
      d.log.unshift("Go live again: 0 prices written, the booking system already has them.");
      return;
    }
    if (!d.plan?.passed) throw new Error("Run a dry run with every check passing first");
    d.before = structuredClone(d.rows);
    const prices = new Map(d.plan.quotes.map((q) => [q.id, q]));
    const done = new Set<string>();
    let written = 0;
    for (const row of d.rows) {
      const slotId = row.class_id ?? row.Ref;
      const q = prices.get(slotId);
      if (!q || q.price === q.was) continue;
      writePrice(row, d.customer, q.price);
      if (!done.has(slotId)) written++;
      done.add(slotId);
    }
    d.log.unshift(`Live: ${written} prices written to the ${d.customer.system}.`);
  }

  rollBack(id: string): void {
    const d = this.get(id);
    if (!d.before) throw new Error("Nothing to roll back");
    d.rows = d.before;
    d.before = null;
    d.plan = null;
    d.log.unshift("Rolled back: the old prices are restored.");
  }

  savePlaybook(id: string): void {
    const d = this.get(id);
    if (!d.before) throw new Error("Save a playbook from a connection that is live");
    this.playbook = { from: d.customer.name, settings: { ...d.settings } };
    d.log.unshift("Saved these choices as the playbook.");
  }

  applyPlaybook(id: string): void {
    const d = this.get(id);
    if (!this.playbook) throw new Error("No playbook saved yet");
    const { cancelled, holds, promos } = this.playbook.settings;
    // Column and unit belong to each booking system, so they never carry over.
    this.setSettings(id, { cancelled, holds, promos });
    d.log.unshift(`Applied the playbook from ${this.playbook.from}: cancellations, holds and offers. Price column and unit are this system's own.`);
  }

  state(): State {
    const customers: CustomerView[] = [...this.deployments.values()].map((d) => ({
      id: d.customer.id,
      name: d.customer.name,
      system: d.customer.system,
      goLive: d.customer.goLive,
      daysLeft: Math.round((Date.parse(d.customer.goLive) - Date.parse(NOW.slice(0, 10))) / 864e5),
      status: d.before ? "Live" : !d.plan ? "Not checked" : d.plan.passed ? "Ready" : "Checks failing",
      settings: d.settings,
      priceColumns: d.customer.priceColumns,
      floor: d.customer.floor,
      ceiling: d.customer.ceiling,
      promo: d.customer.promo,
      columns: Object.keys(d.rows[0]),
      sample: d.rows.filter((r) => (r.starts_at ?? r.Start) >= NOW).slice(0, 5),
      plan: d.plan,
      log: d.log.slice(0, 6),
    }));
    return { customers, playbook: this.playbook };
  }
}
