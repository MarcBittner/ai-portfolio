import type { Campaign, Measurement } from "../shared/types.js";
import { random, type Db } from "./db.js";

export const MIN_GROUP = 100;

// Holdout assignment is a hash of campaign and device, so a re-run gives the same split.
export function bucket(campaignId: string, device: number): number {
  let h = 2166136261;
  for (const ch of `${campaignId}:${device}`) h = Math.imul(h ^ ch.charCodeAt(0), 16777619);
  return (h >>> 0) % 100;
}

// Simulated campaign response: there is no real ad delivery behind this demo.
function visitedAfter(campaign: Campaign, device: number, exposed: boolean, audienceSize: number): boolean {
  const perHead = campaign.budget / Math.max(audienceSize, 1);
  const effect = 0.09 * (1 - Math.exp(-perHead));
  const roll = random(device * 7919)();
  return roll < 0.11 + (exposed ? effect : 0);
}

export function interval(a: number, n1: number, b: number, n2: number): { diff: number; low: number; high: number } {
  const p1 = a / n1;
  const p2 = b / n2;
  const se = Math.sqrt((p1 * (1 - p1)) / n1 + (p2 * (1 - p2)) / n2);
  const diff = p1 - p2;
  return { diff, low: diff - 1.96 * se, high: diff + 1.96 * se };
}

export function measure(db: Db, campaign: Campaign): Measurement {
  const members = db.prepare("SELECT device FROM members WHERE audience_id = ? ORDER BY device").all(campaign.audienceId) as {
    device: number;
  }[];
  const groups = { exposed: { devices: 0, visited: 0, rate: 0 }, holdout: { devices: 0, visited: 0, rate: 0 } };
  for (const { device } of members) {
    const held = bucket(campaign.id, device) < campaign.holdoutPercent;
    const g = held ? groups.holdout : groups.exposed;
    g.devices++;
    if (visitedAfter(campaign, device, !held, members.length)) g.visited++;
  }
  const { exposed, holdout } = groups;
  exposed.rate = exposed.devices ? exposed.visited / exposed.devices : 0;
  holdout.rate = holdout.devices ? holdout.visited / holdout.devices : 0;
  const base = { campaign, exposed, holdout, incrementalVisitors: null, costPerIncrementalVisitor: null };
  if (exposed.devices < MIN_GROUP || holdout.devices < MIN_GROUP) {
    return { ...base, liftPoints: 0, low: 0, high: 0, verdict: "too-small" };
  }
  const i = interval(exposed.visited, exposed.devices, holdout.visited, holdout.devices);
  const numbers = { liftPoints: i.diff * 100, low: i.low * 100, high: i.high * 100 };
  if (i.low <= 0) return { ...base, ...numbers, verdict: "no-clear-lift" };
  const incremental = Math.round(i.diff * exposed.devices);
  return {
    ...base,
    ...numbers,
    verdict: "lift",
    incrementalVisitors: incremental,
    costPerIncrementalVisitor: incremental > 0 ? campaign.budget / incremental : null,
  };
}
