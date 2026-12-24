import { forecast, platformDate, plannedItems, weeklyPoints } from "./forecast.js";
import { longDate as day } from "./format.js";
import type { Milestone, Plan } from "./types.js";

const median = (xs: number[]) => {
  const s = [...xs].sort((a, b) => a - b);
  return (s[Math.floor((s.length - 1) / 2)] + s[Math.ceil((s.length - 1) / 2)]) / 2;
};
const sum = (xs: number[]) => xs.reduce((a, b) => a + b, 0);

export function metrics(m: Milestone) {
  return {
    cycleDays: median(m.tickets.map((t) => (Date.parse(t.done) - Date.parse(t.started)) / 86_400_000)),
    predictability: Math.round((100 * sum(m.sprints.map((s) => s.delivered))) / sum(m.sprints.map((s) => s.committed))),
    failedDeploys: m.deploys.filter((d) => d.failed).length,
    deploys: m.deploys.length,
    escaped: m.bugs.filter((b) => b.where === "production").length,
  };
}

export function evidence(m: Milestone, plan: Plan) {
  const done = sum(m.tickets.map((t) => t.points));
  const open = sum(m.items.map((i) => i.points));
  return {
    donePoints: done,
    totalPoints: done + open,
    percentByTickets: Math.round((100 * m.tickets.length) / (m.tickets.length + m.items.length)),
    percentBySize: Math.round((100 * done) / (done + open)),
    added: m.items.filter((i) => i.addedAfterCommit),
    blocked: plannedItems(m, plan.changes).filter((i) => i.platform || i.needs.some((n) =>
      plannedItems(m, plan.changes).some((d) => d.id === n && d.platform))),
  };
}

export interface Claim { claim: string; said: string; records: string; holds: boolean }

export function claims(m: Milestone, plan: Plan): Claim[] {
  const e = evidence(m, plan);
  const f = forecast(m, plan);
  const k = metrics(m);
  const out: Claim[] = [
    {
      claim: "Progress", said: `${e.percentByTickets}% of tickets closed`, holds: e.percentByTickets - e.percentBySize < 10,
      records: `${e.percentBySize}% by size: ${e.donePoints} of ${e.totalPoints} points. What is left is the large work.`,
    },
    {
      claim: "Scope", said: "Same release as committed", holds: e.added.length === 0,
      records: e.added.length
        ? `${sum(e.added.map((i) => i.points))} points added after commitment: ${e.added.map((i) => i.name).join(", ")}.`
        : "Nothing added since commitment.",
    },
    {
      claim: "Date", said: `Ready by ${day(m.date)}`, holds: f.verdict === "on_track",
      records: `At the last 8 weeks' pace (${weeklyPoints(m).join(", ")} points), ${f.chance} of 100 simulated runs make it. 85 in 100 finish by ${day(f.p85)}.`,
    },
  ];
  const ready = platformDate(m, plan);
  if (m.platform && ready) {
    out.push({
      claim: "Platform dependency", said: "Confirmed", holds: f.verdict === "on_track" && !plan.platformSlipped,
      records: e.blocked.length
        ? `${m.platform.service} is due ${day(ready)}${plan.platformSlipped ? ` (moved from ${day(m.platform.promised)})` : ""}. ${sum(e.blocked.map((i) => i.points))} points wait on it.`
        : `Nothing left in this plan waits on ${m.platform.service}.`,
    });
  }
  out.push({
    claim: "Quality", said: "Releases are healthy", holds: k.failedDeploys / k.deploys <= 0.15 && k.escaped <= 2,
    records: `${k.failedDeploys} of ${k.deploys} deploys failed. ${k.escaped} defects reached production.`,
  });
  return out;
}
