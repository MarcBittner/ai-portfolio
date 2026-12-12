export type Charge = "demurrage" | "detention";

export interface InvoiceLine {
  line: string;
  container: string;
  charge: Charge;
  from: string;
  to: string;
  rate: number;
}

export interface Tariff {
  rate: number;
  freeDays: number;
  freeCounts: "working days" | "calendar days";
  start: string;
  end: string;
}

export const INVOICE = { number: "INV-48213", carrier: "Example Ocean Line (fictional)", issued: "2026-11-30" };

export const TARIFF: Record<Charge, Tariff> = {
  demurrage: { rate: 200, freeDays: 4, freeCounts: "working days", start: "available", end: "gate_out" },
  detention: { rate: 150, freeDays: 4, freeCounts: "calendar days", start: "gate_out", end: "empty_return" },
};
export const HOLIDAYS = new Set(["2026-11-26"]);
export const INVOICE_WINDOW_DAYS = 30;

const L = (line: string, container: string, charge: Charge, from: string, to: string, rate: number): InvoiceLine => ({
  line, container, charge, from, to, rate,
});

export const LINES: InvoiceLine[] = [
  L("L1", "ZZZU1000001", "demurrage", "2026-11-07", "2026-11-10", 200),
  L("L2", "ZZZU1000002", "demurrage", "2026-11-05", "2026-11-10", 200),
  L("L3", "ZZZU1000003", "demurrage", "2026-11-14", "2026-11-20", 200),
  L("L4", "ZZZU1000004", "demurrage", "2026-11-21", "2026-11-27", 200),
  L("L5", "ZZZU1000005", "demurrage", "2026-11-21", "2026-11-27", 200),
  L("L6", "ZZZU1000006", "detention", "2026-11-07", "2026-11-12", 150),
  L("L7", "ZZZU1000007", "detention", "2026-11-14", "2026-11-17", 185),
  L("L8", "ZZZU1000001", "demurrage", "2026-11-07", "2026-11-10", 200),
  L("L9", "ZZZU1000008", "demurrage", "2026-11-07", "2026-11-12", 200),
  L("L10", "ZZZU1000009", "detention", "2026-10-10", "2026-10-13", 150),
  L("L11", "ZZZU1000010", "detention", "2026-11-21", "2026-11-23", 150),
];

export type TerminalRow = [container: string, code: string, ts: string];
export type CarrierRow = [container: string, name: string, day: string];

export const TERMINAL_FEED: TerminalRow[] = [
  ["ZZZU1000001", "AVL", "2026-11-02T07:10"], ["ZZZU1000001", "OGF", "2026-11-10T14:02"],
  ["ZZZU1000002", "AVL", "2026-11-02T07:10"], ["ZZZU1000002", "OGF", "2026-11-10T09:40"],
  ["ZZZU1000003", "AVL", "2026-11-09T06:55"], ["ZZZU1000003", "CUS-H", "2026-11-16T08:00"],
  ["ZZZU1000003", "CUS-R", "2026-11-18T16:30"], ["ZZZU1000003", "OGF", "2026-11-20T11:15"],
  ["ZZZU1000004", "AVL", "2026-11-16T07:00"], ["ZZZU1000004", "OGF", "2026-11-24T13:20"],
  ["ZZZU1000005", "AVL", "2026-11-16T07:00"], ["ZZZU1000005", "OGF", "2026-11-27T10:05"],
  ["*", "CLOSED", "2026-11-26T00:00"],
  ["ZZZU1000006", "OGF", "2026-11-02T12:00"], ["ZZZU1000006", "NOAPPT", "2026-11-09T05:00"],
  ["ZZZU1000006", "NOAPPT", "2026-11-10T05:00"], ["ZZZU1000006", "IGE", "2026-11-12T15:45"],
  ["ZZZU1000007", "OGF", "2026-11-09T09:30"], ["ZZZU1000007", "IGE", "2026-11-17T10:10"],
  ["ZZZU1000008", "AVL", "2026-11-02T07:10"], ["ZZZU1000008", "OGF", "2026-11-10T17:48"],
  ["ZZZU1000009", "OGF", "2026-10-05T10:00"], ["ZZZU1000009", "IGE", "2026-10-13T10:00"],
  ["ZZZU1000010", "OGF", "2026-11-16T08:20"], ["ZZZU1000010", "IGE", "2026-11-23T09:05"],
  ["ZZZU1000002", "OGF", "2026-11-10T09:40"],
];

export const CARRIER_FEED: CarrierRow[] = [
  ["ZZZU1000001", "Available for pickup", "11/02/2026"], ["ZZZU1000001", "Full out", "11/10/2026"],
  ["ZZZU1000002", "Available for pickup", "11/02/2026"],
  ["ZZZU1000003", "Customs hold", "11/16/2026"], ["ZZZU1000003", "Hold released", "11/18/2026"],
  ["ZZZU1000004", "Full out", "11/24/2026"],
  ["ZZZU1000005", "Available for pickup", "11/16/2026"],
  ["ZZZU1000006", "Empty returned", "11/12/2026"],
  ["ZZZU1000007", "Full out", "11/09/2026"],
  ["ZZZU1000008", "Full out", "11/12/2026"],
  ["ZZZU1000009", "Empty returned", "10/13/2026"],
  ["ZZZU1000010", "Full out", "11/16/2026"],
  ["ZZZU1000010", "Reefer plug check", "11/17/2026"],
];

export const NOTICES: Record<string, string> = {
  congestion: "Terminal advisory: no empty return appointments were available on November 11 and "
    + "November 12, 2026 because the yard was full.",
  vague: "Terminal advisory: some customers may see delays next week. We appreciate your patience.",
};
