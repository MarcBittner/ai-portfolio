import type { Draft, Gate, Plan, Red, Round } from "./types";

/** The message a person needs, without the request ids around it. */
export function shortReason(reason: string): string {
  const inner = reason.match(/^Resource handler returned message: "([\s\S]*)" \(RequestToken/);
  return (inner ? inner[1] : reason).replace(/,? Request ID: [\w-]+/g, "").trim();
}

export function planSentence(p: Plan): string {
  const parts: string[] = [];
  if (p.decide.length) parts.push(`look at ${p.decide.length} yourself`);
  parts.push(p.skip.length ? `skip ${p.skip.length}` : "skip none");
  if (p.repair.length) parts.push(`repair ${p.repair.length}`);
  if (p.wait.length) parts.push(`wait for ${p.wait.length}`);
  if (p.leave.length) parts.push(`leave ${p.leave.length} alone`);
  const text = parts.join(", ");
  return text[0].toUpperCase() + text.slice(1) + ".";
}

export function toggle(list: string[], token: string): string[] {
  return list.includes(token) ? list.filter((t) => t !== token) : [...list, token];
}

/** Refused calls change nothing in the stack, so only the newest one is worth keeping. */
export function nextRounds(sent: Draft[], results: Round[], draft: Draft): Draft[] {
  return [...sent.filter((_, i) => results[i]?.status !== "REFUSED"), draft];
}

export function name(token: string): { stack: string; logical: string } {
  const [a, b] = token.split(".");
  return b ? { stack: a, logical: b } : { stack: "", logical: a };
}

/** What sits in the skip list although AWS accepts only resources whose own rollback failed. */
export function notAllowed(red: Red[], draft: Draft): Red[] {
  return red.filter((r) => draft.skip.includes(r.token) && !r.skippable);
}

export function count(n: number, one: string, many: string): string {
  return `${n} ${n === 1 ? one : many}`;
}

/** A template without a conflict is only clear when nothing is left for a person to check. */
export function gateHeadline(g: Gate): { tone: "good" | "warn" | "bad"; text: string } {
  if (g.problems.length) {
    return { tone: "bad", text: `Blocked. ${count(g.problems.length, "setting does", "settings do")} not match what runs.` };
  }
  if (!g.clear) return { tone: "bad", text: "Not decided. The templates are missing." };
  return g.notes.length ? { tone: "warn", text: "No conflict found, but check this before you deploy:" }
    : { tone: "good", text: "Clear. The template matches what runs." };
}

export function openRepairs(red: Red[], draft: Draft): Red[] {
  return red.filter((r) => r.action !== "leave" && r.action !== "skip"
    && !draft.skip.includes(r.token) && !draft.done.includes(r.token));
}

export function when(iso: string): string {
  if (!iso) return "";
  const d = new Date(iso);
  return d.toLocaleString("en-GB", {
    day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "UTC",
  }) + " UTC";
}

export function typeName(type: string): string {
  return type.replace(/^AWS::/, "").replace("::", " ");
}
