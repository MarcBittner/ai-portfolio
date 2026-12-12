import type { TerminalRow } from "./data.ts";
import type { InvoiceLine } from "./data.ts";

export type Want = [verdict: string, rules: string[], allowed: number];

export const SAMPLE: Record<string, Want> = {
  L1: ["ok", [], 800],
  L2: ["dispute", ["FREE_TIME"], 800],
  L3: ["dispute", ["HOLD"], 800],
  L4: ["dispute", ["AFTER_END"], 800],
  L5: ["dispute", ["CLOSED"], 1200],
  L6: ["dispute", ["NO_APPOINTMENT"], 600],
  L7: ["dispute", ["RATE"], 600],
  L8: ["dispute", ["DUPLICATE"], 0],
  L9: ["review", ["FEED_CONFLICT"], 1200],
  L10: ["dispute", ["LATE_INVOICE"], 0],
  L11: ["ok", [], 450],
};
export const SAMPLE_TOTALS = { billed: 10890, dispute: 3640, review: 400 };
export const AFTER_CONGESTION_NOTICE = 4240;

const E = (line: string, container: string, charge: "demurrage" | "detention", from: string, to: string, rate: number): InvoiceLine => ({
  line, container, charge, from, to, rate,
});

export const EDGE: { name: string; line: InvoiceLine; rows: TerminalRow[]; issued: string; want: Want }[] = [
  {
    name: "invoiced on day 30 is in time",
    line: E("E1", "ZZZU2000001", "detention", "2026-11-07", "2026-11-08", 150),
    rows: [["ZZZU2000001", "OGF", "2026-11-02T08:00"], ["ZZZU2000001", "IGE", "2026-11-08T08:00"]],
    issued: "2026-12-08", want: ["ok", [], 300],
  },
  {
    name: "invoiced on day 31 is late",
    line: E("E2", "ZZZU2000002", "detention", "2026-11-07", "2026-11-08", 150),
    rows: [["ZZZU2000002", "OGF", "2026-11-02T08:00"], ["ZZZU2000002", "IGE", "2026-11-08T08:00"]],
    issued: "2026-12-09", want: ["dispute", ["LATE_INVOICE"], 0],
  },
  {
    name: "holiday and weekend do not use up demurrage free time",
    line: E("E3", "ZZZU2000003", "demurrage", "2026-12-01", "2026-12-02", 200),
    rows: [["ZZZU2000003", "AVL", "2026-11-24T08:00"], ["ZZZU2000003", "OGF", "2026-12-02T08:00"]],
    issued: "2026-12-09", want: ["dispute", ["FREE_TIME"], 200],
  },
  {
    name: "no gate-out event goes to a person",
    line: E("E4", "ZZZU2000004", "demurrage", "2026-11-07", "2026-11-10", 200),
    rows: [["ZZZU2000004", "AVL", "2026-11-02T08:00"]],
    issued: "2026-11-30", want: ["review", ["MISSING_EVENT"], 800],
  },
  {
    name: "rate under tariff is accepted",
    line: E("E5", "ZZZU2000005", "detention", "2026-11-07", "2026-11-09", 120),
    rows: [["ZZZU2000005", "OGF", "2026-11-02T08:00"], ["ZZZU2000005", "IGE", "2026-11-09T08:00"]],
    issued: "2026-11-30", want: ["ok", [], 360],
  },
];

export const NOTICES: [text: string, want: [string, string] | null][] = [
  ["No empty return appointments were available on November 11 and November 12, 2026.", ["2026-11-11", "2026-11-12"]],
  ["Empty return slots were unavailable November 3 through 5.", ["2026-11-03", "2026-11-05"]],
  ["Some customers may see delays next week.", null],
  ["The office will be closed on December 24 for a staff event.", null],
];
