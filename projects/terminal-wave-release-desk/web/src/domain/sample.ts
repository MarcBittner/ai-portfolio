import { toCsv } from "./csv";
import { day, isoDay } from "./dates";

export const SAMPLE_DATE = "2027-01-11";
export type FileKind = "warehouse" | "register" | "activity" | "waves" | "standards" | "inbound";

type Model = "C20" | "P60" | "U10";
const FIRMWARE: Record<Model, string> = { C20: "5.10.2", P60: "7.4.0", U10: "3.2.1" };
const OLD: Record<Model, string> = { C20: "5.9.8", P60: "7.1.3", U10: "3.0.9" };
const KEY = "PAY-07";

/** Every line of the sample is invented. It is built as text, so it takes the same road as a reader's own files. */
export function sampleFiles(): Record<FileKind, string> {
  const today = day(SAMPLE_DATE)!;
  const ago = (n: number) => isoDay(today - n);
  let seed = 20270111;
  const rnd = (n: number) => {
    seed = (seed * 48271) % 2147483647;
    return Math.floor((seed / 2147483647) * n);
  };
  const next: Record<Model, number> = { C20: 418207, P60: 731044, U10: 102533 };
  const serial = (m: Model) => {
    next[m] += 3 + rnd(41);
    return m === "C20" ? `0020${next[m]}` : m === "P60" ? `P6K${next[m]}` : `10${next[m]}88`;
  };
  const merchant = () => `M-${1000 + rnd(900)}`;
  const bin = () => `${"ABCD"[rnd(4)]}${10 + rnd(20)}`;

  const w: string[][] = [], r: string[][] = [], a: string[][] = [];
  const ready = (s: string, m: Model, o: { fw?: string; key?: string; moved?: number; shown?: string } = {}) =>
    w.push([o.shown ?? s, m, "READY", o.fw ?? FIRMWARE[m], o.key ?? KEY, bin(), ago(o.moved ?? 3 + rnd(40)), ""]);
  const reg = (s: string, m: Model, state: string, who: string, days: number) => r.push([s, m, state, who, ago(days)]);
  const many = (m: Model, n: number, make: (s: string, i: number) => void) => { for (let i = 0; i < n; i++) make(serial(m), i); };

  const shelf: Record<Model, { good: number; key: number; fw: number; trading: number; twice: number; flagged: number; unread: number; unbooked: number; unknown: number }> = {
    C20: { good: 121, key: 0, fw: 9, trading: 3, twice: 2, flagged: 1, unread: 0, unbooked: 4, unknown: 8 },
    P60: { good: 100, key: 34, fw: 12, trading: 5, twice: 1, flagged: 2, unread: 4, unbooked: 6, unknown: 0 },
    U10: { good: 43, key: 0, fw: 10, trading: 2, twice: 0, flagged: 0, unread: 0, unbooked: 3, unknown: 12 },
  };
  for (const m of ["C20", "P60", "U10"] as Model[]) {
    const n = shelf[m];
    many(m, n.good, (s, i) => { ready(s, m, m === "C20" && i % 10 === 4 ? { shown: s.replace(/^0+/, "") } : {}); reg(s, m, "STOCK", "", 45); });
    many(m, n.key, (s) => { ready(s, m, { key: "PAY-04" }); reg(s, m, "STOCK", "", 45); });
    many(m, n.fw, (s) => { ready(s, m, { fw: OLD[m] }); reg(s, m, "STOCK", "", 45); });
    many(m, n.trading, (s) => { ready(s, m, { moved: 12 + rnd(8) }); reg(s, m, "STOCK", "", 45); a.push([s, merchant(), ago(1 + rnd(4)), ""]); });
    many(m, n.twice, (s) => { ready(s, m); ready(s, m); reg(s, m, "STOCK", "", 45); });
    many(m, n.flagged, (s, i) => { ready(s, m); reg(s, m, i ? "COMPROMISED" : "LOST", "", 60); });
    many(m, n.unread, (s) => ready(s, m, { shown: `6.0${rnd(9)}E+11` }));
    many(m, n.unbooked, (s) => { ready(s, m, { moved: 6 }); reg(s, m, "LIVE", merchant(), 200); });
    many(m, n.unknown, (s) => ready(s, m, { moved: 5 }));

    many(m, m === "U10" ? 60 : 180, (s) => { const who = merchant(); reg(s, m, "LIVE", who, 90 + rnd(700)); a.push([s, who, ago(rnd(3)), ""]); });
    many(m, m === "U10" ? 1 : 2, (s) => reg(s, m, "STOCK", "", 50));
    many(m, 2, (s) => { const who = merchant(); w.push([s, m, "SHIPPED", FIRMWARE[m], KEY, "", ago(24), ""]); reg(s, m, "LIVE", who, 24); });
    many(m, 2, (s) => reg(s, m, "RETURNING", merchant(), 41 + rnd(30)));
    many(m, 1, (s) => { reg(s, m, "LIVE", "M-1010", 150); a.push([s, "M-1987", ago(1), ""]); });
    many(m, 1, (s) => { w.push([s, m, "SCRAPPED", "", "", "", ago(33), ""]); reg(s, m, "RETIRED", "", 33); });
    many(m, 7, (s) => { w.push([s, m, "REPAIR", OLD[m], KEY, "R1", ago(9), ""]); reg(s, m, "STOCK", "", 45); });
  }
  many("P60", 1, (s) => { reg(s, "P60", "STOLEN", "M-1342", 26); a.push([s, "M-1755", ago(2), ""]); });
  many("U10", 1, (s) => { reg(s, "U10", "LIVE", "M-1481", 320); a.push([s, "M-1481", ago(1), "Y"]); });

  return {
    warehouse: toCsv([["serial", "model", "status", "firmware", "key_profile", "bin", "moved_on", "certificate"], ...w]),
    register: toCsv([["serial", "model", "state", "merchant", "since"], ...r]),
    activity: toCsv([["serial", "merchant", "last_sale", "tamper"], ...a]),
    waves: `wave,business_unit,needs,merchants,confirmed,certified_week,promised_week,closed_weeks,delay_cost,miss_cost
Golf North,Golf and country clubs,C20:60 P60:40,52,51,1,1,7-8,2400,30000
Service crews,Field service,P60:55,48,47,1,1,,1500,9000
City recreation,Recreation centers,P60:30 U10:12,24,24,1,2,5-6,1100,12000
Laundry pay points,Coin laundry,U10:45,30,30,3,2,,900,6000
Summer camps,Camps,C20:30 P60:20,40,22,1,3,4-6,1300,10000
Fitness studios,Fitness,C20:75,61,60,1,4,1-3,1900,15000
`,
    standards: `model,min_firmware,key_profile,swaps_per_week,resupply_weeks,unit_cost
C20,${FIRMWARE.C20},${KEY},6,3,210
P60,${FIRMWARE.P60},${KEY},7,3,340
U10,${FIRMWARE.U10},${KEY},2,4,460
`,
    inbound: "order,model,units,week\nPO-3107,C20,80,4\nPO-3112,P60,120,5\nPO-3115,U10,50,6\n",
  };
}
