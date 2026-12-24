import { forecast, platformDate, waitingPoints, weeklyPoints } from "./forecast.js";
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

export function evidence(m: Milestone) {
  const done = sum(m.tickets.map((t) => t.points));
  const open = sum(m.items.map((i) => i.points));
  return {
    donePoints: done,
    totalPoints: done + open,
    percentByTickets: Math.round((100 * m.tickets.length) / (m.tickets.length + m.items.length)),
    percentBySize: Math.round((100 * done) / (done + open)),
    added: m.items.filter((i) => i.addedAfterCommit),
  };
}

/** left_out: a problem in the records that the report does not mention. clear: not mentioned, and no problem. */
export interface Claim { claim: string; said?: string; records: string; state: "holds" | "fails" | "left_out" | "clear" }

const count = (n: number, one: string) => `${n} ${one}${n === 1 ? "" : "s"}`;

/** The report as the team filed it, at full scope. Cuts made later do not make a wrong report right. */
export function claims(m: Milestone, platformSlipped: boolean): Claim[] {
  const plan: Plan = { changes: [], platformSlipped };
  const e = evidence(m);
  const f = forecast(m, plan);
  const k = metrics(m);
  const said = m.reported.claims;
  const weeks = weeklyPoints(m);
  const out: Claim[] = [];
  const add = (claim: string, words: string | undefined, fine: boolean, records: string) =>
    out.push({ claim, said: words, records, state: words ? (fine ? "holds" : "fails") : fine ? "clear" : "left_out" });

  add("Date", said.date, m.reported.status === "green" ? f.verdict === "on_track" : f.verdict !== "miss",
    `${f.chance} of 100 simulated runs are ready by ${day(m.date)}. 85 of 100 are ready by ${day(f.p85)}. Points closed in each of the last 8 weeks: ${weeks.join(", ")}.`);
  add("Progress", said.progress, !said.progress || e.percentByTickets - e.percentBySize < 10,
    `${e.percentBySize}% done by size: ${e.donePoints} of ${e.totalPoints} points. By count, ${e.percentByTickets}% of tickets are closed (${m.tickets.length} of ${m.tickets.length + m.items.length}).`);
  const ready = platformDate(m, plan);
  if (m.platform && ready) {
    add("Platform dependency", said.platform, !platformSlipped,
      `${m.platform.service} is due ${day(ready)}${platformSlipped ? `, moved from ${day(m.platform.promised)}` : ""}. ${waitingPoints(m, plan)} points cannot start before it.`);
  }
  if (said.pace) {
    const [before, last] = [sum(weeks.slice(0, 4)), sum(weeks.slice(4))];
    add("Pace", said.pace, last >= before * 1.1,
      `${last} points closed in the last 4 weeks, ${before} in the 4 weeks before. Team and partner tickets are counted together.`);
  }
  add("Scope", undefined, e.added.length === 0, e.added.length
    ? `${sum(e.added.map((i) => i.points))} points added after commitment: ${e.added.map((i) => i.name).join(", ")}.`
    : "Nothing added after commitment.");
  add("Quality", undefined, (k.failedDeploys < 2 || k.failedDeploys / k.deploys <= 0.15) && k.escaped <= 2,
    `${k.failedDeploys} of ${count(k.deploys, "release")} failed. ${count(k.escaped, "defect")} reached production.`);
  return out;
}
