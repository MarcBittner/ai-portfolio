import { showDay } from "./dates";
import type { ActivityRow, RegisterRow, Standard, WarehouseFile, WarehouseRow } from "./files";
import { HORIZON } from "./plan";
import type { FixKind, Rules } from "./rules";

export type Code =
  | "flagged-trading" | "two-places" | "tamper" | "unknown-trading" | "flagged-on-shelf"
  | "unreadable" | "register-unclear" | "duplicate" | "trading-on-shelf" | "not-in-bin"
  | "no-standard" | "not-in-register" | "return-not-booked" | "model-mismatch"
  | "wrong-key" | "old-firmware"
  | "missing" | "shipped-silent" | "return-overdue" | "moved-merchant" | "no-certificate";

export type Owner = "Security" | "Warehouse" | "Our register";
export interface Cause {
  name: string;
  owner: Owner;
  resolve?: FixKind | "count";
  rule: string;
  action: string;
}

/** Listed most serious first. A unit is filed under the first cause that applies. */
export const CAUSES: Record<Code, Cause> = {
  "flagged-trading": {
    name: "Lost, stolen or retired, and taking payments", owner: "Security",
    rule: "The unit was flagged or scrapped, and it made a sale after that date.",
    action: "Block the serial at the processor, call the merchant, keep the unit for inspection",
  },
  "two-places": {
    name: "One serial in two places", owner: "Security",
    rule: "The same serial sold at two merchants within a day, or was found in the bin while selling at a merchant.",
    action: "Treat as a possible copied or swapped terminal: block the serial and inspect both units",
  },
  tamper: {
    name: "Tamper alert", owner: "Security",
    rule: "The unit reported a tamper alert and nobody has marked it compromised.",
    action: "Take out of use, keep for inspection, mark as compromised",
  },
  "unknown-trading": {
    name: "Taking payments, not in our register", owner: "Security",
    rule: "The unit makes sales but the device register has no line for it.",
    action: "Find out what the unit is and who installed it, then register or block it",
  },
  "flagged-on-shelf": {
    name: "Lost, stolen or retired, on the ready shelf", owner: "Security",
    rule: "The warehouse calls it ready, the register has it as lost, stolen, compromised or retired, or another line has it as scrapped. It never ships again from here.",
    action: "Quarantine, do not ship, inspect for tampering",
  },
  unreadable: {
    name: "Serial cannot be read", owner: "Warehouse",
    rule: "The serial number in the report is damaged, so the line proves nothing.",
    action: "Send the line again with the serial as text",
  },
  "register-unclear": {
    name: "Register state not clear", owner: "Our register",
    rule: "The register has the serial in a state this tool does not know. It is held, because the word may mean lost.",
    action: "Correct the state in the register",
  },
  duplicate: {
    name: "Listed twice", owner: "Warehouse", resolve: "count",
    rule: "The same serial is on two lines of the warehouse report. One serial is one terminal.",
    action: "Count the bin and scan the serial",
  },
  "trading-on-shelf": {
    name: "On the shelf, yet selling at a merchant", owner: "Warehouse", resolve: "count",
    rule: "A sale came in after the day the unit was put on the shelf. It cannot be in both places.",
    action: "Count the bin and scan the serial",
  },
  "not-in-bin": {
    name: "Counted, not in the bin", owner: "Warehouse",
    rule: "The bin count did not find the unit. It is no longer stock.",
    action: "Remove from the ready report and explain the loss",
  },
  "no-standard": {
    name: "Model has no standard", owner: "Our register",
    rule: "There is no firmware and key standard for this model, so nobody can say it is ready.",
    action: "Hold until the model is on the standards sheet",
  },
  "not-in-register": {
    name: "Not in our register", owner: "Our register", resolve: "inspect",
    rule: "The unit is on the shelf but the register has no line for it. It must be inspected and booked in first.",
    action: "Inspect seals and serial label, then book in",
  },
  "return-not-booked": {
    name: "Return not booked in", owner: "Our register", resolve: "inspect",
    rule: "The register still has the unit at a merchant. A return is inspected before it goes out again.",
    action: "Inspect the return, then book it to stock",
  },
  "model-mismatch": {
    name: "Two different models on record", owner: "Our register", resolve: "inspect",
    rule: "Warehouse and register name a different model for the same serial.",
    action: "Read the model from the label and correct the wrong record",
  },
  "wrong-key": {
    name: "Wrong payment key", owner: "Warehouse", resolve: "key",
    rule: "The key in the unit is not the one the standard asks for, or is blank. The merchant could not take a card.",
    action: "Inject the standard key",
  },
  "old-firmware": {
    name: "Firmware below standard", owner: "Warehouse", resolve: "firmware",
    rule: "The firmware is older than the standard for this model, or cannot be read.",
    action: "Update the firmware before staging",
  },
  missing: {
    name: "In stock on our register, unknown to the warehouse", owner: "Warehouse",
    rule: "The register has it in stock, the warehouse report does not list it.",
    action: "Find it, or report it lost",
  },
  "shipped-silent": {
    name: "Shipped, never switched on", owner: "Our register",
    rule: "Shipped longer ago than the limit and no sale since.",
    action: "Ask the merchant whether it arrived",
  },
  "return-overdue": {
    name: "Return overdue", owner: "Our register",
    rule: "The merchant was asked to send it back longer ago than the limit and the warehouse has not received it.",
    action: "Chase the return or charge for the unit",
  },
  "moved-merchant": {
    name: "Selling at another merchant than registered", owner: "Our register",
    rule: "The latest sale came from a different merchant than the one in the register.",
    action: "Confirm the move with the merchant and correct the register",
  },
  "no-certificate": {
    name: "Scrapped without a certificate", owner: "Warehouse",
    rule: "The warehouse scrapped it and gave no destruction certificate.",
    action: "Send the destruction certificate",
  },
};
const ORDER = Object.keys(CAUSES) as Code[];

export interface Decisions {
  fixes: FixKind[];
  counts: Record<string, "found" | "missing">;
  blocked: string[];
}
export const NO_DECISIONS: Decisions = { fixes: [], counts: {}, blocked: [] };

export interface Finding { code: Code; text: string }
export interface Unit {
  serial: string;
  model: string;
  shelf: boolean;
  readyLines: number;
  warehouse: WarehouseRow[];
  register: RegisterRow | null;
  sales: ActivityRow[];
  findings: Finding[];
  state: "usable" | "fixing" | "blocked" | "elsewhere";
  fromWeek: number | null;
  zerosLost: boolean;
}
export interface ModelCount {
  reported: number;
  usable: number;
  fixing: number;
  causes: Partial<Record<Code, number>>;
}
export interface Reconciled { units: Unit[]; models: Record<string, ModelCount> }

export interface ReconcileInput {
  warehouse: WarehouseFile;
  register: RegisterRow[];
  activity: ActivityRow[];
  standards: Record<string, Standard>;
  rules: Rules;
  today: number;
  decisions: Decisions;
}

/** Spreadsheets drop leading zeros. Two serials that differ only in them become one, which is then held as a duplicate. */
const keyOf = (serial: string) => (/^\d+$/.test(serial) ? serial.replace(/^0+(?=\d)/, "") : serial);

function olderThan(have: string, need: string): boolean {
  const parts = (v: string) => /^v?(\d+(?:\.\d+)*)$/i.exec(v.trim())?.[1].split(".").map(Number);
  const a = parts(have), b = parts(need);
  if (!a || !b) return true;
  for (let i = 0; i < Math.max(a.length, b.length); i++) {
    if ((a[i] ?? 0) !== (b[i] ?? 0)) return (a[i] ?? 0) < (b[i] ?? 0);
  }
  return false;
}

const FLAGGED = new Set(["LOST", "STOLEN", "COMPROMISED", "RETIRED"]);
const RECENT_DAYS = 30;

export function reconcile(input: ReconcileInput): Reconciled {
  const byKey = new Map<string, { w: WarehouseRow[]; r: RegisterRow | null; a: ActivityRow[]; names: Set<string> }>();
  const at = (serial: string) => {
    const key = keyOf(serial);
    let e = byKey.get(key);
    if (!e) byKey.set(key, (e = { w: [], r: null, a: [], names: new Set() }));
    e.names.add(serial);
    return e;
  };
  for (const w of input.warehouse.rows) at(w.serial).w.push(w);
  for (const r of input.register) {
    const e = at(r.serial);
    const flaggedWins = e.r && FLAGGED.has(r.state) && !FLAGGED.has(e.r.state) && r.since === e.r.since;
    if (!e.r || flaggedWins || (r.since ?? 0) > (e.r.since ?? 0)) e.r = r;
  }
  for (const a of input.activity) at(a.serial).a.push(a);

  const units: Unit[] = [];
  const models: Record<string, ModelCount> = {};
  const count = (m: string) => (models[m] ??= { reported: 0, usable: 0, fixing: 0, causes: {} });
  const addCause = (m: ModelCount, code: Code, n: number) => { m.causes[code] = (m.causes[code] ?? 0) + n; };

  for (const e of byKey.values()) {
    const serial = [...e.names].sort((a, b) => b.length - a.length)[0];
    const sales = [...e.a].sort((a, b) => b.lastSale - a.lastSale);
    const ready = e.w.filter((w) => w.status === "READY");
    let findings = findAll(serial, e.w, ready, e.r, sales, input);
    const counted = input.decisions.counts[serial];
    if (counted) findings = applyCount(findings, counted);
    findings.sort((a, b) => ORDER.indexOf(a.code) - ORDER.indexOf(b.code));

    const unit: Unit = {
      serial, model: ready[0]?.model ?? e.w[0]?.model ?? e.r?.model ?? "", shelf: ready.length > 0, readyLines: ready.length,
      warehouse: e.w, register: e.r, sales, findings, state: "elsewhere", fromWeek: null, zerosLost: e.names.size > 1,
    };
    units.push(unit);
    if (!unit.shelf) continue;

    const m = count(unit.model);
    m.reported += ready.length;
    const waits = findings.map((f) => {
      const how = CAUSES[f.code].resolve;
      return how && how !== "count" && input.decisions.fixes.includes(how) ? input.rules.fixes[how].weeks : Infinity;
    });
    const wait = Math.max(0, ...waits);
    if (wait === Infinity) {
      unit.state = "blocked";
      addCause(m, findings[0].code, ready.length);
      continue;
    }
    unit.fromWeek = 1 + wait;
    unit.state = findings.length ? "fixing" : "usable";
    if (findings.length) m.fixing++; else m.usable++;
    if (ready.length > 1) addCause(m, "duplicate", ready.length - 1);
  }
  for (const u of input.warehouse.unreadable) {
    if (!u.ready) continue;
    const m = count(u.model);
    m.reported++;
    addCause(m, "unreadable", 1);
  }
  return { units, models };
}

function findAll(serial: string, all: WarehouseRow[], ready: WarehouseRow[], reg: RegisterRow | null, sales: ActivityRow[], input: ReconcileInput): Finding[] {
  const out: Finding[] = [];
  const add = (code: Code, text: string) => out.push({ code, text });
  const { today, rules } = input;
  const last = sales[0];
  const saleText = last ? `last sale ${showDay(last.lastSale)} at ${last.merchant || "an unnamed merchant"}` : "no sale on record";
  const flagged = reg && FLAGGED.has(reg.state) ? reg : null;
  const word = flagged?.state.toLowerCase();
  const scrapped = all.find((w) => w.status === "SCRAPPED");
  const onHand = all.some((w) => ["READY", "ALLOCATED", "RETURNED", "REPAIR"].includes(w.status));

  if (last) {
    const after = (since: number | null) => (since === null ? today - last.lastSale <= RECENT_DAYS : last.lastSale > since);
    if (flagged && after(flagged.since)) {
      add("flagged-trading", `${word}${flagged.since === null ? "" : ` since ${showDay(flagged.since)}`}, ${saleText}`);
    } else if (scrapped && after(scrapped.movedOn)) add("flagged-trading", `scrapped by the warehouse, ${saleText}`);

    const other = sales.find((s) => s.merchant !== last.merchant && last.lastSale - s.lastSale <= 1);
    if (other) add("two-places", `sold at ${last.merchant} on ${showDay(last.lastSale)} and at ${other.merchant} on ${showDay(other.lastSale)}`);
    if (sales.some((s) => s.tamper) && !flagged) add("tamper", `tamper alert, ${saleText}`);
  }

  if (ready.length) {
    const w = ready[0];
    const model = input.standards[w.model];
    if (flagged) add("flagged-on-shelf", `register: ${word}, warehouse: ready in ${w.bin || "an unnamed bin"}`);
    else if (scrapped) add("flagged-on-shelf", `scrapped by the warehouse on one line, ready in ${w.bin || "an unnamed bin"} on another`);
    if (reg?.state === "UNCLEAR") add("register-unclear", `register says "${reg.stateText}"`);
    if (all.length > 1) add("duplicate", `on ${all.length} lines: ${all.map((x) => `${x.bin || "no bin"} (${x.status.toLowerCase()})`).join(", ")}`);
    if (last) {
      const shelved = Math.max(...ready.map((x) => x.movedOn ?? -1));
      if (shelved < 0 ? today - last.lastSale <= RECENT_DAYS : last.lastSale > shelved) {
        add("trading-on-shelf", `${shelved < 0 ? "no shelf date" : `on the shelf since ${showDay(shelved)}`}, ${saleText}`);
      }
    }
    if (!model) add("no-standard", `no standard for model "${w.model}"`);
    if (!reg) add("not-in-register", "no line in the register");
    else {
      if (reg.state === "LIVE" || reg.state === "RETURNING") {
        add("return-not-booked", `register: ${reg.state.toLowerCase()}${reg.merchant ? ` at ${reg.merchant}` : ""}`);
      }
      if (reg.model && ready.some((x) => x.model !== reg.model)) add("model-mismatch", `warehouse: ${w.model}, register: ${reg.model}`);
    }
    if (model) {
      const key = ready.find((x) => x.key !== model.key);
      const fw = ready.find((x) => olderThan(x.firmware, model.minFirmware));
      if (key) add("wrong-key", `key ${key.key || "blank"}, standard ${model.key}`);
      if (fw) add("old-firmware", `firmware ${fw.firmware || "blank"}, standard ${model.minFirmware}`);
    }
    return out;
  }

  if (!reg && last && today - last.lastSale <= RECENT_DAYS && !scrapped) add("unknown-trading", saleText);
  if (reg?.state === "STOCK" && !all.length) add("missing", `in stock since ${reg.since === null ? "an unknown date" : showDay(reg.since)}, not in the warehouse report`);
  const shipped = all.find((w) => w.status === "SHIPPED");
  if (shipped?.movedOn != null && today - shipped.movedOn > rules.silentDays && (!last || last.lastSale < shipped.movedOn)) {
    add("shipped-silent", `shipped ${showDay(shipped.movedOn)}, ${saleText}`);
  }
  if (reg?.state === "RETURNING" && !onHand && reg.since !== null && today - reg.since > rules.overdueDays) {
    add("return-overdue", `asked back ${showDay(reg.since)} from ${reg.merchant || "an unnamed merchant"}`);
  }
  if (reg?.state === "LIVE" && last && reg.merchant && last.merchant !== reg.merchant && last.lastSale > (reg.since ?? 0)) {
    add("moved-merchant", `register: ${reg.merchant}, ${saleText}`);
  }
  if (scrapped && !scrapped.certificate) add("no-certificate", `scrapped${scrapped.movedOn === null ? "" : ` ${showDay(scrapped.movedOn)}`}, certificate blank`);
  return out;
}

function applyCount(findings: Finding[], counted: "found" | "missing"): Finding[] {
  const open = findings.filter((f) => CAUSES[f.code].resolve === "count");
  if (!open.length) return findings;
  const rest = findings.filter((f) => !open.includes(f));
  if (counted === "missing") {
    const security = rest.filter((f) => CAUSES[f.code].owner === "Security");
    return [...security, { code: "not-in-bin", text: `not found in the bin count, before that ${open[0].text}` }];
  }
  const selling = open.find((f) => f.code === "trading-on-shelf");
  if (selling && !rest.some((f) => f.code === "two-places")) rest.push({ code: "two-places", text: `found in the bin count, yet ${selling.text}` });
  return rest;
}

/** Units that become usable, by model and week. Index 0 is not used. */
export function supplyByWeek(r: Reconciled): Record<string, number[]> {
  const out: Record<string, number[]> = {};
  for (const u of r.units) {
    if (u.fromWeek === null || u.fromWeek > HORIZON) continue;
    (out[u.model] ??= Array<number>(HORIZON + 1).fill(0))[u.fromWeek]++;
  }
  return out;
}

export interface Repairable { model: string; kinds: FixKind[]; count: number }

/** Units on the shelf that nothing but an ordered fix is holding back, grouped by the fixes they need. */
export function repairable(r: Reconciled): Repairable[] {
  const groups = new Map<string, Repairable>();
  for (const u of r.units) {
    if (!u.shelf || !u.findings.length) continue;
    const kinds = [...new Set(u.findings.map((f) => CAUSES[f.code].resolve))].sort();
    if (kinds.some((k) => !k || k === "count")) continue;
    const id = `${u.model}|${kinds.join()}`;
    const g = groups.get(id);
    if (g) g.count++;
    else groups.set(id, { model: u.model, kinds: kinds as FixKind[], count: 1 });
  }
  return [...groups.values()];
}
