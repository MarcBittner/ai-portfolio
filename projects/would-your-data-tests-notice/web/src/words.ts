import type { Fault, Program } from "./api";

export const number = (n: number) => n.toLocaleString("en-US", { maximumFractionDigits: 0 });
export const many = (n: number, one: string, more = one + "s") => `${number(n)} ${n === 1 ? one : more}`;
export const time = (minutes: number) => (minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)} h${minutes % 60 ? ` ${minutes % 60} min` : ""}`);
export const signed = (p: number) => (p > 0 ? "+" : "") + p.toLocaleString("en-US", { maximumFractionDigits: 1 }) + "%";

/** The total that moved most; when no total moved, the first one. */
export const headline = (f: Fault) => [...f.effect.totals].sort((a, b) => Math.abs(b.percent) - Math.abs(a.percent))[0];

export const WAY_OUT = {
  code: "No kind of test here sees it. A unit test with a known answer, or a reviewer, has to.",
  data: "No kind of test here sees it. Ask the sender for a control figure to compare with.",
};

/** What a lead would write under the pull request of the person who owns the tests. */
export function reviewNote(p: Program): string {
  const reach = p.faults.filter((f) => f.state === "missed" || f.state === "warned");
  if (reach.length === 0) return `${p.owner}, the ${p.tests} tests on ${p.name} stop each planted mistake that would move the report. Nothing to add.`;
  const worst = reach.find((f) => f.id === p.worst) ?? reach[0];
  const top = headline(worst);
  const lines = [
    `${p.owner}, ${p.green === p.tests ? `all ${p.tests}` : p.green} of your tests on ${p.name} are green today, and ${many(reach.length, "planted mistake")} would still reach the client.`,
    "",
    `The largest: ${worst.title.toLowerCase()}. ${top.label.replace(", $", "")} would read ${number(top.wrong)} instead of ${number(top.right)}${worst.state === "warned" ? ", and the one test that sees it only warns" : ""}.`,
  ];
  if (p.idle.length > 0) lines.push(`${p.idle.length} of the ${p.tests} tests notice none of these mistakes. Keep them if they guard something else, but do not count on them.`);
  if (p.all.tests.length > 0) {
    lines.push("", `Please add, about ${time(p.all.minutes)} in all:`);
    for (const t of p.all.tests) lines.push(`- ${t.label}. It notices: ${t.sees.map((s) => s.toLowerCase()).join("; ")}.`);
  }
  const silent = reach.filter((f) => f.silent);
  if (silent.length > 0) lines.push("", `No test of these kinds sees: ${silent.map((f) => f.title.toLowerCase()).join("; ")}. Let us talk about a control figure or a unit test for ${silent.length === 1 ? "it" : "them"}.`);
  return lines.join("\n");
}
