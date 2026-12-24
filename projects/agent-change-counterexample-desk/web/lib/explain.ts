import { expectedTotal, money, ownOrders, RULES } from "./rules";
import type { CheckResult, Finding, Matter } from "./search";
import { SITUATIONS } from "./situations";
import type { Case, Exchange, Names, Settings, Statement } from "./types";

export const NAMES: Names = { 1: "Harbor Supply", 2: "Quarry Tools", 3: "Lantern Foods" };
export const nameOf = (names: Names, company: number) => names[company] ?? `Company ${company}`;

/** The question and answer that show the fault: for a lost order, the page that should have held it. */
export function evidence({ smallest: c, trace, violations }: Finding): { label: string; exchange: Exchange<unknown> } {
  const v = violations[0]!;
  let page = v.page;
  if (v.kind === "missing") {
    const own = ownOrders(c);
    const before = own.slice(0, own.findIndex((o) => o.id === v.orderId)).map((o) => o.id);
    const last = trace.pages.findLastIndex((p) => p.response.data?.orders.nodes.some((n) => before.includes(n.id)));
    page = Math.min(last + 2, trace.pages.length);
  } else if (v.kind === "error") page = trace.pages.findIndex((p) => p.response.errors) + 1;
  if (page !== null) return { label: `Page ${page}`, exchange: trace.pages[page - 1]! };
  return { label: `Order ${v.orderId} opened by its number`, exchange: trace.byId[c.orders.findIndex((o) => o.id === v.orderId)]! };
}

export const oneLine = (s: Statement) => `${s.sql.replace(/\s+/g, " ").trim()}  with ${JSON.stringify(s.params)}`;

export function pagesInWords({ smallest, trace }: Finding): string {
  return trace.pages.slice(0, 8).map((p, i) => {
    const ids = p.response.data?.orders.nodes.map((n) => n.id) ?? [];
    const what = p.response.errors ? "error" : ids.length === 0 ? "empty" : `order ${ids.join(", ")}`;
    return `Page ${i + 1}: ${what}${i === 0 && smallest.late ? ` (then order ${smallest.late.id} arrives)` : ""}`;
  }).join(". ") + (trace.pages.length > 8 ? " and so on." : ".");
}

export function ruleInWords(rule: Finding["rule"], s: Settings): string {
  const { text } = RULES.find((r) => r.id === rule)!;
  if (rule === "money") return `${text} Rounded ${s.rounding === "line" ? "on each line" : "once, on the whole order"}.`;
  return rule === "cost" ? `${text} Agreed: ${s.maxStatements}.` : text;
}

const describe = (c: Case, names: Names, s: Settings) => [
  `Signed in: ${nameOf(names, c.viewer)}. Orders a page: ${c.pageSize}.`,
  ...c.orders.map((o) => `Order ${o.id}, ${nameOf(names, o.company)}, placed ${o.placedAt}, ${o.lines.map((l) => `${l.quantity} x ${money(l.unitCents)}`).join(" + ")}, `
    + `discount ${o.discountBp / 100}%, total ${money(expectedTotal(o, s.rounding))}, ${o.invoice === null ? "no invoice yet" : `invoice ${o.invoice}`}.`),
  ...(c.late ? [`Order ${c.late.id}, ${nameOf(names, c.late.company)}, arrives after page 1 was opened.`] : []),
];

export function reviewComment(f: Finding, matters: Matter[], settings: Settings, names: Names): string {
  const shown = evidence(f);
  const list = (passes: boolean) => matters.filter((m) => m.passes === passes).map((m) => `- ${m.change}`);
  return [
    f.violations[0]!.text,
    "", `Agreed rule: ${ruleInWords(f.rule, settings)}`,
    "", "Smallest case that shows it:", ...describe(f.smallest, names, settings).map((l) => `- ${l}`),
    "", `What the buyer got: ${pagesInWords(f)}`,
    ...shown.exchange.sql.slice(0, 1).map((s) => `${shown.label} ran, from line ${s.line ?? "?"}: ${oneLine(s)}`),
    ...(list(true).length ? ["", "Any one of these makes it pass:", ...list(true)] : []),
    ...(list(false).length ? ["", "These change nothing:", ...list(false)] : []),
    "", "Please fix the cause, not only this case, and keep the case as a test.",
  ].join("\n").slice(0, 6000);
}

const HARM: Record<Finding["rule"], string> = {
  own: "a buyer can see an order that belongs to another company",
  once: "the order list can leave out an order, repeat one or show an empty page",
  open: "some orders do not open, or open with the wrong invoice",
  money: "some order totals differ from what was agreed",
  cost: "long pages load the database more than agreed and would be slow on a busy day",
};

export interface Basis { own: boolean; testsPass: boolean }

export const triedOn = (result: CheckResult, own: boolean) => own
  ? `on the orders we have, at ${result.tried} page ${result.tried === 1 ? "size" : "sizes"}` : `on ${result.tried} made-up order lists`;

export function clientNote(result: CheckResult, { own, testsPass }: Basis): string {
  if (result.findings.length === 0 && !testsPass) {
    return "We are holding the order history back. It kept all five agreed rules in our check, but not all of its own tests pass yet. We will tell you when they do.";
  }
  if (result.findings.length === 0) {
    const tried = SITUATIONS.filter((s) => (result.situations[s.id] ?? 0) > 0).map((s) => s.text.toLowerCase());
    return `The order history is ready for you to try. We ran it ${triedOn(result, own)}, and it kept all five agreed rules. `
      + `Among them: ${tried.join("; ")}.`;
  }
  const harm = result.findings.map((f) => HARM[f.rule]).join(", and ");
  return `We are holding the order history back. In our check ${harm}. We have a small example that shows it every time. `
    + "The change goes back for repair and is checked again before you see it.";
}

export function reviewRecord(input: {
  change: string; hash: string; settings: Settings; seed: number | null; tests: string;
  result: CheckResult; comments: string[]; testsPass: boolean;
}): string {
  const { change, hash, settings, seed, tests, result, comments, testsPass } = input;
  return [
    `# Review record: ${change}`, "",
    `- Decision: ${result.findings.length ? "do not merge" : testsPass ? "no agreed rule broken" : "no agreed rule broken, but its own tests do not all pass"}`,
    `- OrderHistory.php, SHA-256: ${hash}`,
    `- The change's own tests: ${tests}`,
    seed === null ? `- Tried on the reviewer's own orders, at ${result.tried} page sizes` : `- Order lists tried: ${result.tried}, seed ${seed}`,
    `- Rounding: ${settings.rounding === "line" ? "on each line" : "once on the order"}. SQL statements a page: ${settings.maxStatements} at most.`, "",
    "## Situations tried", "", ...SITUATIONS.map((s) => `- ${s.text}: ${result.situations[s.id] ?? 0}`), "",
    ...comments.flatMap((c, i) => [`## Finding ${i + 1}`, "", c, ""]),
    "## For the client", "", clientNote(result, { own: seed === null, testsPass }), "",
  ].join("\n");
}
