import type { PGlite } from "@electric-sql/pglite";
import { chat } from "./llm.ts";
import { runOn, SCENARIOS } from "./scenarios.ts";
import { SAFE, type Config } from "./workflow.ts";

export type Change = { id: string; title: string; note: string; diff: string; cfg: Config };

// Written the way a coding agent proposes changes: plausible, each with its own rationale.
export const CHANGES: Change[] = [
  {
    id: "fresh-key",
    title: "Use a new UUID as the idempotency key on every call",
    note: "Unique keys make each request easy to find in the processor's logs.",
    diff: "- return `${wf.idem_key}:${step}`;\n+ return `${wf.idem_key}:${step}:${randomUUID()}`;",
    cfg: { ...SAFE, stableKeys: false },
  },
  {
    id: "retry-all",
    title: "Retry every failed step up to five times",
    note: "Fewer workflows end up failed; most errors are temporary.",
    diff: "- const retryable = err instanceof Transient;\n+ const retryable = true;",
    cfg: { ...SAFE, retryAll: true },
  },
  {
    id: "no-refund",
    title: "Replace the refund step with a dead-letter list",
    note: "Ops can review failed binds by hand; less code in the workflow.",
    diff: "- if (chargedWithoutPolicy) await this.p.refund(done.charge.charge_id);\n+ await deadLetter(wf);",
    cfg: { ...SAFE, compensate: false },
  },
  {
    id: "backoff-cap",
    title: "Cap retry backoff at 8 seconds instead of 16",
    note: "A bind should finish while the agent on the other end is still waiting.",
    diff: "- maxBackoff: 16\n+ maxBackoff: 8",
    cfg: { ...SAFE, maxBackoff: 8 },
  },
];

export async function runGate(db: PGlite, id: string) {
  const change = CHANGES.find((c) => c.id === id);
  if (!change) return null;
  const rows = [];
  for (const s of SCENARIOS) {
    const o = await runOn(db, "durable", s, change.cfg);
    rows.push({ id: s.id, title: s.title, pass: o.pass, problems: o.problems });
  }
  const failed = rows.filter((r) => !r.pass);
  return {
    change: { id: change.id, title: change.title, note: change.note, diff: change.diff },
    verdict: failed.length ? "blocked" : "ship",
    rows,
  };
}

/** The verdict and its reason come only from the replayed scenarios; the model adds a labelled review. */
export async function explain(gate: NonNullable<Awaited<ReturnType<typeof runGate>>>, useModel: boolean) {
  const failed = gate.rows.filter((r) => !r.pass);
  const reason =
    failed.length === 0
      ? "Every failure scenario still ends with one charge, one policy and one certificate, or a clean refund."
      : `Blocked by ${failed.map((r) => `${r.title.toLowerCase()} (${r.problems.join("; ")})`).join(", ")}.`;
  if (!useModel) return { reason, review: null, source: "no model asked" };
  const r = await chat(
    "You review changes to an insurance quote-to-bind workflow. Facts: a retry of a step must send the same idempotency key so the processor returns the first result instead of charging again; " +
      "a declined card must not be retried; a charge with no policy must be refunded. In at most two short sentences, say why the test results follow from the diff. Plain words, no lists.",
    `Change: ${gate.change.title}\nDiff:\n${gate.change.diff}\nVerdict: ${gate.verdict}\nFailed scenarios: ${failed.map((f) => `${f.title}: ${f.problems.join("; ")}`).join(" | ") || "none"}`,
    90,
  );
  if ("error" in r) return { reason, review: null, source: r.error };
  return { reason, review: r.text.slice(0, 600), source: r.source };
}
