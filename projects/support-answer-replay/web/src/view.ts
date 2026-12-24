import type { Detail, Overview, Report, Row, Run, Verdict } from "./types";

export const NAMES: Record<Verdict, string> = {
  "wrong-result": "Does something else", "not-possible": "Not possible in this build", "new-route": "New route",
  "new-wording": "New wording", "depends-on": "Depends on the customer", "not-checked": "Not checked", works: "Still works",
};
export const MEANING: Record<Verdict, string> = {
  "wrong-result": "Every step can be carried out, but it ends in the wrong place.",
  "not-possible": "No route in this map reaches the goal.",
  "new-route": "The goal is still there, behind other steps.",
  "new-wording": "Same steps, but a control has a new name.",
  "depends-on": "Works for some customers and not for others.",
  "not-checked": "The search met its limit, or a replay would prove nothing.",
  works: "Ends where it promised.",
};
const ORDER = Object.keys(NAMES) as Verdict[];

/** The tour tells a story from its beginning, so it needs data that nobody has changed. */
export const atStart = (o: Overview, first: string) => o.current === first && o.approved_repairs === 0 && o.waiting.length === 0;

export const groups = (rows: Row[]) =>
  ORDER.map((verdict) => ({ verdict, rows: rows.filter((r) => r.verdict === verdict) })).filter((g) => g.rows.length);

export const shortBuild = (build: string) => build.replace(/\.0$/, "");
export const plain = (text: string) => text.replaceAll("_", " ");

export function headline(r: Report): string {
  const s = r.summary;
  const end = s.wrong === 1 ? "1 ends" : `${s.wrong} end`;
  return `${s.answers} answers carried out in ${Math.max(1, Math.round(r.elapsed_ms))} ms. ${end} in the wrong place. ` +
    `Comparing the words alone would have passed ${s.wrong_passed_by_words} of ${s.wrong}` +
    (s.need_attention > s.wrong
      ? `, and ${s.need_attention_passed_by_words} of all ${s.need_attention} that need attention.` : ".");
}

/** The customer to show first: the one for whom the answer does worst. */
export function worstRun(runs: Run[]): number {
  let best = 0;
  runs.forEach((r, i) => { if (ORDER.indexOf(r.verdict) < ORDER.indexOf(runs[best].verdict)) best = i; });
  return best;
}

/** One entry for each customer that the verdict tells apart. */
export function customers(d: Pick<Detail, "depends_on" | "runs">): { label: string; index: number }[] {
  const seen = new Map<string, number>();
  d.runs.forEach((r, i) => {
    const label = d.depends_on.map((f) => `${f}: ${r.facts[f]}`).join(", ");
    if (!seen.has(label)) seen.set(label, i);
  });
  return [...seen].map(([label, index]) => ({ label, index }));
}

export const wanted = (r: Run) => plain(r.wanted);

/** Splits "Tap **Pause**." into words and control names. */
export const pieces = (text: string) => text.split("**").map((t, i) => ({ text: t, bold: i % 2 === 1 })).filter((p) => p.text);
