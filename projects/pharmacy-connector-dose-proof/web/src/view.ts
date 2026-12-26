import type { Config, Order, Proof, Rules, Run } from "./api";

const RANK: Record<string, number> = { wrong: 0, unexplained: 1, held: 2, "not compared": 3, "set aside": 4, same: 5 };

export const badness = (o: Order) => (o.ratio ? Math.max(o.ratio, 1 / o.ratio) : 0);

/** Worst first: what would hurt a patient most stands on top. */
export const sorted = (orders: Order[]) =>
  [...orders].sort((a, b) => (RANK[a.status] ?? 9) - (RANK[b.status] ?? 9) || badness(b) - badness(a) || a.rx.localeCompare(b.rx));

export const plural = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;

export function headline(p: Proof): { title: string; text: string } {
  if (p.verdict === "stop") {
    if (p.lost) return {
      title: "Do not switch this connector on",
      text: `The best set of rules explains only ${Math.max(...p.rules.flatMap((r) => r.options.map((o) => o.fits)))} of the ${p.compared} past orders. ` +
        `First check which column is which, under "Your own files".`,
    };
    if (!p.wrong) return { title: "Do not switch this connector on", text: "A rule or an answer goes against the powder that was weighed. See the rules below." };
    const w = p.worst!;
    return {
      title: "Do not switch this connector on",
      text: `It would print ${p.wrong} of ${p.compared} past orders as a different tablet than the pharmacy made. Worst: order ${w.rx}, ${w.drug}. ` +
        `The pharmacy made ${w.made}. The connector would print ${w.would}: ${w.why}.`,
    };
  }
  if (p.verdict === "part") {
    return {
      title: "Ready for part of the orders",
      text: `${p.same} of ${p.compared} past orders come out as the tablet the pharmacy made. ` +
        `${plural(p.questions.length, "question")} for the pharmacist ${p.questions.length === 1 ? "is" : "are"} left. Until then the connector holds the orders they touch and prints the rest.`,
    };
  }
  const aside = p.orders.filter((o) => o.status === "set aside").length;
  return {
    title: "Ready to switch on",
    text: `${p.same} of ${p.compared} past orders come out as the tablet the pharmacy made, and no rule rests on a guess.` +
      (aside ? ` ${plural(aside, "order")} ${aside === 1 ? "was" : "were"} explained by the pharmacist and set aside.` : ""),
  };
}

/** What a question's button changes: the answer is kept, and the connector's rule follows it. */
export function answered(rules: Rules, set: Record<string, string>): Rules {
  const next: Rules = { ...rules, basis: { ...rules.basis } };
  for (const [k, v] of Object.entries(set)) {
    if (k.startsWith("basis:")) next.basis[k.slice(6)] = v as "base" | "salt";
    else next[k as "unit" | "strength" | "qty"] = v;
  }
  return next;
}

export const afterPrinting = (c: Config, r: Run): Config => ({
  ...c, known: { ...c.known, ...Object.fromEntries(r.print.map((p) => [p.rx, [p.job.label_mg, p.job.tablets] as [number, number]])) },
});

export function readingWords(r: string[]): string {
  const unit: Record<string, string> = {
    name_mg: "a blank unit comes from the drug name, else mg", mg: "a blank unit is mg", mcg: "a blank unit is mcg",
    name_mcg: "a blank unit comes from the drug name, else mcg",
  };
  return `strength is one ${r[1] === "dose" ? "dose, split over its tablets" : "tablet"}; quantity is ${r[2]}; ${unit[r[0]]}`;
}
