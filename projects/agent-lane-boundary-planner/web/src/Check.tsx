import { useState } from "react";
import type { Graph } from "./core/graph";
import { judge } from "./core/graph";
import { pathsIn } from "./core/handover";
import type { Policy, Reason } from "./core/types";

type Risk = { kind: string; path: string; line: string; why: string };
type Read = { risks: Risk[]; read_by: string | null; dropped: number; note: string };

export const SAMPLE_DIFF = `diff --git a/packages/inspections/src/schedule.ts b/packages/inspections/src/schedule.ts
--- a/packages/inspections/src/schedule.ts
+++ b/packages/inspections/src/schedule.ts
@@ -41,3 +41,3 @@ export function schedule(visit: Visit) {
-  const next = nextFreeDay(visit.day, crew);
+  const next = addDays(visit.day, 1);
   return { ...visit, day: next };
diff --git a/packages/inspections/src/schedule.test.ts b/packages/inspections/src/schedule.test.ts
--- a/packages/inspections/src/schedule.test.ts
+++ b/packages/inspections/src/schedule.test.ts
@@ -12,5 +12,4 @@ test("moves a visit when the crew is late", () => {
   const v = schedule(late);
   expect(v.day).toBe("2026-03-10");
-  expect(crewLoad(v.day)).toBeLessThan(5);
 });
`;

export function Check({ graph, after, policy }: { graph: Graph; after: Graph; policy: Policy }) {
  const [text, setText] = useState(SAMPLE_DIFF);
  const [out, setOut] = useState<{ files: string[]; today: Reason[]; then: Reason[]; read: Read | null; error: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const run = async () => {
    const files = pathsIn(text);
    if (!files.length) return setOut({ files, today: [], then: [], read: null, error: "Paste a diff or a list of file paths first." });
    // A test file the snapshot does not list reaches nobody else, so it does not widen the change.
    const known = files.filter((f) => graph.files.has(f) || !/\.(test|spec)\./.test(f));
    const change = { id: "", title: "", files: known.length ? known : files };
    const base = { files, today: judge(graph, change, policy).reasons, then: judge(after, change, policy).reasons };
    if (!/^(diff --git|@@)/m.test(text)) return setOut({ ...base, read: null, error: "" });
    setBusy(true);
    let read: Read | null = null, error = "";
    try {
      const r = await fetch("/api/diff-risk", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ diff: text }), signal: AbortSignal.timeout(40_000) });
      const d = await r.json();
      if (r.ok) read = d; else error = d.detail ?? "The diff could not be read.";
    } catch { error = "The server did not answer, so the diff's lines were not read. Do not merge on this result."; }
    setBusy(false);
    setOut({ ...base, read, error });
  };
  const free = out && !out.error && !out.today.length && !out.read?.risks.length;

  return (
    <section className="wide" aria-labelledby="h-check">
      <h2 id="h-check">6. Check one change</h2>
      <p>Paste a diff, or the output of <code>git diff --name-only</code>. The graph decides from the files. The lines of a diff are then read for weakened checks.</p>
      <label htmlFor="diff">Diff or file paths</label>
      <textarea id="diff" className="mono" rows={12} value={text} onChange={(e) => setText(e.target.value)} />
      <button disabled={busy} onClick={() => void run()}>{busy ? "Reading the diff…" : "Check this change"}</button>
      <div role="status" className="result">
        {out && (
          <>
            {out.error && <p className="error">{out.error}</p>}
            {out.files.length > 0 && !out.error && <p className="big">{free ? "An agent may merge this when its tests pass" : "A person has to review this"}</p>}
            {out.files.length > 0 && (
              <ul>
                {out.today.length ? out.today.map((r) => <li key={r.kind}><b>Files today:</b> {r.text}{!out.then.some((x) => x.kind === r.kind) && " (gone after your selected refactors)"}</li>) : <li><b>Files:</b> one owner, tests in place, inside both limits</li>}
                {out.then.filter((r) => !out.today.some((x) => x.kind === r.kind)).map((r) => <li key={r.kind}><b>After your selected refactors:</b> {r.text}</li>)}
                {out.read?.risks.map((r, i) => <li key={i}><b>{r.kind}</b> in {r.path}: <code>{r.line}</code> {r.why}</li>)}
                {out.read && !out.read.risks.length && <li><b>Lines:</b> no weakened check found</li>}
              </ul>
            )}
            {out.read && <p className="small">{out.read.read_by ? `Read by fixed rules and by ${out.read.read_by}. A model remark must quote a changed line${out.read.dropped ? `; ${out.read.dropped} did not and ${out.read.dropped === 1 ? "was" : "were"} dropped` : ""}. The model cannot clear a change.` : out.read.note}</p>}
          </>
        )}
      </div>
    </section>
  );
}
