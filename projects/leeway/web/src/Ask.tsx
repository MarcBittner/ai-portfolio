import { useState } from "react";
import { post } from "./api";
import { dec, num, pct, type Proposal, type Score, type TypeData, VERDICT } from "./model";
import { Cases, useData } from "./parts";

type Answer = {
  thread: string;
  proposal: Proposal;
  source: { live: boolean; model: string; date?: string; reason?: string; expert_answer?: string; input_tokens?: number; output_tokens?: number };
  replay: { before: Score; after: Score; matched_by: "labels" | "phrases"; label_question: string | null; label_answer: string; halves_coverage: boolean; lost_right: number; avoided_wrong: number; flip_count: number; flips: { id: string; from: string; to: string; expert_approved: boolean; facts: string }[] };
};

const EFFECT = { require: "Approve alone only when the answer is yes", exclude: "Never approve alone when the answer is yes", also_allow: "May also approve alone when the answer is yes" };

const EXAMPLES: Record<string, string> = {
  "Pharmacy / Weight Control": "We approve when the record shows a real attempt at diet and exercise that did not work. A short attempt, or none, is not enough.",
  "Pain Management / Viscosupp Injection": "We look for a failed trial of conservative treatment such as physical therapy, NSAIDs or a steroid injection.",
};

export default function Ask({ slug, t }: { slug: string; t: TypeData }) {
  const [pair, setPair] = useState(0);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [out, setOut] = useState<Answer | null>(null);
  const [decided, setDecided] = useState("");
  const budget = useData<{ used_today: number; per_day: number; per_visitor_hour: number; model: string; configured: boolean }>("/api/budget").data;
  const p = t.pairs[pair];
  const example = EXAMPLES[t.type];

  const send = () => {
    setBusy(true);
    setError("");
    setOut(null);
    setDecided("");
    post<Answer>(`/api/ask/${slug}`, { type: t.type, answer: text, pair })
      .then(setOut)
      .catch((e: Error) => setError(e.message))
      .finally(() => setBusy(false));
  };
  const decide = (accept: boolean) =>
    post<{ decision: string }>("/api/decide", { thread: out!.thread, accept })
      .then((r) => setDecided(r.decision))
      .catch((e: Error) => setError(e.message));

  return (
    <section className="panel" data-tour="ask">
      <h2>Ask the expert</h2>
      <p>Two earlier cases that read almost the same and were decided differently. What was the difference? Your answer becomes a rule condition, is replayed on later cases, and then waits for your approval.</p>
      <div className="tabs" role="tablist">
        {t.pairs.map((x, i) => (
          <button key={x.denied_case.id} role="tab" aria-selected={i === pair} onClick={() => { setPair(i); setOut(null); }}>
            Pair {i + 1} · {pct(x.similarity)} alike
          </button>
        ))}
      </div>
      <div className="pair">
        <Cases cases={[p.approved_case]} empty="" />
        <Cases cases={[p.denied_case]} empty="" />
      </div>
      <label className="block">
        The difference, in your own words
        <textarea value={text} maxLength={500} rows={3} onChange={(e) => setText(e.target.value)} placeholder="For example: the second one has no record of trying anything else first." />
      </label>
      <div className="actions">
        {example && <button onClick={() => setText(example)}>Use an example answer</button>}
        <button className="primary" disabled={busy || text.trim().length < 10} onClick={send}>
          {busy ? "Asking the model…" : "Propose a condition and replay it"}
        </button>
      </div>
      {budget && (
        <p className="muted">
          One live call to {budget.model}. {budget.used_today} of {budget.per_day} used today; {budget.per_visitor_hour} an hour per visitor. {budget.configured ? "" : "No model key on this server, so only stored answers work."}
        </p>
      )}
      {error && <p className="error">{error}</p>}
      {out && (
        <div className="proposal" role="status">
          <p className={out.source.live ? "source live" : "source stored"}>
            {out.source.live
              ? `Live answer from ${out.source.model} (${num(out.source.input_tokens ?? 0)} tokens in, ${num(out.source.output_tokens ?? 0)} out).`
              : `Stored answer from ${out.source.date}, not live: ${out.source.reason}. It was given to this explanation: “${out.source.expert_answer}”`}
          </p>
          <h3>{out.replay.label_question ?? out.proposal.question}</h3>
          <p>
            {EFFECT[out.proposal.effect].replace("is yes", `is ${out.replay.matched_by === "labels" ? out.replay.label_answer : "yes"}`)}.
          </p>
          <p className="muted">
            {out.replay.matched_by === "labels"
              ? "Every later case is already answered on this question, so the replay uses those answers."
              : `No answered question fits, so this replay matches phrases, which is rough: ${out.proposal.phrases.map((x) => `“${x}”`).join(", ")}. A rollout would have each case read and labelled first.`}
          </p>
          <div className="scroll">
            <table className="narrow">
              <thead>
                <tr>
                  <th>On later cases</th>
                  <th className="r">Approved alone</th>
                  <th className="r">Wrong</th>
                  <th className="r">Floor</th>
                  <th>Verdict</th>
                </tr>
              </thead>
              <tbody>
                {(["before", "after"] as const).map((k) => {
                  const s = out.replay[k];
                  return (
                    <tr key={k}>
                      <td>{k === "before" ? "Rule today" : "With your condition"}</td>
                      <td className="r">{num(s.covered)}</td>
                      <td className="r">{num(s.covered - s.right)}</td>
                      <td className="r">{s.covered ? dec(s.floor) : "n/a"}</td>
                      <td>{VERDICT[s.verdict].word}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {out.replay.matched_by === "phrases" && out.replay.after.covered === 0 && out.replay.before.covered > 0 && (
            <p>No case the rule approved uses these words, so this says nothing about the condition itself. The question has to be labelled on each case first.</p>
          )}
          {out.replay.halves_coverage && (
            <p className="warn">
              This condition throws away {num(out.replay.lost_right)} approvals to avoid {num(out.replay.avoided_wrong)} {out.replay.avoided_wrong === 1 ? "error" : "errors"}.
            </p>
          )}
          <details>
            <summary>{num(out.replay.flip_count)} cases change side</summary>
            <ul className="cases">
              {out.replay.flips.map((f) => (
                <li key={f.id}>
                  <div className="case-head">
                    <code>{f.id}</code>
                    <span>{f.from} → {f.to}</span>
                    <span className={f.expert_approved ? "yes" : "no"}>Expert {f.expert_approved ? "approved" : "denied"}</span>
                  </div>
                  <p>{f.facts}</p>
                </li>
              ))}
            </ul>
          </details>
          {decided ? (
            <p>
              <strong>{decided === "accept" ? "Accepted for your browser only, marked “needs fresh cases”." : "Rejected. Nothing changed."}</strong>{" "}
              {decided === "accept" && <a href="/api/session/rules.yaml">Download your rule file</a>}
            </p>
          ) : (
            <div className="actions">
              <span>The run is paused until you decide.</span>
              <button className={out.replay.halves_coverage ? "" : "primary"} onClick={() => decide(true)}>Accept the condition</button>
              <button className={out.replay.halves_coverage ? "primary" : ""} onClick={() => decide(false)}>Reject</button>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
