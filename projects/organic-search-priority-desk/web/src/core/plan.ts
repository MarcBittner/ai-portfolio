import { plural, rough, shortPage } from "./text";
import { TEAMS, TEAM_NAME, TYPE_NAME } from "./types";
import type { Evaluated, Hours, Line, Move, Plan, Range, WorkType } from "./types";

const add = (a: Range, b: Range): Range => ({ base: a.base + b.base, expected: a.expected + b.expected, low: rough(a.low + b.low), high: rough(a.high + b.high) });
/** Only quick jobs are worth pooling. Five long ones in one ticket are still five long ones. */
export const BATCH_HOURS = 4;
const zero: Range = { base: 0, expected: 0, low: 0, high: 0 };

export function shareOf(hours: Hours, caps: Hours): number {
  return TEAMS.reduce((t, k) => t + (hours[k] ? (caps[k] ? hours[k] / caps[k] : Infinity) : 0), 0);
}
const scoreOf = (value: number, share: number) => (share === Infinity ? 0 : value / Math.max(share, 0.001));

function batch(type: WorkType, members: Evaluated[]): Evaluated {
  const hours = Object.fromEntries(TEAMS.map((k) => [k, members.reduce((t, m) => t + m.hours[k], 0)])) as Hours;
  return {
    id: "batch:" + type, type, pages: members.flatMap((m) => m.pages), title: `Batch: ${TYPE_NAME[type].toLowerCase()} on ${plural(members.length, "page")}`,
    wording: "", requester: "", source: "found", hours, members,
    clicks: members.map((m) => m.clicks).reduce(add, zero), answers: members.map((m) => m.answers).reduce(add, zero),
    value: members.reduce((t, m) => t + m.value, 0), basis: "Each is too small to send alone. One ticket covers them.",
    claims: { level: members.some((m) => m.claims.level === "amber") ? "amber" : "green", reasons: [...new Set(members.flatMap((m) => m.claims.reasons))], hours: hours.claims },
    readable: 2 * Math.sqrt(2 * members.reduce((t, m) => t + m.before, 0)), before: members.reduce((t, m) => t + m.before, 0),
  };
}

export function buildPlan(items: Evaluated[], caps: Hours, batchBelow: number): Plan {
  const lines: Line[] = [];
  const aside = (e: Evaluated, status: "held" | "none", reason: string) => lines.push({ ...e, status, reason, rank: null, score: 0, share: shareOf(e.hours, caps) });
  const open: Evaluated[] = [];
  const small = new Map<WorkType, Evaluated[]>();

  for (const e of items) {
    if (e.claims.level === "red") aside(e, "held", e.claims.reasons.join(" "));
    else if (e.tried) aside(e, "none", e.tried);
    else if (e.value < 0.5 || (e.clicks.expected < 1 && e.answers.expected < 1)) {
      if (e.source === "request") aside(e, "none", e.basis);
    } else if (e.value < batchBelow && TEAMS.reduce((t, k) => t + e.hours[k], 0) <= BATCH_HOURS) small.set(e.type, [...(small.get(e.type) ?? []), e]);
    else open.push(e);
  }
  for (const [type, members] of small) {
    if (members.length > 1) open.push(batch(type, members));
    else open.push(...members);
  }

  const rate = (e: Evaluated) => {
    const share = shareOf(e.hours, caps);
    return { ...e, share, score: scoreOf(e.value, share) };
  };
  const inOrder = (list: ReturnType<typeof rate>[]) => list.sort((a, b) => b.score - a.score || b.value - a.value || a.id.localeCompare(b.id));
  const queue = inOrder(open.map(rate));

  const used: Hours = { dev: 0, content: 0, claims: 0, seo: 0 };
  const taken = new Map<string, string>();
  let rank = 0;
  while (queue.length) {
    const e = queue.shift()!;
    const busy = e.members?.filter((m) => m.pages.some((p) => taken.has(p))) ?? [];
    if (e.members && busy.length) {
      const free = e.members.filter((m) => !busy.includes(m));
      queue.push(...busy.map(rate), ...(free.length > 1 ? [rate(batch(e.type, free))] : free.map(rate)));
      inOrder(queue);
      continue;
    }
    const line: Line = { ...e, status: "go", rank: ++rank, reason: "" };
    const clash = e.pages.find((p) => taken.has(p));
    const full = TEAMS.find((k) => e.hours[k] > caps[k] - used[k]);
    if (clash) {
      line.status = "wait";
      line.reason = `One change per page. ${shortPage(clash)} already gets “${taken.get(clash)}”, and two at once cannot be told apart later.`;
    } else if (full) {
      line.status = "wait";
      line.reason = `Needs ${e.hours[full]} ${full === "seo" ? "SEO" : TEAM_NAME[full].toLowerCase()} hours and ${Math.max(0, caps[full] - used[full])} are left.`;
    } else {
      TEAMS.forEach((k) => (used[k] += e.hours[k]));
      e.pages.forEach((p) => taken.set(p, e.title));
      line.reason = "Fits the hours that are left.";
    }
    lines.push(line);
  }
  const order = { go: 0, wait: 1, held: 2, none: 3 };
  lines.sort((a, b) => order[a.status] - order[b.status] || (a.rank ?? 0) - (b.rank ?? 0));
  return { lines, used, caps };
}

export function comparePlans(before: Plan, after: Plan): Move[] {
  const flat = (p: Plan) => new Map(p.lines.flatMap((l) => [l, ...(l.members ?? []).map((m) => ({ ...m, status: l.status, reason: `In “${l.title}”. ${l.reason}` }))])
    .filter((l) => !l.id.startsWith("batch:")).map((l) => [l.id, l]));
  const old = flat(before);
  const now = flat(after);
  const moves: Move[] = [];
  for (const [id, l] of now) {
    const was = old.get(id);
    if (!was) moves.push({ id, title: l.title, from: "new", to: l.status, reason: l.reason });
    else if (was.status !== l.status) moves.push({ id, title: l.title, from: was.status, to: l.status, reason: l.reason });
  }
  for (const [id, l] of old) if (!now.has(id)) moves.push({ id, title: l.title, from: l.status, to: "gone", reason: "No longer on the list." });
  return moves;
}
