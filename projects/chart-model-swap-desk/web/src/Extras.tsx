import { useEffect, useState } from "react";
import { call } from "./api";
import type { Desk, Review } from "./types";
import { type Commit, Copy } from "./ui";

export function ReleaseNote({ review }: { review: Review }) {
  const routes = JSON.stringify({ routes: review.routes }, null, 2);
  const lines = review.test_set ? review.test_set.split("\n").length : 0;
  return (
    <>
      <h1>Release note</h1>
      <p className="lead">For clinical leads, product and whoever deploys. It follows the verdicts as they stand.</p>
      <section className="card"><h2>In words</h2><div className="memo">{review.memo}</div><Copy text={review.memo} label="Copy the note" /></section>
      <section className="card"><h2>Which model answers which question</h2><div className="memo">{routes}</div><Copy text={routes} label="Copy the routes" /></section>
      <section className="card"><h2>New test cases <small>{lines}</small></h2>
        <p className="muted">Each chart a clinician judged becomes a test for the next model, one JSON line each.</p>
        {lines > 0 ? <><div className="memo scroll tests">{review.test_set}</div><Copy text={review.test_set} label="Copy the test cases" /></> : <p>None yet. Read a chart first.</p>}</section>
    </>
  );
}

export function Own({ busy, commit }: { busy: boolean; commit: Commit }) {
  const [text, setText] = useState("");
  const [problem, setProblem] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    call<{ table: string }>("/api/example").then((e) => { if (live) setText((old) => old || e.table); }, (e: Error) => { if (live) setProblem(e.message); });
    return () => { live = false; };
  }, []);
  return (
    <>
      <h1>Your own answers</h1>
      <p className="lead">Run both models on the same random charts and paste the answers, one line for each chart and question. Lines where both agree count too, so keep them.</p>
      <p className="note">This is a public demo. Do not paste text about real patients. Leave the text column empty and look the chart up in your record.</p>
      <section className="card">
        <p><b>Needed:</b> chart, question, harmful (the answer that hurts when it is wrong), current, candidate. <b>Optional:</b> text, answer. Commas, semicolons and tabs work.</p>
        <label><span>Table</span><textarea rows={11} wrap="off" spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} /></label>
        <label><span>Or open a file</span><input type="file" accept=".csv,.txt,.tsv,text/plain" onChange={async (e) => {
          const f = e.target.files?.[0];
          e.target.value = "";
          if (!f) return;
          if (f.size > 2_500_000) { setProblem(`${f.name} is larger than 2.5 MB.`); return; }
          setProblem(null); setText(await f.text());
        }} /></label>
        {problem && <p className="error" role="alert">{problem}</p>}
        <div className="buttons"><button className="primary" disabled={busy} onClick={async () => {
          const failed = await commit((now) => call<Desk>("/api/from-table", { table: text, settings: now.settings }), "Your answers are on the desk", "#/");
          setProblem(failed);
          if (!failed) location.hash = "#/";
        }}>Compare these answers</button></div>
      </section>
    </>
  );
}
