import type { Repair } from "./repair";
import { ACTIONS, ROLES } from "./types";
import type { Action, Agreement, Report, Role, Rule, Scope, Status } from "./types";

export type Verdict = "stop" | "offline" | "today" | "hold" | "stay" | "open" | "go";
export interface Decision { verdict: Verdict; headline: string; because: string; next: string[] }

const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

export function tally(r: Report) {
  const all: Status[] = [...r.cells, ...r.extras].map((c) => c.status);
  const n = (...s: Status[]) => all.filter((x) => s.includes(x)).length;
  return { total: all.length, leaks: n("leak", "both"), lockouts: n("lockout", "both"), broken: n("leak", "both", "lockout"), unproven: n("unproven"), kept: n("kept") };
}

/** A leak outweighs a lockout, a lockout outweighs an open question. Whether real people already use it changes what to do, not what is true. */
export function decide(r: Report, a: Agreement, live: boolean, answered: string[], built: Report | null = null): Decision {
  const now = judge(r, a, live, answered, !!built);
  const open = built && live ? openPersonal(built) : [];
  if (!open.length || now.verdict === "offline") return now;
  // `r` is a repaired copy. What people use is still the version as built.
  const holds = now.verdict === "go";
  return {
    verdict: "offline", headline: holds ? "The repair holds. Stay offline until it is in" : "Take it offline. This repair is not finished",
    because: `The version people use still has personal data open in ${open.join(", ")}. With this repair: ${now.because}`,
    next: offlineSteps(open, holds ? "Apply this repair to the real project, run this check on its new schema, then put the product back." : "Finish the repair here first, then apply it and put the product back."),
  };
}

const openPersonal = (r: Report) => [...new Set(r.findings.filter((f) => f.kind === "leak" && f.personal).map((f) => f.table))];
const offlineSteps = (tables: string[], last: string) => [
  "Take the product off its public address, or pause the Supabase project.",
  "Save the API and database logs today. They are kept for days, not months, and only they can show whether somebody came in.",
  `Tell the person responsible for data and partner agreements: which tables (${tables.join(", ")}), how many rows, open since when. They decide who must be told and by which date.`,
  last,
];

function judge(r: Report, a: Agreement, live: boolean, answered: string[], repaired: boolean): Decision {
  const t = tally(r);
  const leaks = r.findings.filter((f) => f.kind === "leak");
  const locks = r.findings.filter((f) => f.kind === "lockout");
  const open = r.questions.filter((x) => !answered.includes(x.id));
  const tables = openPersonal(r);
  const counts = `${t.broken} of ${t.total} promises ${t.broken === 1 ? "is" : "are"} broken: ${plural(t.leaks, "leak")}, ${t.lockouts} locked out.`;

  if (leaks.length && live && tables.length) {
    return {
      verdict: "offline", headline: "Take it offline now", because: `Real people use it, and personal data is open in ${tables.join(", ")}. ${counts}`,
      next: offlineSteps(tables, "Apply the repair, run this check again, then put the product back."),
    };
  }
  if (leaks.length && live) {
    return { verdict: "today", headline: "Keep it up, repair it today", because: `The open tables are not marked as personal data, so this is a fault and not yet an incident. ${counts}`, next: ["Apply the repair today and run this check again.", "Look once more whether the open tables hold anything about a person. If they do, mark them: the advice changes."] };
  }
  if (leaks.length) {
    return { verdict: "stop", headline: "Do not ship", because: counts, next: repaired && r.findings.every((f) => f.clash)
      ? [`Decide with the product manager who may read ${[...new Set(leaks.map((f) => f.table))].join(", ")}. If these people may, change the agreement. If not, change or drop the view.`, "Nobody has to be told: no real person is in it yet."]
      : ["Agree with the product manager that the list below is right.", "Write the repair, try it here, then apply it to the project.", "Nobody has to be told: no real person is in it yet."] };
  }
  if (locks.length) {
    return live
      ? { verdict: "stay", headline: "Keep it up, give people their access back", because: `Nothing leaks, but people cannot do what was agreed. ${counts}`, next: ["Apply the repair at a quiet hour and run this check again.", "Ask whether somebody works around it with the service key. That key skips every rule."] }
      : { verdict: "hold", headline: "Not yet: people are locked out", because: `Nothing leaks, but people cannot do what was agreed. ${counts}`, next: ["Write the repair from the agreement and try it here.", "Do not work around it with the service key. That key skips every rule."] };
  }
  const waits = [
    a.confirmed ? "" : "the agreement is a guess until somebody confirms it",
    t.unproven ? `${plural(t.unproven, "promise")} could not be tried` : "",
    open.length ? `${plural(open.length, "item")} must be read by a person` : "",
  ].filter(Boolean);
  if (waits.length) {
    return { verdict: "open", headline: "Not decided yet", because: `No leak and nobody locked out so far, but ${waits.join(", and ")}.`, next: [a.confirmed ? "" : "Read the agreement, correct it, then confirm it.", t.unproven ? "Add sample rows for the promises marked \"not tried\"." : "", ...open.map((x) => `${x.title}.`)].filter(Boolean) };
  }
  return {
    verdict: "go", headline: live ? (repaired ? "The repair holds. Apply it" : "It may stay up") : `Ready to ship${repaired ? " once this repair is in" : ""}, as far as the database goes`, because: `All ${t.total} promises that were tried are kept.`,
    next: [...(repaired ? ["Apply the repair to the real project and run its own tests."] : []), ...STILL_BY_HAND.map((x) => `Look at it by hand: ${x}`)],
  };
}

/** What a database check cannot see. */
export const STILL_BY_HAND = [
  "no service key or other secret in the pages, the repository or variables the browser receives.",
  "sign-up, password reset and email settings in Supabase Auth.",
  "a backup that somebody has restored once, and an alert that somebody reads.",
];

/** Leaks and lockouts are counted apart, so a repair that swaps one for the other shows both. */
export function compare(before: Report, after: Report) {
  const faults = (r: Report) => new Set([
    ...r.cells.map((c) => [`${c.table} ${c.role} ${c.action}`, c.status] as const),
    ...r.extras.map((c) => [`${c.table} ${c.role} ${c.kind} ${c.label}`, c.status] as const),
  ].flatMap(([key, s]) => (s === "both" ? [`${key} leak`, `${key} lockout`] : s === "leak" || s === "lockout" ? [`${key} ${s}`] : [])));
  const was = faults(before), now = faults(after);
  return { closed: [...was].filter((x) => !now.has(x)).length, open: [...was].filter((x) => now.has(x)).length, broken: [...now].filter((x) => !was.has(x)).length };
}

export const ACTION_WORD: Record<Action, string> = { read: "read", add: "add", change: "change", remove: "delete" };
export const scopeWord = (rule: Rule, s: Scope) => ({ none: "nothing", own: "own rows", flagged: `only rows marked ${rule.flag ?? "..."}`, all: "every row" })[s];

export function promiseText(rule: Rule, role: Role): string {
  const groups = new Map<Scope, string[]>();
  for (const a of ACTIONS) {
    const s = rule.scopes[role][a];
    if (s !== "none") groups.set(s, [...(groups.get(s) ?? []), ACTION_WORD[a]]);
  }
  return [...groups].map(([s, words]) => `${words.join(", ")}: ${scopeWord(rule, s)}`).join("; ") || "nothing";
}

/** A note a product manager can read and file. */
export function launchNote(name: string, d: Decision, r: Report, a: Agreement, repair: Repair | null): string {
  const t = tally(r);
  const list = (x: string[]) => x.map((l) => `- ${l}`).join("\n");
  const bad = r.findings.map((f) => `${f.title}${/[.]$/.test(f.title) ? "" : "."} ${f.why}`);
  return [
    `# ${name}: ${d.headline}`, d.because,
    `The check built the database, made ${r.requests} requests as ${r.people.length} different people and compared the answers with the agreement below.`,
    bad.length ? `## What is wrong\n${list(bad)}` : "",
    repair?.changed.length ? `## What the repair does\n${list(repair.changed.map((c) => `${c.table}: ${c.what}`))}${repair.left.length ? `\n- Left as it was: ${repair.left.join(", ")}` : ""}` : "",
    `## What to do next\n${d.next.map((n, i) => `${i + 1}. ${n}`).join("\n")}`,
    `## Who may do what\nEach column also has what the columns to its left have.\n\n| Table | ${ROLES.map((x) => ({ visitor: "Visitor", educator: "Educator", staff: "Staff" })[x]).join(" | ")} |\n|---|---|---|---|\n${Object.entries(a.rules).map(([n, rule]) => `| ${n} | ${ROLES.map((x) => promiseText(rule, x)).join(" | ")} |`).join("\n")}`,
    t.unproven || r.questions.length ? `## Not shown by this check\n${list([...(t.unproven ? [`${plural(t.unproven, "promise")} could not be tried.`] : []), ...r.questions.map((x) => `${x.title}. ${x.why}`)])}` : "",
    `## Still to look at by hand\n${list(STILL_BY_HAND)}`,
  ].filter(Boolean).join("\n\n") + "\n";
}
