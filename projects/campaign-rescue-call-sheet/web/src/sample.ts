import { addDays } from "./dates";
import { defaultRules } from "./rules";
import type { Campaign, Lane, Portfolio, Work } from "./types";

type Row = [platform: string, work: Work, spend: number, actions: number, open: number, booked: number, ceiling: number, hours?: number, keep?: boolean];

const lanes = (rows: Row[]): Lane[] => rows.map(([platform, work, weeklySpend, weeklyActions, moneyOpen, moneyBooked, weeklyCeiling, weeklyHours = 0, mustKeep = false], i) => ({
  id: `l${i + 1}`, platform, work, weeklySpend, weeklyActions, moneyOpen, moneyBooked, weeklyCeiling, weeklyHours, mustKeep,
}));

type Seed = Omit<Campaign, "id" | "release" | "lanes"> & { inDays: number; rows: Row[] };

const seeds: Seed[] = [
  { name: "The Salt Clock", client: "Harbour Lane Pictures", team: "Film", goal: "ticket-page clicks", inDays: 25, target: 150000, toDate: 41000,
    annualFee: 640000, approvalDays: 3, lateLift: 1.5, status: "green", viewsTrend: 41, rows: [
      ["Instagram", "Paid", 14000, 5000, 62000, 8000, 26000],
      ["TikTok", "Creator", 9000, 8200, 16000, 6000, 42000],
      ["YouTube", "Paid", 8000, 4000, 24000, 6000, 14000],
      ["X", "Community", 0, 900, 0, 0, 0, 12],
    ] },
  { name: "Night Ferry", client: "Coldwater Films", team: "Film", goal: "ticket-page clicks", inDays: 11, target: 90000, toDate: 52000,
    annualFee: 420000, approvalDays: 4, lateLift: 1.5, status: "red", viewsTrend: -12, rows: [
      ["Instagram", "Paid", 9000, 3600, 14000, 4000, 16000],
      ["TikTok", "Creator", 5000, 4600, 0, 6000, 20000],
      ["Reddit", "Community", 0, 1100, 0, 0, 0, 9, true],
    ] },
  { name: "Low Orbit, season 2", client: "Paperkite TV", team: "Streaming", goal: "reminder sets", inDays: 53, target: 190000, toDate: 38000,
    annualFee: 560000, approvalDays: 5, lateLift: 1.3, status: "amber", viewsTrend: 9, rows: [
      ["YouTube", "Paid", 11000, 5500, 98000, 12000, 24000],
      ["TikTok", "Creator", 7000, 6400, 45000, 10000, 48000],
      ["Instagram", "Content", 6000, 4100, 30000, 0, 40000],
      ["X", "Community", 0, 700, 0, 0, 0, 8],
    ] },
  { name: "The Understudies", client: "Paperkite TV", team: "Streaming", goal: "trailer completions", inDays: 32, target: 400000, toDate: 262000,
    annualFee: 380000, approvalDays: 2, lateLift: 1.2, status: "green", viewsTrend: 22, rows: [
      ["YouTube", "Paid", 9000, 30000, 38000, 6000, 20000],
      ["TikTok", "Content", 4000, 12000, 16000, 0, 12000],
      ["X", "Community", 0, 2600, 0, 0, 0, 16],
    ] },
  { name: "Cold Brew Can Launch", client: "Tallow & Rye Coffee", team: "Brands", goal: "store-finder clicks", inDays: 39, target: 60000, toDate: 27500,
    annualFee: 300000, approvalDays: 5, lateLift: 1, status: "amber", viewsTrend: -6, rows: [
      ["Instagram", "Content", 5000, 3300, 26000, 0, 12000],
      ["TikTok", "Creator", 4000, 3100, 14000, 8000, 10000],
      ["Instagram", "Community", 0, 350, 0, 0, 0, 7, true],
    ] },
  { name: "Run Club Challenge", client: "Fernway Sportswear", team: "Brands", goal: "challenge sign-ups", inDays: 18, target: 42000, toDate: 19500,
    annualFee: 360000, approvalDays: 2, lateLift: 1, status: "green", viewsTrend: 28, rows: [
      ["YouTube", "Paid", 7000, 1750, 20000, 2000, 10000],
      ["Instagram", "Paid", 6000, 3000, 15000, 0, 18000],
      ["TikTok", "Creator", 3000, 1900, 4000, 3000, 9000],
      ["Discord", "Community", 0, 240, 0, 0, 0, 6],
    ] },
  { name: "Ironroot launch", client: "Copper Finch Games", team: "Live & games", goal: "wishlist adds", inDays: 22, target: 80000, toDate: 24000,
    annualFee: 450000, approvalDays: 3, lateLift: 1.4, status: "red", viewsTrend: 4, rows: [
      ["YouTube", "Creator", 10000, 4200, 34000, 9000, 22000],
      ["TikTok", "Content", 6000, 5000, 14000, 0, 26000],
      ["Reddit", "Community", 0, 1500, 0, 0, 0, 10, true],
    ] },
  { name: "Lantern Night Tour", client: "Oriel Live", team: "Live & games", goal: "presale sign-ups", inDays: 60, target: 95000, toDate: 21000,
    annualFee: 240000, approvalDays: 3, lateLift: 1.3, status: "green", viewsTrend: 3, rows: [
      ["Instagram", "Paid", 6000, 4000, 50000, 4000, 15000],
      ["TikTok", "Creator", 4000, 2900, 30000, 0, 14000],
      ["X", "Community", 0, 1500, 0, 0, 0, 12],
    ] },
];

/** Dates sit at fixed distances from the call, so the sample tells the same story in any week. */
export const sample = (callDate: string): Portfolio => ({
  callDate,
  campaigns: seeds.map(({ inDays, rows, ...c }, i) => ({ ...c, id: `c${i + 1}`, release: addDays(callDate, inDays), lanes: lanes(rows) })),
  teams: [{ name: "Film", freeHours: 16 }, { name: "Streaming", freeHours: 6 }, { name: "Brands", freeHours: 20 }, { name: "Live & games", freeHours: 6 }],
  rules: structuredClone(defaultRules),
});
