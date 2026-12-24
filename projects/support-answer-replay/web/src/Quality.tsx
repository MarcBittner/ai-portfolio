import { useState } from "react";
import { call } from "./api";
import type { Counts, Evaluation } from "./types";

const line = (c: Counts) =>
  `${c.wrong} wrong, ${c.declined} declined, ${c["asked first"]} asked first, ${c.right} right`;

export function Quality() {
  const [e, setE] = useState<Evaluation | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const run = async () => {
    setBusy(true); setError("");
    try { setE(await call<Evaluation>("/api/evaluation")); } catch (x) { setError((x as Error).message); }
    setBusy(false);
  };
  return (
    <section className="card">
      <h2>How often does it give the right answer?</h2>
      <p>Invented customer questions with a known right answer go through the same search, without a model, on a fresh copy of the library. Some ask
        about things the library does not cover, where the right reply is no answer. The search was adjusted on the first half
        only, so the second half is the fair measure.</p>
      <button onClick={run} disabled={busy}>{busy ? "Asking" : "Ask the test questions now"}</button>
      {error && <p role="alert">{error}</p>}
      {e && (
        <>
          <p className="headline">{e.test.questions} questions it was not adjusted on: {line(e.test)}.</p>
          <p>Not covered by the library: {e.test.not_covered}, of which {e.test.not_covered_declined} got no answer, as they
            should. The {e.tune.questions} questions used to adjust it: {line(e.tune)}. All asked in {e.elapsed_s} seconds.</p>
          <div className="scroll"><table>
            <thead><tr><th>Result</th><th>Question</th><th>Build</th><th>Expected</th><th>Got</th><th>Half</th></tr></thead>
            <tbody>{e.rows.map((r) => <tr key={r.id} className={r.result === "wrong" ? "wrong" : ""}><td>{r.result}</td>
              <td>{r.question}</td><td>{r.build}</td><td>{r.expected}</td><td>{r.got}</td>
              <td>{r.part === "test" ? "fair" : "adjusted on"}</td></tr>)}</tbody>
          </table></div>
        </>
      )}
    </section>
  );
}
