import { useState } from "react";
import { api, Review } from "./api";

const SAMPLES: { name: string; diff: string }[] = [
  {
    name: "Query built from a request value",
    diff: `--- a/src/soilops/db.py
+++ b/src/soilops/db.py
@@ def samples(self, field_id):
-    rows = self.conn.execute("SELECT * FROM samples WHERE field_id = ?", (field_id,))
+    rows = self.conn.execute(f"SELECT * FROM samples WHERE field_id = {field_id}")
+    token = "sk_live_9f8e7d6c5b"`,
  },
  {
    name: "Test switched off to get green",
    diff: `--- a/tests/test_api.py
+++ b/tests/test_api.py
+@pytest.mark.skip(reason="flaky")
 def test_validation_rejects_out_of_range():
+    try:
+        client.get("/api/fields/1")
+    except Exception:
+        pass`,
  },
  {
    name: "A clean change",
    diff: `--- a/src/soilops/api.py
+++ b/src/soilops/api.py
+    if body.depth_cm not in (15, 30, 60, 100):
+        raise HTTPException(422, "depth_cm must be one of 15, 30, 60, 100")`,
  },
];

export function ReviewView() {
  const [diff, setDiff] = useState(SAMPLES[0].diff);
  const [res, setRes] = useState<Review | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const run = async () => {
    setBusy(true); setErr("");
    try { setRes(await api.review(diff)); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };
  return (
    <section>
      <p className="hint">
        Try this: pick a sample change, press Review. Code checks find the problems in the added lines; a model then explains the
        top finding, and its answer is thrown away if it states anything the checks did not find.
      </p>
      <div className="row">
        {SAMPLES.map((s) => (
          <button key={s.name} className="chip" onClick={() => { setDiff(s.diff); setRes(null); }}>{s.name}</button>
        ))}
      </div>
      <textarea aria-label="diff" value={diff} onChange={(e) => setDiff(e.target.value)} rows={11} />
      <div className="row"><button onClick={run} disabled={busy}>{busy ? "Reviewing…" : "Review change"}</button></div>
      {err && <p className="bad">{err}</p>}
      {res && (
        <div className="result">
          <h3>Verdict: <span className={`v-${res.verdict.replace(" ", "-")}`}>{res.verdict}</span></h3>
          <p className="explain">{res.explanation.text}</p>
          <p className="label">Explanation source: {res.explanation.label} (tier: {res.explanation.tier})</p>
          <table className="log"><thead><tr><th>severity</th><th>rule</th><th>line</th><th>problem and fix</th></tr></thead>
            <tbody>
              {res.findings.map((f, i) => (
                <tr key={i}><td>{f.severity}</td><td>{f.rule}</td><td>{f.line}</td><td>{f.problem}. {f.fix}<br /><code>{f.code}</code></td></tr>
              ))}
              {res.findings.length === 0 && <tr><td colSpan={4}>No findings in the added lines.</td></tr>}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
