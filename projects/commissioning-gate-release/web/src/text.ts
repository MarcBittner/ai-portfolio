import { show } from "./days";
import type { FindingKind, Hours } from "./evidence";
import { HORIZON, type CompareValue, type GatePlan, type Plan } from "./plan";
import type { Data } from "./types";

export const money = (n: number) => `$${Math.round(n).toLocaleString("en-US")}`;
export const hours = (n: number) => `${+n.toFixed(1)} h`;
export const percent = (n: number) => `${n > 0.99 && n < 1 ? "99" : Math.round(n * 100)}%`;
export const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
export const byLane = (h: Hours) => Object.entries(h).map(([l, n]) => `${hours(n)} ${l}`).join(", ");

export function verdict(g: GatePlan): string {
  if (g.mode === "go") return "Go";
  if (g.mode === "work") return "Go, once the work is done";
  if (g.mode === "split") return "Split the test";
  return g.testDate ? `Move to ${show(g.testDate)}` : "No date can be given";
}

/** Nobody can finish, so the price has to stop somewhere. The reader must see where. */
const capped = (g: GatePlan) => (g.readyDate === null && g.gate.lateDay > 0 ? ` The cost counts late days up to ${HORIZON} working days from today.` : "");
export const asReportedTotal = (plan: Plan) => `${plan.gates.some((g) => g.asReportedCapped) ? "at least " : ""}${money(plan.asReported)}`;

export function reason(g: GatePlan): string {
  const day = show(g.gate.date);
  if (g.mode === "go") {
    const open = g.judged.notNeeded.length;
    return `Every point its ${plural(g.judged.tests.length, "test")} ${g.judged.tests.length === 1 ? "needs" : "need"} is proven.${open ? ` ${plural(open, "open point")} ${open === 1 ? "is" : "are"} in no test.` : ""}`;
  }
  if (g.mode === "work") return `${byLane(g.hours)} of work fits before ${day} with the people placed here.`;
  const when = g.readyDate ? show(g.readyDate) : "";
  if (g.mode === "split") {
    return `Run ${g.firstTests.join(", ")} on ${day}. ${g.readyDate ? `The rest can run from ${when}.` : "Nobody placed here can close the rest."} ${g.tight}${capped(g)}`.trim();
  }
  return `${g.tight}${g.readyDate ? ` It is ready for ${when}.` : ""} ${g.freeToMove ? `Moving is free until ${show(g.decideBy)}.` : "The notice period has started, so the booked crew must be paid."}${capped(g)}`.trim();
}

export const CAUSE: Record<FindingKind, { title: string; fix: string }> = {
  changed: { title: "Changed after the check", fix: "Get the before/after compare, or check these points again." },
  clash: { title: "Two controllers on one address", fix: "Give one a new address, then check the points of both again." },
  disagree: { title: "Signed as a pass, but the readings disagree", fix: "Correct the scale or the wiring, then check again." },
  failed: { title: "Last check failed", fix: "Repair, then check again." },
  signer: { title: "Signed without a certificate", fix: "Check again with somebody who holds the certificate." },
  zero: { title: "Checked at zero", fix: "Check again at a working value." },
  never: { title: "Never checked", fix: "Check it." },
  noReadings: { title: "Signed without readings", fix: "Check again and write both readings down." },
};

export function decisionNote(d: Data, plan: Plan, compares: CompareValue[]): string {
  const name = (id: string) => plan.gates.find((g) => g.gate.id === id)?.gate.name ?? id;
  const lines = [`Test gates, ${show(d.today)}`, ""];
  for (const g of plan.gates) {
    const ready = g.judged.tests.filter((t) => t.ready).length;
    lines.push(`${g.gate.name} (${g.gate.level}, ${show(g.gate.date)}): ${verdict(g).toUpperCase()}`,
      `  Reported ${percent(g.judged.reported)} checked. ${ready} of ${plural(g.judged.tests.length, "test")} can run on today's evidence.`, `  ${reason(g)}`);
    if (g.cost) lines.push(`  Cost: ${money(g.cost)}.`);
    lines.push("");
  }
  lines.push("People");
  for (const p of plan.people) {
    lines.push(`  ${p.person.id}: ${p.at ? `${p.travels ? "goes to" : "at"} ${name(p.at)}` : "not needed on a site"}${Object.keys(p.work).length ? `, ${byLane(p.work)}` : ""}`);
  }
  if (compares.length) {
    lines.push("", "Ask for today");
    for (const c of compares) lines.push(`  The before/after compare for ${c.change} at ${name(c.gate)}. It can save up to ${money(c.saves)}.`);
  }
  lines.push("", `This plan costs ${money(plan.total)}, travel included. Going ahead on the reported percentages would cost ${asReportedTotal(plan)}.`);
  return lines.join("\n");
}
