import { toCsv } from "./engine/csv";
import type { Plan } from "./engine/plan";

export function decisionLog(plan: Plan, bulk: string[]): string {
  const rows = plan.deals.flatMap((d) => [
    ...d.questions.map((q) => {
      const label = (v: string) => q.options.find((o) => o.value === v)!.label;
      return [d.id, d.supplier, q.title, label(q.proposal), q.answer ? label(q.answer) : "",
        !q.answer ? "open" : bulk.includes(q.key) ? "accepted with all proposals" : "decided one by one", q.facts.join("; ")];
    }),
    ...plan.choices.signedNow.filter((k) => k.split("|")[0] === d.contract?.no)
      .map((k) => [d.id, d.supplier, `Is amendment ${k.split("|")[1]} signed?`, "", "Recorded as signed on this desk", "decided one by one", "Not signed in the extract"]),
    ...(d.docChoice && plan.choices.answers[`doc:${d.id}`] === "CPA"
      ? [[d.id, d.supplier, "Which Fusion document?", "Blanket purchase agreement", "Contract purchase agreement", "decided one by one", d.why]] : []),
  ]);
  return toCsv(["deal", "supplier", "question", "proposal", "decision", "how", "facts"], rows);
}
