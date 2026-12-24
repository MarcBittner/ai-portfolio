import type { Member } from "./rules.js";

export const LISTED_AT = new Date("2026-12-11T11:00:00Z");
export const SEND_AT = new Date("2026-12-11T14:30:00Z");
export const RETRY_AT = new Date("2026-12-11T14:34:00Z");
export const DUE = "Mon Dec 14";

const NY = ["New York", "America/New_York", "212"] as const;
const CHI = ["Chicago", "America/Chicago", "312"] as const;
const DEN = ["Denver", "America/Denver", "303"] as const;
const LA = ["Los Angeles", "America/Los_Angeles", "213"] as const;

type Change = Partial<Pick<Member, "balanceCents" | "optedOut">>;
export interface Event { at: string; id: string; what: string; change: Change }

// id, last two phone digits, place, dollars listed at 6 AM, texts in the past 7 days
const LIST: [string, string, readonly [string, string, string], number, number][] = [
  ["M-1042", "42", NY, 75, 1],
  ["M-1077", "77", NY, 50, 0],
  ["M-1103", "03", CHI, 100, 1],
  ["M-1126", "26", LA, 25, 0],
  ["M-1150", "50", CHI, 150, 2],
  ["M-1188", "88", NY, 100, 0],
  ["M-1203", "33", DEN, 75, 1],
  ["M-1219", "19", NY, 50, 3],
  ["M-1244", "42", NY, 75, 1],
  ["M-1260", "60", CHI, 200, 0],
  ["M-1291", "91", NY, 25, 2],
  ["M-1307", "07", NY, 125, 0],
  ["M-1335", "35", CHI, 75, 1],
  ["M-1352", "52", NY, 50, 0],
];

export const listedMembers = (): Member[] =>
  LIST.map(([id, last, [city, zone, area], dollars, texts]) => ({
    id, city, zone, phone: `+1-${area}-555-01${last}`, balanceCents: dollars * 100, optedOut: false, textsThisWeek: texts,
  }));

export const MORNING_EVENTS: Event[] = [
  { at: "2026-12-11T12:12:00Z", id: "M-1077", what: "Repaid in full", change: { balanceCents: 0 } },
  { at: "2026-12-11T13:05:00Z", id: "M-1103", what: "Replied STOP", change: { optedOut: true } },
  { at: "2026-12-11T13:40:00Z", id: "M-1188", what: "Repaid $60.00, still owes $40.00", change: { balanceCents: 4000 } },
];

/** These arrive while the outcome of the first send is unknown. */
export const LATE_EVENTS: Event[] = [
  { at: "2026-12-11T14:31:00Z", id: "M-1307", what: "Replied STOP", change: { optedOut: true } },
  { at: "2026-12-11T14:32:00Z", id: "M-1150", what: "Repaid in full", change: { balanceCents: 0 } },
];
