import { bits, makePlan, patches } from "./engine.ts";
import type { Clash, Plan, Red, Survey, Workspace } from "./types.ts";

export const list = (names: string[]) => (names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} and ${names.at(-1)}`);
export const count = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;
export const nameOf = (ws: Workspace, mask: number) => list(bits(mask).map((i) => ws.branches[i].name));

/** The clash that keeps a branch out: each other branch in it is going. */
export function blocker(s: Survey, plan: Plan, i: number): Clash | undefined {
  return s.clashes.find((c) => c.mask & (1 << i) && ((c.mask & ~(1 << i)) & ~plan.mask) === 0);
}

export function whyWaits(ws: Workspace, s: Survey, plan: Plan, i: number): string {
  const fault = s.faults[i];
  if (fault?.kind === "proof") return fault.checks ? "Its check also passes without the change, so it proves nothing." : "It has no check, so nothing is proved.";
  if (fault) return `Red on its own: ${fault.reds[0].why}`;
  const c = blocker(s, plan, i);
  return c ? `Clashes with ${nameOf(ws, c.mask & ~(1 << i))}.` : "Red together with the branches that are going.";
}

export function mustNote(ws: Workspace, s: Survey, must: number): string {
  if (!must) return "";
  const plan = makePlan(ws, s, must);
  if (!plan.possible) {
    const bad = bits(must).find((i) => s.faults[i]);
    if (bad !== undefined) return `${ws.branches[bad].name} cannot go yet. ${whyWaits(ws, s, plan, bad)} Unmark it, or send it back.`;
    const c = s.clashes.find((x) => (x.mask & ~must) === 0);
    if (!c) return "The branches you marked are red together.";
    const n = bits(c.mask).length;
    return `${nameOf(ws, c.mask)} cannot ${n === 2 ? "both" : "all"} go. Red check: ${c.reds[0].check}. Unmark one, or send one back.`;
  }
  const free = bits(makePlan(ws, s, 0).mask).length, now = bits(plan.mask).length;
  return free === now ? `What you marked costs nothing: ${now} can go either way.` : `What you marked costs ${count(free - now, "branch", "branches")}: ${now} can go, without the marks ${free}.`;
}

export interface Refusal { reason: string; reds: Red[] }

const code = (name: string, text: string | null) => `--- ${name}\n${text === null ? "(deleted)" : text.trimEnd()}\n`;

/** The whole order for the agent. It must be able to work from this text and nothing else. */
export function brief(ws: Workspace, s: Survey, i: number, clash: Clash | null, refused: Refusal | null): string {
  const b = ws.branches[i], fault = s.faults[i], out = [`# ${b.name}: send back`, "", `Ticket: ${b.ticket}`];
  const others = clash ? bits(clash.mask & ~(1 << i)).map((n) => ws.branches[n]) : [];
  if (clash) {
    out.push("", `Your branch is green alone. Together with ${list(others.map((o) => o.name))} this goes wrong:`);
    for (const r of clash.reds) out.push(`- ${r.check}. ${r.why}`);
  } else if (fault?.kind === "proof") {
    out.push("", "Your checks also pass on the shared code without your change. They prove nothing yet.",
      "Write a check that fails on the shared code without your change, and passes with it. Test the case in the ticket.");
  } else if (fault) {
    out.push("", "Your branch is red on its own:");
    for (const r of fault.reds) out.push(`- ${r.check}. ${r.why}`);
  }
  if (refused) {
    out.push("", `Your last answer was refused. ${refused.reason}`);
    for (const r of refused.reds) out.push(`- ${r.check}. ${r.why}`);
  }
  out.push("", "Done when:", `- the checks of your own ticket are green${others.length ? `, alone and together with ${list(others.map((o) => o.name))}` : ""}`,
    "- each of the team's rules is green");
  out.push("", "Limits:", "- Do not change rules.ts.", ...(fault?.kind === "proof" ? [] : ["- Do not change your own checks."]),
    "- Do not undo your ticket to get to green.", "- Send each file you change in full.");
  if (others.length) {
    out.push("", "What the other side changed:");
    for (const o of others) for (const p of patches(ws, o)) out.push(`--- ${o.name}: ${p.file}`, ...p.lines);
  }
  out.push("", "Your files now:", ...Object.entries(b.files).map(([f, t]) => code(f, t)), code("your checks", b.checks));
  const mine = new Set(Object.keys(b.files));
  out.push("The other shared files:", ...Object.entries(ws.base).filter(([f]) => !mine.has(f)).map(([f, t]) => code(f, t)), code("rules.ts (read only)", ws.rules));
  return out.join("\n");
}

export interface Reading { why: string; lines: number; files: string[] }

export function reading(ws: Workspace, plan: Plan): Reading[] {
  const by = new Map<string, Reading>();
  for (const i of bits(plan.mask)) for (const p of patches(ws, ws.branches[i])) {
    const why = Object.hasOwn(ws.read, p.file) ? ws.read[p.file] : "";
    if (!why) continue;
    const r = by.get(why) ?? { why, lines: 0, files: [] };
    r.lines += p.lines.filter((l) => /^[+-]/.test(l)).length;
    if (!r.files.includes(p.file)) r.files.push(p.file);
    by.set(why, r);
  }
  return [...by.values()].sort((a, b) => b.lines - a.lines);
}

export function mergeList(ws: Workspace, s: Survey, plan: Plan): string {
  const order = plan.order ?? bits(plan.mask);
  const out = ["Merge today, in this order:"];
  for (const i of order) out.push(`  git merge --no-ff agent/${ws.branches[i].id}`);
  const r = reading(ws, plan);
  if (r.length) out.push(`A person reads: ${r.map((x) => `${x.why} (${x.files.join(", ")}, ${count(x.lines, "line")})`).join("; ")}`);
  const rest = ws.branches.map((_, i) => i).filter((i) => !(plan.mask & (1 << i)));
  if (rest.length) out.push("Not today:", ...rest.map((i) => `  ${ws.branches[i].name}: ${whyWaits(ws, s, plan, i)}`));
  return out.join("\n");
}

export function headline(n: number, redAlone: number, able: number, reds: number): string {
  const start = redAlone ? `${n - redAlone} of ${count(n, "agent branch", "agent branches")} ${n - redAlone === 1 ? "is" : "are"} green alone.` : `${n === 1 ? "The agent branch is" : `All ${n} agent branches are`} green alone.`;
  if (able < 2) return able ? `${start} ${n === 1 ? "It" : "One"} can be merged.` : `${start} None can be merged yet.`;
  return reds ? `${start} Merged together, ${count(reds, "check")} ${reds === 1 ? "goes" : "go"} red.` : `${start} Merged together, they stay green.`;
}
