import { steady } from "./run";
import { clock } from "./time";
import type { Setup } from "./types";
import { COLUMNS } from "./read";

/** The invented night: a batch with 20 calls at once ran into the account limit at 02:10. Built from fixed rules, so it is always the same. */
const FAULT: Record<string, [number, string, string]> = {
  busy: [429, "CONCURRENCY_LIMIT_EXCEEDED", "Concurrent request limit exceeded. Request blocked."],
  timeout: [0, "READ_TIMEOUT", "The adapter call timed out after 300 seconds. No answer was read."],
  parent: [400, "INVALID_KEY_OR_REF", "Invalid reference key for the parent record."],
  changed: [400, "RCRD_HAS_BEEN_CHANGED", "Record has been changed."],
  data: [400, "USER_ERROR", "Please enter value(s) for: Location"],
  dup: [400, "DUP_RCRD", "This record already exists."],
  signin: [401, "INVALID_LOGIN", "Invalid login attempt."],
};
const pad = (n: number, w = 5) => String(n).padStart(w, "0");

function build() {
  type R = { record: string; key: string; parent: string; sent: boolean; amount: number; fault: string; t: number; again?: boolean };
  const rows: R[] = [];
  const add = (record: string, key: string, parent: string, amount: number, fault: string, again = false) => {
    rows.push({ record, key, parent, sent: record !== "customerpayment", amount, fault, t: 0, again });
  };
  for (let i = 0; i < 40; i++) add("customer", `C-${pad(8100 + i)}`, "", 0, "busy");
  for (let i = 0; i < 420; i++) {
    const key = `SO-${pad(41000 + i)}`, amount = Math.round(18000 + steady(key) * 240000) / 100;
    const fault = i % 47 === 5 ? "data" : i % 15 === 3 ? "timeout" : i % 97 === 11 ? "dup" : i < 40 ? "parent" : "busy";
    add("salesorder", key, i < 40 ? `C-${pad(8100 + i)}` : `C-${pad(2000 + (i * 37) % 900)}`, amount, fault, fault === "timeout" && i % 5 === 3 && i % 4 === 0);
  }
  for (let i = 0; i < 260; i++) {
    const mine = i < 180, n = mine ? i * 2 : 0;
    add("itemfulfillment", `IF-${pad(61000 + i)}`, mine ? `SO-${pad(41000 + n)}` : `SO-${pad(39000 + Math.floor(i / 2))}`, 0, mine ? "parent" : i % 9 === 0 ? "changed" : "busy");
  }
  for (let i = 0; i < 220; i++) {
    const mine = i < 150, n = i * 2;
    add("invoice", `INV-${pad(72000 + i)}`, mine ? `SO-${pad(41000 + n)}` : i % 60 === 59 ? `SO-${pad(99000 + i)}` : `SO-${pad(39000 + Math.floor(i / 2))}`,
      Math.round(9000 + steady(`v${i}`) * 200000) / 100, mine || i % 60 === 59 ? "parent" : i % 8 === 0 ? "changed" : "busy");
  }
  for (let i = 0; i < 160; i++) {
    const mine = i < 90;
    add("customerpayment", `PAY-${pad(5300 + i, 6)}`, mine ? `INV-${pad(72000 + i)}` : `INV-${pad(70000 + i)}`,
      Math.round(9000 + steady(`p${i}`) * 200000) / 100, mine ? "parent" : i % 3 === 0 ? "timeout" : i >= 130 ? "signin" : "busy");
  }
  const lines: string[][] = [];
  rows.forEach((r, i) => { r.t = 2 * 3600 + 600 + Math.floor((i / rows.length) * 1860) + Math.floor(steady(`t${i}`) * 40); });
  let id = 7710001;
  const put = (r: R, fault: string, t: number) => {
    const [status, code, message] = FAULT[fault];
    const time = `${clock(t)}:${String(t % 60).padStart(2, "0")}`;
    lines.push([String(id++), time, r.record, r.key, r.parent, r.sent ? "yes" : "no", r.amount ? r.amount.toFixed(2) : "", String(status || ""), code, message]);
  };
  for (const r of rows) { put(r, r.fault, r.t); if (r.again) put(r, "busy", r.t + 420); }
  lines.sort((a, b) => a[1].localeCompare(b[1]) || a[0].localeCompare(b[0]));
  const csv = [COLUMNS.join(","), ...lines.map((l) => l.map((c) => (/[",]/.test(c) ? `"${c.replaceAll('"', '""')}"` : c)).join(","))].join("\n") + "\n";
  // What the practice account really holds of the calls that got no answer. The page learns it only from a lookup.
  const saved = rows.filter((r) => r.fault === "dup" || (r.fault === "timeout" && steady(`${r.key}?`) < 0.62)).map((r) => r.key);
  return { csv, saved };
}
export const SAMPLE = build();

export const OTHERS = "Web store, 5, 3, 00:00, 24:00\nWarehouse scanners, 3, 2, 05:00, 22:00\nPartner orders, 2, 4, 06:30, 24:00\n";
export const SETUP: Omit<Setup, "others"> = {
  limit: 15, spare: 1, start: 6 * 3600 + 300, cutoff: 6 * 3600 + 25 * 60, first: "salesorder", naive: 20,
  seconds: { customer: 3, salesorder: 9, itemfulfillment: 7, invoice: 8, customerpayment: 4, other: 6 },
};
