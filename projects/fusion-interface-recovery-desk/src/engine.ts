import type { Id, Interface } from "./interfaces.js";
import { INTERFACES } from "./interfaces.js";

export interface Source { key: string; ref: string; ComponentCode: string; AccountingDate: string; SupplierId?: string; SupplierName?: string; InvoiceAmount?: number; EnteredDr?: number; [field: string]: unknown }
export interface Mapped { fileId: string; controlCount: number; controlAmount: number; records: Source[] }

export type Code = "NO_CROSSWALK" | "UNKNOWN_SUPPLIER" | "PERIOD_CLOSED";
export interface Fault { id: number; iface: Id; record: Source; code: Code; message: string }
export interface Posted { iface: Id; key: string; ref: string; amount: number; segments: string; record: Source }
export interface Run { iface: Id; status: "COMPLETED" | "FAULTED"; note: string }

export const OPEN_FROM = "2026-12-01";
export const SUPPLIERS: Record<string, string> = Object.fromEntries(
  ["R. Alvarez", "D. Okafor", "M. Lindqvist", "S. Haddad", "T. Nguyen", "J. Whitfield", "A. Moreau", "K. Petrov", "L. Abara", "C. Ibarra"].map((n, i) => [`PAY${1000 + i * 37}`, n]),
);
export const FUNDS = ["0100-Operating", "0200-Grants", "0300-Oversight"];
const BASE_CROSSWALK: Record<string, string> = { FMA: "0100-Operating.CC1100", OCG: "0200-Grants.CC2200", RSA: "0200-Grants.CC2400" };

export class Refused extends Error {}

export class Engine {
  crosswalk: Record<string, string> = { ...BASE_CROSSWALK };
  posted = new Map<string, Posted>();
  faults: Fault[] = [];
  received = new Map<string, { iface: Id; amount: number }>();
  control: Partial<Record<Id, { count: number; amount: number }>> = {};
  runs: Run[] = [];
  log: string[] = [];
  private nextFault = 1;
  private outage = new Set<Id>(["grants"]);

  constructor(private transform: (id: Id) => Mapped) {}

  iface(id: string): Interface {
    const found = INTERFACES.find((i) => i.id === id);
    if (!found) throw new Refused(`No interface named ${id}`);
    return found;
  }

  run(id: Id): Run {
    const iface = this.iface(id);
    const file = this.transform(id);
    const amounts = file.records.map((r) => cents(r[iface.amountField] as number));
    if (file.records.length !== file.controlCount || sum(amounts) !== cents(file.controlAmount)) {
      return this.finish({ iface: id, status: "FAULTED", note: "Control totals do not match the file. Nothing was loaded." });
    }
    // Simulated: the grants import endpoint is down for the first call only.
    if (this.outage.delete(id)) {
      return this.finish({ iface: id, status: "FAULTED", note: "Fusion import service answered 503. Nothing was posted. Run again to retry; records already posted are skipped." });
    }
    this.control[id] = { count: file.controlCount, amount: file.controlAmount };
    let posted = 0, held = 0, skipped = 0;
    file.records.forEach((record, i) => {
      if (this.received.has(record.key)) { skipped++; return; }
      this.received.set(record.key, { iface: id, amount: amounts[i]! });
      if (this.load(id, record)) posted++; else held++;
    });
    const note = `${posted} posted, ${held} held, ${skipped} skipped as already received`;
    return this.finish({ iface: id, status: "COMPLETED", note });
  }

  private finish(run: Run): Run {
    this.runs.unshift(run);
    this.log.unshift(`${run.iface}: ${run.status}: ${run.note}`);
    return run;
  }

  private check(iface: Id, r: Source): [Code, string] | null {
    if (iface === "vouchers" && !SUPPLIERS[r.SupplierId ?? ""]) return ["UNKNOWN_SUPPLIER", `Payee ${r.SupplierId} is not in the supplier master`];
    if (r.AccountingDate < OPEN_FROM) return ["PERIOD_CLOSED", `Accounting date ${r.AccountingDate} is in a closed period (open from ${OPEN_FROM})`];
    if (!this.crosswalk[r.ComponentCode]) return ["NO_CROSSWALK", `Component ${r.ComponentCode} has no fund and cost center mapping`];
    return null;
  }

  private load(iface: Id, record: Source): boolean {
    const problem = this.check(iface, record);
    if (problem) {
      this.faults.push({ id: this.nextFault++, iface, record, code: problem[0], message: problem[1] });
      return false;
    }
    const amount = cents(record[this.iface(iface).amountField] as number);
    this.posted.set(record.key, { iface, key: record.key, ref: record.ref, amount, segments: this.crosswalk[record.ComponentCode]!, record });
    return true;
  }

  private replay(match: (f: Fault) => boolean): number {
    const picked = this.faults.filter(match);
    this.faults = this.faults.filter((f) => !match(f));
    return picked.filter((f) => this.load(f.iface, f.record)).length;
  }

  mapComponent(component: string, fund: string): number {
    if (!FUNDS.includes(fund)) throw new Refused("Pick a fund from the list");
    if (!this.faults.some((f) => f.record.ComponentCode === component)) throw new Refused(`Nothing is held for component ${component}`);
    this.crosswalk[component] = `${fund}.CC9000`;
    const n = this.replay((f) => f.record.ComponentCode === component);
    this.log.unshift(`Crosswalk ${component} -> ${fund}; ${n} held record(s) posted`);
    return n;
  }

  fix(faultId: number, change: { supplierId?: string; accountingDate?: string }): number {
    const fault = this.faults.find((f) => f.id === faultId);
    if (!fault) throw new Refused("That record is no longer held");
    if (fault.code === "UNKNOWN_SUPPLIER") {
      if (!SUPPLIERS[change.supplierId ?? ""]) throw new Refused("Pick a supplier from the master list");
      fault.record = { ...fault.record, SupplierId: change.supplierId };
    } else if (fault.code === "PERIOD_CLOSED") {
      const d = change.accountingDate ?? "";
      if (!/^\d{4}-\d{2}-\d{2}$/.test(d) || d < OPEN_FROM) throw new Refused(`Date must be ${OPEN_FROM} or later`);
      fault.record = { ...fault.record, AccountingDate: d };
    } else throw new Refused("Map the component instead");
    const n = this.replay((f) => f.id === faultId);
    this.log.unshift(`Corrected ${fault.record.ref} and resubmitted`);
    return n;
  }

  reconciliation() {
    return INTERFACES.filter((i) => this.control[i.id]).map((i) => {
      const got = [...this.received.values()].filter((r) => r.iface === i.id);
      const post = [...this.posted.values()].filter((p) => p.iface === i.id);
      const held = this.faults.filter((f) => f.iface === i.id);
      const heldAmount = sum(held.map((f) => cents(f.record[i.amountField] as number)));
      const receivedAmount = sum(got.map((r) => r.amount));
      const postedAmount = sum(post.map((p) => p.amount));
      return {
        iface: i.id, received: got.length, receivedAmount: receivedAmount / 100,
        posted: post.length, postedAmount: postedAmount / 100,
        held: held.length, heldAmount: heldAmount / 100,
        balanced: got.length === post.length + held.length && receivedAmount === postedAmount + heldAmount && receivedAmount === cents(this.control[i.id]!.amount),
      };
    });
  }

  snapshot() {
    return {
      interfaces: INTERFACES, runs: this.runs, faults: this.faults, posted: [...this.posted.values()],
      reconciliation: this.reconciliation(), crosswalk: this.crosswalk, log: this.log.slice(0, 20), funds: FUNDS, suppliers: SUPPLIERS, openFrom: OPEN_FROM,
    };
  }
}

export const cents = (n: number) => Math.round(n * 100);
const sum = (ns: number[]) => ns.reduce((a, b) => a + b, 0);
