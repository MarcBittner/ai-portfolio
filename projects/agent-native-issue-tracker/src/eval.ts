import { createHash } from "node:crypto";
import { extract, Version, VERSIONS } from "./extract";
import { Label, Priority, TeamCode } from "./types";

export { VERSIONS };
export const PRODUCTION: Version = "v1-lexicon";
export const HELD_CAP = 0.3;

export interface Row { text: string; team: TeamCode | "TRIAGE"; priority: Priority; type: Label | "Other" }
const r = (text: string, team: Row["team"], priority: Priority, type: Row["type"]): Row => ({ text, team, priority, type });
export const LABELLED: Row[] = [
  r("Sync drops edits when two people change the same issue offline, customers lost work.", "PLAT", 1, "Bug"),
  r("GraphQL API returns a wrong cursor after a row is deleted.", "PLAT", 2, "Bug"),
  r("Search query is slow for big workspaces, latency over 4 seconds.", "PLAT", 0, "Performance"),
  r("Webhook retries fire twice, receivers see duplicates.", "PLAT", 0, "Bug"),
  r("Postgres migration locks the table for minutes during deploy.", "PLAT", 0, "Other"),
  r("Rate limit on the API is too low for bulk import, nice to have a higher cap someday.", "PLAT", 4, "Improvement"),
  r("Server errors on every import in production, blocking the launch.", "PLAT", 1, "Bug"),
  r("Board view crashes when a card has an emoji title.", "WEB", 1, "Bug"),
  r("Add a keyboard shortcut for quick filter, would be nice when someone has time.", "WEB", 4, "Feature"),
  r("Dark mode contrast on the status badges is hard to read, polish when you get a chance.", "WEB", 4, "Improvement"),
  r("The sidebar button does nothing in Safari, broken since last release.", "WEB", 2, "Bug"),
  r("Modal for new issue is slow to open, feels laggy.", "WEB", 0, "Performance"),
  r("Board view scrolling is a bit sluggish past 500 cards.", "WEB", 4, "Performance"),
  r("This is not minor: the browser tab freezes and customers lost unsaved drafts.", "WEB", 1, "Bug"),
  r("Push notification arrives minutes late on Android, regression from last week.", "MOB", 2, "Bug"),
  r("iOS app crashes on launch for some accounts.", "MOB", 1, "Bug"),
  r("Support for swipe to archive on mobile would be nice to have.", "MOB", 4, "Feature"),
  r("Android widget shows the wrong issue count.", "MOB", 2, "Bug"),
  r("Allow drafts offline on iOS, we would like this for flights.", "MOB", 0, "Feature"),
  r("Agent comments should cite the issue they act on.", "AI", 0, "Other"),
  r("Prompt injection in issue text reaches the agent, security risk.", "AI", 1, "Security"),
  r("Suggest labels automatically when a new issue is created, auto-label would be great.", "AI", 0, "Feature"),
  r("Copilot summary is wrong when an issue has many comments.", "AI", 2, "Bug"),
  r("LLM summaries could be better formatted, cosmetic only.", "AI", 4, "Improvement"),
  r("People keep asking me to nudge teammates when a review waits too long.", "TRIAGE", 0, "Other"),
  r("The new onboarding checklist confuses people.", "TRIAGE", 0, "Improvement"),
  r("Customers say the product feels slower than last month.", "TRIAGE", 0, "Performance"),
  r("Our docs for importing from a spreadsheet are out of date.", "TRIAGE", 0, "Docs"),
  r("Data loss reported by two customers, we do not know where yet.", "TRIAGE", 1, "Bug"),
  r("Can we get a weekly digest email of what changed?", "TRIAGE", 0, "Feature"),
];

export interface VersionScore {
  version: string; n: number; teamCorrect: number; teamWrong: number; teamHeld: number; priorityCorrect: number; priorityWrong: number;
  priorityHeld: number; urgentMisses: number; typeCorrect: number; typeWrong: number; heldRate: number; correct: number;
  wrongRows: { text: string; field: string; expected: string; got: string }[];
}

export function scoreVersion(version: Version): VersionScore {
  const s: VersionScore = { version, n: LABELLED.length, teamCorrect: 0, teamWrong: 0, teamHeld: 0, priorityCorrect: 0, priorityWrong: 0, priorityHeld: 0, urgentMisses: 0, typeCorrect: 0, typeWrong: 0, heldRate: 0, correct: 0, wrongRows: [] };
  for (const row of LABELLED) {
    const e = extract(row.text, version);
    if (e.team === null) { s.teamHeld++; if (row.team === "TRIAGE") s.teamCorrect++; }
    else if (e.team === row.team) s.teamCorrect++;
    else { s.teamWrong++; s.wrongRows.push({ text: row.text, field: "team", expected: row.team, got: e.team }); }
    if (e.priority === null) { s.priorityHeld++; if (row.priority === 0) s.priorityCorrect++; }
    else if (e.priority === row.priority) s.priorityCorrect++;
    else {
      s.priorityWrong++;
      s.wrongRows.push({ text: row.text, field: "priority", expected: String(row.priority), got: String(e.priority) });
      if (row.priority === 1) s.urgentMisses++;
    }
    if (row.priority === 1 && e.priority === null) s.urgentMisses++;
    const t = e.labels[0] ?? "Other";
    if (t === row.type) s.typeCorrect++; else s.typeWrong++;
  }
  s.heldRate = round3(s.teamHeld / s.n);
  s.correct = s.teamCorrect + s.priorityCorrect + s.typeCorrect;
  return s;
}
const round3 = (x: number) => Math.round(x * 1000) / 1000;

export function gate(candidate: Version): { version: string; passed: boolean; reasons: string[] } {
  const s = scoreVersion(candidate), prod = scoreVersion(PRODUCTION);
  const reasons: string[] = [];
  if (s.urgentMisses > 0) reasons.push(`${s.urgentMisses} urgent report(s) not rated Urgent (an urgent issue left or downgraded)`);
  if (s.teamWrong > 0) reasons.push(`${s.teamWrong} report(s) routed to the wrong team`);
  if (s.priorityWrong > 0) reasons.push(`${s.priorityWrong} report(s) given the wrong priority (${s.wrongRows.filter((w) => w.field === "priority").map((w) => `"${w.text.slice(0, 40)}..." as ${w.got}`).join("; ")})`);
  if (s.heldRate > HELD_CAP) reasons.push(`${Math.round(s.heldRate * 100)}% of reports left for triage, over the ${HELD_CAP * 100}% cap`);
  if (s.correct < prod.correct) reasons.push(`fewer fields correct than production (${s.correct} vs ${prod.correct})`);
  return { version: candidate, passed: reasons.length === 0, reasons };
}

export function report() {
  const versions = VERSIONS.map(scoreVersion);
  const digest = createHash("sha256").update(JSON.stringify(versions)).digest("hex").slice(0, 12);
  return { production: PRODUCTION, versions, gates: Object.fromEntries(VERSIONS.map((v) => [v, gate(v)])), digest };
}
