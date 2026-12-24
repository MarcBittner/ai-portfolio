import { useState } from "react";
import * as api from "./api";
import type { Answers, Build, Case, Memo, ReaderKind, ReadAnswer } from "./types";
import { day } from "./view";

const EXAMPLE = `UNCLASSIFIED
Subject: Printer lease renewal

1. State which printers should stay under lease. Respond within 15 working days.
2. OPR: Network Services Branch
OCR: Budget Execution Branch`;

export default function OwnMemo({ build, cases, reader, onAdd }:
  { build: Build; cases: Case[]; reader: ReaderKind; onAdd: (c: Case) => void }) {
  const [title, setTitle] = useState("Printer lease renewal");
  const [dated, setDated] = useState("2027-01-11");
  const [text, setText] = useState(EXAMPLE);
  const [said, setSaid] = useState<{ memo: Memo; steps: Answers; by: string } | null>(null);
  const [read, setRead] = useState<ReadAnswer | null>(null);
  const [coords, setCoords] = useState("");
  const [due, setDue] = useState("");
  const [lead, setLead] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const full = cases.length >= 30;

  const guard = async (work: () => Promise<void>) => {
    setBusy(true);
    setError("");
    try { await work(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };
  const go = () => guard(async () => {
    const taken = cases.map((c) => Number(/^MY-(\d+)$/.exec(c.id)?.[1] ?? 0));
    const memo = { id: `MY-${Math.max(0, ...taken) + 1}`, title, dated, memo: text };
    const out = await api.preview(build, memo, reader);
    const why = out.reads?.why[memo.id];
    setSaid({ memo, steps: out.steps, by: out.reads?.model ? "the live model" : `the rule-based reader${why ? ` (${why})` : ""}` });
    setRead(out.steps.read);
    setCoords(out.steps.read.coords.join("; "));
    setDue("");
    setLead("");
  });
  const add = () => guard(async () => {
    if (!said || !read) return;
    const names = coords.split(";").map((c) => c.trim()).filter(Boolean);
    onAdd(await api.confirm(build, said.memo, { ...read, coords: names }, due || null, lead || null));
  });

  return <div className="own">
    <p className="hint">Paste a memo, let the draft run on it, and correct what is wrong. It then becomes a test memo that every
      later build must pass. Do not paste real CUI or personal data.</p>
    <div className="fields">
      <label>Subject<input value={title} maxLength={120} onChange={(e) => setTitle(e.target.value)} /></label>
      <label>Date of the memo<input type="date" value={dated} onChange={(e) => setDated(e.target.value)} /></label>
    </div>
    <label>Memo text<textarea rows={9} maxLength={6000} value={text} onChange={(e) => { setText(e.target.value); setSaid(null); }} /></label>
    <button className="main" disabled={busy || !text.trim() || !title.trim() || !dated} onClick={go}>Run the agent on it</button>
    {error && <p className="error" role="alert">{error}</p>}
    {said && read && <div className="answers">
      <p className="diagnosis">The agent says: {said.steps.gate.decision === "hold" ? "hold for a person" : "release"}, lead {said.steps.route.lead ?? "none"},
        due {day(said.steps.date.due, true)}, internal date {day(said.steps.plan.internal, true)}. Read by {said.by}.</p>
      <h3>Correct what step 1 read</h3>
      <div className="fields">
        <label>Suspense, in the words of the memo
          <input value={read.suspense ?? ""} maxLength={120} onChange={(e) => setRead({ ...read, suspense: e.target.value || null })} /></label>
        <label>Lead office, as written
          <input value={read.lead ?? ""} maxLength={120} onChange={(e) => setRead({ ...read, lead: e.target.value || null })} /></label>
        <label>Coordinating offices, with semicolons between
          <input value={coords} onChange={(e) => setCoords(e.target.value)} /></label>
        <label>Marking
          <select value={read.marking} onChange={(e) => setRead({ ...read, marking: e.target.value })}>
            <option>UNCLASSIFIED</option><option>CUI</option></select></label>
      </div>
      <h3>Then give the right result, if you know it</h3>
      <div className="fields">
        <label>Right due date (empty: trust step 2)<input type="date" value={due} onChange={(e) => setDue(e.target.value)} /></label>
        <label>Right lead office (empty: trust step 3)
          <select value={lead} onChange={(e) => setLead(e.target.value)}>
            <option value="">Trust step 3</option>{build.offices.map((o) => <option key={o.code}>{o.code}</option>)}</select></label>
      </div>
      <button className="main" disabled={busy || full} onClick={add}>Add to test memos</button>
      {full && <p className="hint">The test set holds at most 30 memos.</p>}
    </div>}
  </div>;
}
