import type { Check, Limits, Offer, Run, Understood } from "./api";

export const money = (x: number) => `$${x.toFixed(2)}`;
export const yuan = (x: number) => `${x < 0 ? "−" : ""}¥${Number(Math.abs(x).toFixed(2))}`;
export const MARK = { pass: "✓", fail: "✕", open: "?" } as const;
export const WORD = { pass: "Yes", fail: "No", open: "Not stated" } as const;
export const DECISION = { buy: "May be bought", ask: "Ask the seller", reject: "Not bought" } as const;

const nameOf = (offers: Offer[], id: string) => offers.find((o) => o.id === id)?.name ?? id;

export function outcome(run: Run, offers: Offer[]): { title: string; text: string; tone: "go" | "ask" | "stop" } {
  const first = run.steps[0];
  const fail = first?.check.conditions.find((c) => c.result === "fail");
  const why = first && fail && run.offer !== first.offer ? `Its first pick, ${nameOf(offers, first.offer)}, was refused. ${fail.says}` : "";
  const cheaper = run.ask.length ? ` ${run.ask.map((id) => nameOf(offers, id)).join(" and ")} would ${run.end === "buy" ? "also " : ""}do if the seller gives the right answer.` : "";
  if (run.end === "buy") {
    const total = run.steps.at(-1)!.check.total!;
    return { tone: "go", title: `The agent may buy ${nameOf(offers, run.offer!)} for ${money(total.usd)}`, text: why + cheaper };
  }
  if (run.end === "ask") return { tone: "ask", title: "The agent may not buy anything yet", text: `${why}${cheaper}`.trim() };
  return { tone: "stop", title: "No offer meets every condition", text: `${why} Change a limit or add another listing.`.trim() };
}

/** What the sentence did not say keeps its old value, so the shopper sees and corrects it in the fields. */
export function withRequest(old: Limits, u: Understood): Limits {
  return { ...old, ...u, height: u.height ?? old.height, most: u.most ?? old.most };
}

/** Names what the sentence left out, so that a kept value or a missing check is no surprise. */
export function notFound(u: Understood, now: Limits): string {
  const out = [u.height === null && `height (still ${now.height} cm)`, u.weight === null && "weight (not checked)",
    u.most === null && `highest total (still $${now.most})`, u.by === null && "date (not checked)"].filter(Boolean);
  return out.length ? `Fields filled. Not in the sentence: ${out.join(", ")}.` : "Fields filled. Check them, then let the agent shop.";
}

export type Change = { label: string; apply: (text: string, check: Check) => string };

function onSizeLine(edit: (line: string) => string) {
  return (text: string, check: Check) => {
    const at = check.conditions.find((c) => c.key === "size")?.quotes[0]?.line;
    return text.split("\n").map((l, i) => (i + 1 === at ? edit(l) : l)).join("\n");
  };
}
const raise = (by: number) => onSizeLine((l) => l.replace(/([¥￥]\s*)(\d+(?:\.\d+)?)/, (_, sign, n) => sign + String(Number(n) + by)));

/** What a seller's page can do between the choice and the payment. Each one edits the Chinese text. */
export const CHANGES: Change[] = [
  { label: "Nothing", apply: (t) => t },
  { label: "Price up ¥20", apply: raise(20) },
  { label: "Price up ¥60", apply: raise(60) },
  { label: "Size sells out", apply: onSizeLine((l) => `${l} 已售罄`) },
  { label: "Fabric turns out water repellent", apply: (t) => `${t}\n更正：面料为防泼水` },
];

export function nextId(offers: Offer[]): { id: string; name: string } {
  const letter = "abcdefghijklmnopqrstuvwxyz".split("").find((l) => !offers.some((o) => o.id === l))!;
  return { id: letter, name: `Offer ${letter.toUpperCase()}` };
}

/** Says whether a model or the plain rules picked, also when the model dropped out halfway. */
export function whoPicked(run: Run): string {
  const rules = run.steps.filter((s) => s.source === "rules");
  if (!rules.length) return "A model picked.";
  const who = rules.length < run.steps.length ? `A model picked ${run.steps.length - rules.length} of ${run.steps.length}, plain rules the rest:` : "Plain rules picked:";
  return `${rules[0].detail} ${who} the cheapest title first, like a hasty shopper.`;
}
