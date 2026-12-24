import type { Period, Policy, Source, TeamId, Txn, Vendor } from "./types";

export interface Team {
  id: TeamId;
  name: string;
  blurb: string;
  policy: Policy;
  vendors: Vendor[];
  budget: Record<string, number>;
  txns: Record<Period, Txn[]>;
}

export const ACCOUNTS: Record<string, string> = {
  "1400": "Prepaid expenses",
  "2100": "Accrued liabilities",
  "6100": "Cloud hosting",
  "6200": "Software",
  "6300": "Professional services",
  "6400": "Facilities",
  "6500": "Marketing",
  "6600": "Freight",
};

// The two exports spell dates, amounts and accounts differently; these readers are the only place that knows it.
interface LedgerA { vendor: string; tran_date: string; amount: string; acct: string; memo: string; doc: string }
interface LedgerB { Payee: string; TxnDate: string; Amount: number; Category: string; Memo: string; DocNumber: string }
interface Card { merchant: string; posted: string; cents: number; code: string }

const cents = (text: string) => Math.round(Number(text.replace(/,/g, "")) * 100);
const serviceOf = (memo: string, date: string) => /svc (\d{4}-\d{2})/.exec(memo)?.[1] ?? date.slice(0, 7);
const accountNamed = (name: string) => Object.keys(ACCOUNTS).find((k) => ACCOUNTS[k] === name) ?? "6200";

export function fromLedgerA(r: LedgerA, id: string): Txn {
  const [m, d, y] = r.tran_date.split("/");
  const date = `${y}-${m}-${d}`;
  return { id, source: "ledger-a", rawName: r.vendor, date, service: serviceOf(r.memo, date), cents: cents(r.amount), account: r.acct, memo: r.memo, doc: r.doc };
}

export function fromLedgerB(r: LedgerB, id: string): Txn {
  return { id, source: "ledger-b", rawName: r.Payee, date: r.TxnDate, service: serviceOf(r.Memo, r.TxnDate), cents: Math.round(r.Amount * 100), account: accountNamed(r.Category), memo: r.Memo, doc: r.DocNumber };
}

export function fromCard(r: Card, id: string): Txn {
  return { id, source: "card", rawName: r.merchant, date: r.posted, service: r.posted.slice(0, 7), cents: r.cents, account: r.code, memo: "Company card", doc: id };
}

const a = (vendor: string, tran_date: string, amount: string, acct: string, memo: string, doc: string): LedgerA => ({ vendor, tran_date, amount, acct, memo, doc });
const b = (Payee: string, TxnDate: string, Amount: number, Category: string, Memo: string, DocNumber: string): LedgerB => ({ Payee, TxnDate, Amount, Category, Memo, DocNumber });
const c = (merchant: string, posted: string, amount: number, code: string): Card => ({ merchant, posted, cents: Math.round(amount * 100), code });

function load(prefix: string, as: LedgerA[], bs: LedgerB[], cs: Card[]): Txn[] {
  const sources: [Source, Txn[]][] = [
    ["ledger-a", as.map((r, i) => fromLedgerA(r, `${prefix}-a${i + 1}`))],
    ["ledger-b", bs.map((r, i) => fromLedgerB(r, `${prefix}-b${i + 1}`))],
    ["card", cs.map((r, i) => fromCard(r, `${prefix}-c${i + 1}`))],
  ];
  return sources.flatMap(([, rows]) => rows);
}

const k = (n: number) => n * 100;
const months = (...v: number[]) => v.map(k);

const harbor: Team = {
  id: "harbor",
  name: "Harbor Robotics",
  blurb: "Software and robotics company. The controller lets the agent post up to $5,000 on its own.",
  policy: { limitCents: k(5000), tolerancePct: 10, annualAsPrepaid: true, alwaysAsk: [] },
  vendors: [
    { id: "nimbus", name: "Nimbus Cloud", aliases: ["nimbus cloud", "nimbus cloud inc", "nmbs*cloud"], account: "6100", history: months(18200, 19900, 17400, 22800, 24100, 21500) },
    { id: "helix", name: "Helix Consulting", aliases: ["helix consulting", "helix consulting llc"], account: "6300", history: months(3900, 4000, 4100, 4000, 3950, 4050) },
    { id: "quill", name: "Quill Docs", aliases: ["quill docs", "quill"], account: "6200", history: months(640, 640, 640, 640, 640, 640), contract: { cents: k(640), ends: "2027-03-31", note: "40 seats, billed monthly" } },
    { id: "northlane", name: "Northlane Office", aliases: ["northlane office", "northlane properties"], account: "6400", history: months(8500, 8500, 8500, 8500, 8500, 8500), contract: { cents: k(8500), ends: "2028-01-31", note: "Office lease" } },
    { id: "brightline", name: "Brightline Media", aliases: ["brightline media"], account: "6500", history: months(2500, 2500, 2500, 2500, 2500, 2500), contract: { cents: k(2500), ends: "2026-10-31", note: "Retainer" } },
    { id: "sentry", name: "Watchpost Security", aliases: ["watchpost security", "watchpost"], account: "6200", history: months(0, 0, 0, 0, 0, 0) },
    { id: "parcel", name: "Parcel Point", aliases: ["parcel point"], account: "6600", history: months(1180, 1240, 1210, 1190, 1230, 1200) },
  ],
  budget: { "6100": k(20000), "6200": k(3000), "6300": k(4000), "6400": k(8500), "6500": k(2500), "6600": k(1300) },
  txns: {
    "2026-11": load("h11",
      [
        a("Northlane Properties", "11/01/2026", "8,500.00", "6400", "November rent", "NL-1101"),
        a("Watchpost Security", "11/04/2026", "14,400.00", "6200", "Annual license Nov 2026 to Oct 2027", "WP-7781"),
        a("Parcel Point", "11/18/2026", "1,215.00", "6600", "Freight", "PP-553"),
      ],
      [
        b("Northlane Office", "2026-11-01", 8500, "Facilities", "Rent", "NL-1101"),
        b("HLX CONSULT GRP", "2026-11-28", 4050, "Professional services", "Advisory", "HX-90"),
      ],
      [c("NMBS*CLOUD 4471", "2026-11-03", 212.4, "6100")]),
    "2026-12": load("h12",
      [
        a("Northlane Properties", "12/01/2026", "8,500.00", "6400", "December rent", "NL-1201"),
        a("Nimbus Cloud Inc", "12/03/2026", "23,180.00", "6100", "Usage svc 2026-11", "NB-3302"),
      ],
      [b("Quill Docs", "2026-12-04", 640, "Software", "Seats svc 2026-11", "Q-2211")],
      [c("NMBS*CLOUD 4471", "2026-12-03", 198.1, "6100")]),
  },
};

const cedar: Team = {
  id: "cedar",
  name: "Cedar Freight",
  blurb: "Regional freight firm. A tighter team: anything over $1,500 goes to a person, and annual bills are expensed when paid.",
  policy: { limitCents: k(1500), tolerancePct: 5, annualAsPrepaid: false, alwaysAsk: [] },
  vendors: [
    { id: "fuelco", name: "Ridgeway Fuel", aliases: ["ridgeway fuel", "ridgeway fuel co"], account: "6600", history: months(9100, 10400, 9800, 11200, 10900, 12100) },
    { id: "yard", name: "Mill Street Yard", aliases: ["mill street yard"], account: "6400", history: months(3200, 3200, 3200, 3200, 3200, 3200), contract: { cents: k(3200), ends: "2027-06-30", note: "Yard lease" } },
    { id: "route", name: "Routewise", aliases: ["routewise", "routewise software"], account: "6200", history: months(890, 890, 890, 890, 890, 890), contract: { cents: k(890), ends: "2027-02-28", note: "Dispatch software" } },
    { id: "audit", name: "Lowell and Park", aliases: ["lowell and park", "lowell & park cpas"], account: "6300", history: months(1200, 1200, 1250, 1200, 1200, 1200) },
    { id: "permit", name: "StateLine Permits", aliases: ["stateline permits"], account: "6200", history: months(0, 0, 0, 0, 0, 0) },
  ],
  budget: { "6200": k(1500), "6300": k(1200), "6400": k(3200), "6600": k(11000) },
  txns: {
    "2026-11": load("c11",
      [
        a("Mill Street Yard", "11/02/2026", "3,200.00", "6400", "Yard rent", "MS-11"),
        a("StateLine Permits", "11/09/2026", "4,800.00", "6200", "Annual permit 2027", "SL-204"),
      ],
      [
        b("Lowell & Park CPAs", "2026-11-20", 1200, "Professional services", "Monthly bookkeeping review", "LP-311"),
        b("Lowell and Park", "2026-11-21", 1200, "Professional services", "Monthly review", "LP-312"),
      ],
      [c("RDGWY FUEL #22", "2026-11-14", 486.75, "6600")]),
    "2026-12": load("c12",
      [a("Ridgeway Fuel Co", "12/02/2026", "11,640.00", "6600", "Bulk fuel svc 2026-11", "RF-88")],
      [b("Routewise Software", "2026-12-03", 890, "Software", "Dispatch svc 2026-11", "RW-118"), b("Mill Street Yard", "2026-12-02", 3200, "Facilities", "Yard rent", "MS-12")],
      []),
  },
};

export const TEAMS: Record<TeamId, Team> = { harbor, cedar };
