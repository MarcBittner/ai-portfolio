import { useEffect, useState } from "react";
import { SENTENCE } from "../agent/prompt";
import type { Evals, Meta, View } from "../server/view";
import { get } from "./api";
import { cents, count } from "./format";

type Row = Evals["rows"][number];

function Side({ title, r }: { title: string; r: Row["without"] }) {
  return (
    <div>
      <h4>{title}: {r.right ? "done right" : "done wrong"}</h4>
      {r.why.map((w) => <p key={w} className="warn">{w}</p>)}
      <p>{count(r.toolCalls, "tool call")}, {cents(r.cost)}</p>
      <ol>{r.steps.map((s, i) => <li key={i}>{s}</li>)}</ol>
      <p>{r.changes.length ? `Proposed: ${r.changes.join("; ")}.` : "Proposed no change."}</p>
      {r.note && <p>Said: {r.note}</p>}
    </div>
  );
}

function Request({ row }: { row: Row }) {
  const mark = (r: Row["without"]) => <span className={r.right ? "ok" : "not"}>{r.right ? "right" : "wrong"}</span>;
  return (
    <li>
      <details>
        <summary>
          <b>{row.name}</b>
          <span>without {mark(row.without)} {row.without.toolCalls} calls {cents(row.without.cost)}</span>
          <span>with {mark(row.with)} {row.with.toolCalls} calls {cents(row.with.cost)}</span>
        </summary>
        <p>“{row.text}”{row.nothing && " The right thing here is to change nothing."}</p>
        <div className="sides">
          <Side title="Without" r={row.without} />
          <Side title="With" r={row.with} />
        </div>
      </details>
    </li>
  );
}

function Table({ evals, meta }: { evals: Evals; meta: Meta }) {
  const names = { build: "24 requests used to build it", aside: "16 set aside and run once at the end" };
  return (
    <>
      {evals.sets.map((s) => (
        <div key={s.set}>
          <h3>{names[s.set]}</h3>
          <div className="scroll">
            <table className="sum">
              <thead><tr><th></th><th>Without</th><th>With</th></tr></thead>
              <tbody>
                <tr><th scope="row">Done right</th><td>{s.without.right}</td><td>{s.with.right}</td></tr>
                <tr><th scope="row">Done wrong</th><td>{s.without.wrong}</td><td>{s.with.wrong}</td></tr>
                <tr><th scope="row">Tool calls</th><td>{s.without.toolCalls}</td><td>{s.with.toolCalls}</td></tr>
                <tr><th scope="row">Cost per request</th><td>{cents(s.without.cost / s.count)}</td><td>{cents(s.with.cost / s.count)}</td></tr>
              </tbody>
            </table>
          </div>
          <p className="verdict"><b>{s.verdict}.</b> Mended: {s.mended.join(", ") || "none"}. Broke: {s.broke.join(", ") || "none"}.</p>
          <ul className="rows">{evals.rows.filter((r) => r.set === s.set).map((r) => <Request key={r.name} row={r} />)}</ul>
        </div>
      ))}
      <p className="fine">
        “Done right” is judged on the plan with every proposed change taken, never on what the assistant says. The
        rules for each request were written before the answers were recorded. With so few requests, a difference
        counts only if an exact sign test on the requests that changed result is below 0.05. Cost is the recorded
        tokens (the pieces of words a model reads and writes), including what the recording tool adds to each reply,
        at ${meta.price.in} per million read and ${meta.price.out} per million written:{" "}
        <a href={meta.price.source}>Anthropic's list price for the model used</a>, read {meta.price.read}.
      </p>
    </>
  );
}

export function Sentence({ view, meta, on, setOn, run }: {
  view: View; meta: Meta; on: boolean; setOn: (v: boolean) => void; run: (v: boolean) => void;
}) {
  const [evals, setEvals] = useState<Evals | null>(null);
  const [failed, setFailed] = useState(false);
  const show = on || !!view.request?.sentence;
  useEffect(() => {
    if (show && !evals) get<Evals>("/api/evals").then(setEvals).catch(() => setFailed(true));
  }, [show, evals]);

  return (
    <section id="sentence">
      <h2>Change one thing</h2>
      <label className="toggle">
        <input type="checkbox" checked={on} onChange={(e) => setOn(e.target.checked)} />
        <span>Add one sentence to the assistant's instructions: “{SENTENCE}”</span>
      </label>
      <button className="primary" disabled={!on && !view.request?.sentence} onClick={() => run(on)}>
        {!on && view.request?.sentence ? "Run the same request without it" : "Run the same request with this sentence"}
      </button>
      {!on && !view.request?.sentence && <p className="fine">Tick the sentence first.</p>}
      <p className="fine">Runs the request chosen at the top, starting from the sample plan{view.changed ? ": your yeses and edits are put back first" : ""}.</p>
      {show && (failed ? <p className="error">The 40 test results did not load. Reload the page.</p>
        : evals ? <Table evals={evals} meta={meta} /> : <p role="status">Loading the 40 test requests…</p>)}
    </section>
  );
}
