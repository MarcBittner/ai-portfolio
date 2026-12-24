import { useEffect, useState } from "react";
import type { Plan } from "./model";
import { pace, type Signal, signals, tooFast } from "./signals";

interface Draft { text: string; source: "model" | "rules" | "none"; note: string }

function Topic({ plan, s }: { plan: Plan; s: Signal }) {
  const name = plan.people.find((p) => p.id === s.person)!.name;
  const [draft, setDraft] = useState<Draft | null>(null);
  const [busy, setBusy] = useState(false);
  const sent = JSON.stringify({ name, kind: s.kind, values: s.values });
  useEffect(() => setDraft(null), [sent]);
  const write = async () => {
    setBusy(true);
    try {
      const r = await fetch("/api/opener", { method: "POST", headers: { "content-type": "application/json" }, body: sent, signal: AbortSignal.timeout(30_000) });
      if (r.ok) setDraft(await r.json());
      else setDraft({ text: "", source: "none", note: r.status === 422 ? "This name cannot be used for a draft. The question above still works." : "The server refused. The question above still works." });
    } catch {
      setDraft({ text: "", source: "none", note: "The server did not answer. The question above still works." });
    }
    setBusy(false);
  };
  return (
    <li>
      <h3>{name}</h3>
      <p>{s.fact}</p>
      <p className="quiet">{s.other}</p>
      <p><b>Ask:</b> {s.ask}</p>
      <button onClick={write} disabled={busy}>{busy ? "Writing…" : "Draft an opener"}</button>
      {draft && <div className="draft" role="status">{draft.text && <p>{draft.text}</p>}<small>{draft.note}</small></div>}
    </li>
  );
}

export function OneOnOnes({ plan }: { plan: Plan }) {
  const found = signals(plan);
  const name = (id: string) => plan.people.find((p) => p.id === id)?.name ?? id;
  return (
    <>
      {found.length ? <ul className="topics">{found.map((s) => <Topic key={s.person + s.kind} plan={plan} s={s} />)}</ul>
        : <p>Nothing in the numbers asks for a talk. {plan.reviews.length ? "" : "Paste last week's reviews below to look there too."}</p>}
      {plan.reviews.length > 0 && (
        <details>
          <summary>Last week's {plan.reviews.length} reviews behind this</summary>
          <div className="scroll">
            <table>
              <thead><tr><th>Reviewer</th><th>Change</th><th>Area</th><th>Risk</th><th>Lines</th><th>Minutes</th><th>Lines an hour</th><th>Agreed pace</th><th>Bug got through</th></tr></thead>
              <tbody>{plan.reviews.map((r) => (
                <tr key={r.id} className={tooFast(r, plan.bar) ? "hot" : ""}>
                  <td>{name(r.reviewer)}</td><td>#{r.change}</td><td>{r.area}</td><td>{r.risk}</td><td>{r.lines}</td><td>{r.minutes}</td>
                  <td>{pace(r)}</td><td>{plan.bar[r.risk]}</td><td>{r.escaped ? "yes" : "no"}</td>
                </tr>))}</tbody>
            </table>
          </div>
        </details>
      )}
    </>
  );
}
