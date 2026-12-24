import { Text } from "./Replay";
import type { Exchange, Overview } from "./types";

const STATUS = {
  steps: "Verified steps", question: "One question first", no_verified_answer: "No verified answer for this build",
  handed_to_person: "Handed to a person",
};
export interface AskForm { question: string; build: string; facts: Record<string, string> }

export function Ask({ overview: o, form, setForm, exchange: x, send, busy }: {
  overview: Overview; form: AskForm; setForm: (f: AskForm) => void; exchange: Exchange | null; busy: boolean;
  send: (f: AskForm, conversation?: string) => void;
}) {
  const r = x?.reply;
  const q = r?.question;
  return (
    <div className="two">
      <section className="card">
        <h2>Ask as an assistant</h2>
        <p className="muted">This calls the same MCP tool that an outside AI assistant calls.</p>
        <form onSubmit={(e) => { e.preventDefault(); send(form); }}>
          <label>Customer's question
            <input value={form.question} maxLength={300} required
              onChange={(e) => setForm({ ...form, question: e.target.value })} /></label>
          <label>App build
            <select value={form.build} onChange={(e) => setForm({ ...form, build: e.target.value })}>
              {o.builds.map((b) => <option key={b.build}>{b.build}</option>)}
            </select></label>
          {Object.entries(o.facts).map(([key, f]) => (
            <label key={key}>Customer's {f.label}
              <select value={form.facts[key] ?? ""} onChange={(e) => {
                const { [key]: _, ...rest } = form.facts;
                setForm({ ...form, facts: e.target.value ? { ...rest, [key]: e.target.value } : rest });
              }}>
                <option value="">not given</option>
                {f.values.map((v) => <option key={v}>{v}</option>)}
              </select></label>
          ))}
          <button disabled={busy}>Send</button>
        </form>
      </section>

      <section className="card" id="reply" aria-live="polite">
        {!r && <p className="muted">The reply appears here.</p>}
        {r && (
          <>
            <h2 className={`status s-${r.status}`}>{STATUS[r.status]}</h2>
            {r.status !== "steps" && <p>{r.message.replace(/^(No verified answer for this build|Handed to a person)\. /, "")}</p>}
            {q && [...q.choices, { value: "unknown", label: q.fact === "topic" ? "None of these" : "Customer does not know" }]
              .map((c) => (
                <button key={c.value} className="quiet choice" disabled={busy} onClick={() =>
                  send({ ...form, facts: { ...form.facts, [q.fact]: c.value } }, r.conversation_id ?? undefined)}>
                  {c.label}</button>))}
            {r.evidence && (
              <>
                <h3>{r.title}</h3>
                <ol>{r.steps.map((s) => <li key={s}><Text text={s} /></li>)}</ol>
                <dl>
                  <dt>Answer</dt><dd>{r.evidence.answer}, version {r.evidence.version}</dd>
                  <dt>Replayed on</dt><dd>build {r.evidence.build}, map {r.evidence.map_hash}</dd>
                  <dt>Replayed at</dt><dd>{new Date(r.evidence.replayed_at).toLocaleString()}</dd>
                  <dt>Approved by</dt><dd>{r.evidence.approved_by}, on build {r.evidence.approved_for}</dd>
                  <dt>Wording</dt><dd>{r.evidence.wording}</dd>
                  <dt>Found by</dt><dd>{r.picked_by}</dd>
                </dl>
              </>
            )}
            <details>
              <summary>The same request as an MCP call, with its raw result</summary>
              <pre>{JSON.stringify(x.request, null, 2)}</pre>
              <pre>{JSON.stringify(x.result, null, 2)}</pre>
            </details>
          </>
        )}
      </section>

      <section className="card wide">
        <h2>Gaps</h2>
        <p className="muted">Questions that got no steps. A person can write or approve the missing answer.</p>
        {o.gaps.length === 0 ? <p>None yet.</p> : (
          <div className="scroll"><table>
            <thead><tr><th>Question</th><th>Build</th><th>Why</th></tr></thead>
            <tbody>{o.gaps.map((g) => <tr key={g.id}><td>{g.question}</td><td>{g.build}</td><td>{g.reason}</td></tr>)}</tbody>
          </table></div>
        )}
      </section>
    </div>
  );
}
