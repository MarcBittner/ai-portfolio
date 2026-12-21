import type { Kind, EvalView } from "@/lib/engine/types";
import { call, useLoad } from "./api";
import { Loading } from "./ui";

type Scores = EvalView["modes"][string]["overall"];

const prf = (o: Scores) => <><td>{o.precision.toFixed(3)}</td><td>{o.recall.toFixed(3)}</td><td>{o.f1.toFixed(3)}</td><td>{o.tp}/{o.fp}/{o.fn}</td></>;

export function Eval({ kind }: { kind: Kind }) {
  const { data: r, error } = useLoad(() => call<EvalView>(kind, "/api/eval"), [kind]);
  if (!r) return <Loading error={error} />;
  const g = r.grey_zone, l = r.live_proposals;
  return (
    <>
      <div className="card">
        <b>Regression gate:</b> <span className={r.gate_failures.length ? "bad" : "ok"}>{r.gate_failures.length ? `FAIL ${r.gate_failures.join("; ")}` : "pass"}</span>
        <span className="muted"> · floors in gate.{kind}.json · same numbers on every run (offline, fixed data)</span>
      </div>
      {Object.entries(r.modes).map(([m, row]) => (
        <div className="card" key={m}>
          <b>{m}</b>
          <table>
            <thead><tr><th>pairs</th><th>precision</th><th>recall</th><th>F1</th><th>tp/fp/fn</th></tr></thead>
            <tbody>
              <tr><td><b>overall</b></td>{prf(row.overall)}</tr>
              {Object.entries(row.classes).map(([k, c]) => <tr key={k}><td>{k}</td>{prf(c)}</tr>)}
            </tbody>
          </table>
        </div>
      ))}
      <div className="card">
        <b>Grey zone triage (rule-based proposer)</b>
        <p>{g.pairs} pairs · {g.proposer_committed} committed, {g.proposer_correct} correct · {g.left_for_human} left to a person</p>
        <b>Live AI proposals this session</b>
        <p>{l.asked ? `${l.asked} asked · ${l.committed} committed, ${l.correct} correct vs key · ${l.unsure} unsure · answered by: ${l.tiers.join(", ")}` : "none yet — use Ask AI in the review queue"}</p>
      </div>
    </>
  );
}
