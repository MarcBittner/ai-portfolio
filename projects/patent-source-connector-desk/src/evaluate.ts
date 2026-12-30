/** Questions with answers labelled by hand from the invented records. */
import { ask, Rules } from "./agent.js";
import { Stage } from "./tools.js";

export const CASES = [
  { question: "Can DM-1001 still block us?", expect: "cannot block" },
  { question: "Can DM-1002 still block us?", expect: "could still block" },
  { question: "Can DM-1004 still block us?", expect: "cannot block" },
  { question: "Can DM-1005 still block us?", expect: "not determined" },
  { question: "Can DM-1007 still block us?", expect: "cannot block" },
  { question: "Who owns DM-1002?", expect: "Heron Seal Holdings" },
  { question: "Who owns DM-1006?", expect: "Fennel Grid" },
  { question: "Who owns DM-1003?", expect: "Cobalt Harbor Labs" },
];

export async function evaluate(stage: Stage, rules: Rules) {
  const rows: { question: string; expect: string; got: string; result: string }[] = [];
  for (const c of CASES) {
    const f = (await ask(c.question, stage, "none", rules)).findings[0];
    const owner = c.question.startsWith("Who");
    const got = owner ? f.owner ?? "not determined" : f.verdict;
    const result = got === c.expect ? "right" : got === "not determined" ? "held back" : "wrong";
    rows.push({ ...c, got, result });
  }
  const count = (r: string) => rows.filter((x) => x.result === r).length;
  return { rows, right: count("right"), heldBack: count("held back"), wrong: count("wrong") };
}
