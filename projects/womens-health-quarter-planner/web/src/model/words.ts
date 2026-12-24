import { readBeta } from "./evidence";
import { DESK_NAME, listNames, plural, problem, run, type Outcome } from "./plan";
import type { Reason } from "./advise";
import type { Desk, Move, Quarter } from "./types";

export const num = (n: number) => n.toLocaleString("en-US");
export const weekOf = (n: number | null) => (n === null ? "never" : `week ${n}`);

export function moveText(q: Quarter, m: Move): string {
  const name = "launch" in m ? (q.launches.find((l) => l.id === m.launch)?.name ?? m.launch) : "";
  switch (m.kind) {
    case "stop": return `Stop ${name}`;
    case "narrow": return `Use the narrower wording for ${name}`;
    case "first": return `Put ${name} first in every line`;
    case "agents": return `Let agents write ordinary code in ${m.team}`;
    case "people": return `Move ${plural(m.count, "engineer")} from ${m.from} to ${m.to}`;
  }
}

function resource(on: string): string {
  if (on === "needs") return "shared work";
  return on.startsWith("team ") ? "engineers" : `${DESK_NAME[on as Desk]} review`;
}

/** Weeks of waiting by what is waited for, largest first. */
export function waiting(o: Outcome, only: (id: string) => boolean = () => true): [string, number][] {
  const sum = new Map<string, number>();
  for (const r of o.rows) if (only(r.id)) for (const w of r.waits) sum.set(resource(w.on), (sum.get(resource(w.on)) ?? 0) + w.weeks);
  return [...sum].sort((a, b) => b[1] - a[1]);
}

/** What one more decision changed, in dates. */
export function effect(q: Quarter, before: Move[], m: Move): { ok: boolean; worse: boolean; text: string } {
  const why = problem(q, before, m);
  if (why) return { ok: false, worse: true, text: why };
  const a = run(q, before);
  const b = run(q, [...before, m]);
  const sooner: string[] = [];
  const later: string[] = [];
  b.rows.forEach((r, i) => {
    const was = a.rows[i].finish;
    if (r.stopped || r.finish === was) return;
    const better = r.finish !== null && (was === null || r.finish < was);
    (better ? sooner : later).push(`${q.launches[i].name} (${weekOf(was)} to ${weekOf(r.finish)})`);
  });
  const parts: string[] = [];
  if (sooner.length) parts.push(`Sooner: ${listNames(sooner)}.`);
  if (later.length) parts.push(`Later: ${listNames(later)}.`);
  if (!sooner.length) parts.unshift("No launch ships sooner.");
  if (!sooner.length && (m.kind === "people" || m.kind === "agents")) {
    const team = m.kind === "people" ? m.to : m.team;
    const w = waiting(b, (id) => q.launches.find((l) => l.id === id)!.team === team);
    if (w.length) parts.push(`${team} waits ${listNames(w.map(([on, n]) => `${plural(n, "week")} for ${on}`))}.`);
  }
  const d = b.helped - a.helped;
  parts.push(d ? `Members helped a month: ${num(a.helped)} to ${num(b.helped)}.` : `Members helped a month stay at ${num(a.helped)}.`);
  return { ok: true, worse: d < 0, text: parts.join(" ") };
}

export function reasonText(q: Quarter, r: Reason): string {
  const names = (ids: string[]) => listNames(ids.map((id) => q.launches.find((l) => l.id === id)!.name));
  const parts: string[] = [];
  if (r.move.kind === "stop") {
    const l = q.launches.find((x) => x.id === (r.move as { launch: string }).launch)!;
    if (readBeta(l).verdict === "flat") parts.push("Its beta shows nothing worth shipping.");
    const most = Object.entries(l.review).sort((a, b) => b[1] - a[1])[0] as [Desk, number];
    if (most[1] > 0) parts.push(`It gives back ${most[1]} hours of ${DESK_NAME[most[0]]} review.`);
  }
  if (r.move.kind === "narrow") {
    const l = q.launches.find((x) => x.id === (r.move as { launch: string }).launch)!;
    parts.push(`No agency submission. It keeps ${l.narrowKeeps}% of the benefit.`);
  }
  if (r.lost.length) parts.push(`Without this, ${names(r.lost)} ${r.lost.length === 1 ? "misses" : "miss"} the quarter.`);
  else if (r.later.length) parts.push(`Without this, ${names(r.later)} ${r.later.length === 1 ? "ships" : "ship"} later.`);
  else if (r.helpedLess <= 0) parts.push("No launch date depends on this. You can take it back.");
  return parts.join(" ");
}

export function headline(q: Quarter, o: Outcome): { main: string; sub: string } {
  const member = q.launches.filter((l) => l.reach > 0);
  const stopped = o.rows.filter((r, i) => r.stopped && q.launches[i].reach > 0).length;
  const main = `${plural(member.length, "launch")} promised in ${plural(q.weeks, "week")}. ${o.shipped === 0 ? "None" : o.shipped} will ship.`;
  const parts: string[] = [];
  const flat = member.filter((l) => o.rows.find((r) => r.id === l.id)!.inQuarter && readBeta(l).verdict === "flat").map((l) => l.name);
  const late = member.filter((l) => l.must && !o.rows.find((r) => r.id === l.id)!.inQuarter).map((l) => l.name);
  if (late.length) parts.push(`${listNames(late)} must ship and will not.`);
  if (flat.length) parts.push(`${listNames(flat)} will ship, but ${flat.length === 1 ? "its beta shows" : "their betas show"} no gain for members.`);
  if (stopped) parts.push(`${stopped} stopped on purpose.`);
  const w = waiting(o).filter(([on]) => on !== "shared work");
  if (w.length) {
    const eng = w.find(([on]) => on === "engineers")?.[1] ?? 0;
    parts.push(w[0][0] === "engineers"
      ? `Added up, launches wait longest for engineers: ${plural(eng, "week")}.`
      : `Added up, launches wait ${plural(w[0][1], "week")} for ${w[0][0]} and ${eng ? plural(eng, "week") : "never"} for engineers.`);
  } else parts.push("No launch waits for engineers or reviewers.");
  return { main, sub: parts.join(" ") };
}
