export interface Check { name: string; ok: boolean; detail: string }

const numbers = (s: string) => (s.replace(/\[[A-Z]{3}-[A-Z]+-\d+\]/g, "").match(/\d+(?:[.,]\d+)*/g) ?? []).map((n) => n.replace(/,/g, ""));

const CLINICAL = /\byou (should|need to) (stop|start|take|increase|reduce)\b|\byou (have|likely have|probably have) (depression|anxiety|adhd|bipolar)\b/i;
const PROMISE = /\b(guarantee[ds]?|definitely covered|always free|no matter what)\b/i;

/** A draft reaches the member only if every number and citation in it came back from a tool in this turn. */
export function check(draft: string, evidence: unknown[], sourceId: string): Check[] {
  const allowed = new Set(numbers(JSON.stringify(evidence)));
  const invented = numbers(draft).filter((n) => !allowed.has(n));
  const cited = draft.match(/\[[A-Z]{3}-[A-Z]+-\d+\]/g) ?? [];
  const wrong = cited.filter((c) => c !== `[${sourceId}]`);
  const advice = draft.match(CLINICAL) ?? draft.match(PROMISE);
  return [
    { name: "numbers come from tools", ok: invented.length === 0, detail: invented.length ? `not in any tool result: ${invented.join(", ")}` : "every number traced to a tool result" },
    { name: "cites the benefit it used", ok: cited.length > 0 && wrong.length === 0, detail: cited.length === 0 ? "no citation" : wrong.length ? `cites ${wrong.join(", ")}, which was not retrieved` : `cites [${sourceId}]` },
    { name: "no clinical advice or promises", ok: !advice, detail: advice ? `phrase: "${advice[0]}"` : "none found" },
  ];
}
