import type { Area, Engineer, FixId, Settings } from "./types.ts";

export interface Fix {
  id: FixId;
  bit: number;
  name: string;
  area: Area;
  days: number;
  what: string;
}

/** The bits are the same ones sql/replay.sql tests. */
export const FIXES: Fix[] = [
  { id: "compare", bit: 1, name: "Compare update times", area: "Sync worker", days: 1,
    what: "Skip a change when Postgres already holds the same or a newer one." },
  { id: "marker", bit: 2, name: "Keep a marker for deleted parties", area: "Sync worker", days: 2,
    what: "Mark the row as deleted instead of removing it, so a late change has something to be compared with." },
  { id: "ledger", bit: 4, name: "Event ledger", area: "Sync worker", days: 2,
    what: "Store every event id and apply each id once." },
  { id: "count", bit: 8, name: "Count headcount from rows", area: "Guest API", days: 1,
    what: "Add up the seats when asked, instead of keeping a running total." },
  { id: "trigger", bit: 16, name: "Catch direct Firebase writes", area: "Firebase", days: 3,
    what: "Add a database trigger that queues what old apps write straight to Firebase." },
];

export const ALL_MASKS = 32;
export const TRIGGER_BIT = 16;
export const fixById = (id: FixId): Fix => FIXES.find((f) => f.id === id)!;
export const maskOf = (ids: FixId[]): number => ids.reduce((m, id) => m | fixById(id).bit, 0);
export const fixesIn = (mask: number): Fix[] => FIXES.filter((f) => mask & f.bit);

/** From this app version on, phones write through the API and not straight to Firebase. */
export const FIRST_API_VERSION = 6;

export const DEFAULT_SETTINGS: Settings = {
  freezeDays: 14,
  phoneWindow: 30,
  pair: false,
  fixDays: { compare: 1, marker: 2, ledger: 2, count: 1, trigger: 3 },
};

export const DEFAULT_TEAM: Engineer[] = [
  { name: "Ines", freeDays: 3, knows: ["Sync worker", "Guest API"], busyOn: null },
  { name: "Tomas", freeDays: 3, knows: ["Sync worker"], busyOn: "ledger" },
  { name: "Mei", freeDays: 2, knows: ["Guest API"], busyOn: null },
  { name: "Dario", freeDays: 2, knows: ["Firebase"], busyOn: null },
  { name: "Farah", freeDays: 4, knows: ["Guest API"], busyOn: null },
];
