import { useState } from "react";
import { call } from "./api";
import type { Check, Reading, Report, Work } from "./types";
import { nextId } from "./view";

interface Props { work: Work; report: Report; busy: boolean; change: (w: Work, what: string) => Promise<boolean> }

export function NewCheck({ work, report, busy, change }: Props) {
  const [text, setText] = useState("Refunds over 100 dollars need a person");
  const [got, setGot] = useState<(Reading & { script: string }) | null>(null);
  const [error, setError] = useState("");
  const [reading, setReading] = useState(false);
  const actions = [...new Set(report.topics.flatMap((t) => t.moves.filter((m) => m.kind === "action").map((m) => m.target)))];
  const [goal, setGoal] = useState({ text: "", action: "person", condition: "", volume: "500" });
  const full = work.checks.length >= 30;

  const read = async () => {
    setReading(true); setError(""); setGot(null);
    try { setGot({ ...(await call<Reading>("/api/read", { script: work.script, text })), script: work.script }); }
    catch (e) { setError((e as Error).message); } finally { setReading(false); }
  };
  const add = async (c: Partial<Check>, letter: string) => {
    const check: Check = { kind: "goal", text: "", action: "", condition: "", input: "", variable: "", steps: 2, volume: 0, ...c,
      id: nextId(work.checks.map((x) => x.id), letter) };
    if (await change({ ...work, checks: [...work.checks, check] }, `Added: ${check.text}.`)) setGot(null);
  };
  return (
    <section className="new">
      <div>
        <h2>Add a rule in the client's words</h2>
        <label>What the client said<input maxLength={200} value={text} onChange={(e) => { setText(e.target.value); setGot(null); }} /></label>
        <button disabled={reading || text.trim().length < 3} onClick={() => void read()}>{reading ? "Reading…" : "Read this rule"}</button>
        <p className="soft">{report.model ? "A language model reads the sentence. Code checks its answer against the script, and word rules take over if it fails."
          : "No language model is connected here, so built-in word rules read the sentence."}</p>
        {error && <p className="error" role="alert">{error}</p>}
        {got && got.script === work.script && <div className="reading"><p>Understood as: <b>{got.says}.</b></p>
          <p className="soft">Read by {got.source === "rules" ? "built-in word rules, no model" : `a language model (${got.source})`}. {got.dropped}</p>
          <button className="go" disabled={busy || full} onClick={() => void add(got.check, "R")}>Add this rule</button></div>}
      </div>
      <div>
        <h2>Add something customers must be able to do</h2>
        <label>Request<input maxLength={200} placeholder="Track a parcel" value={goal.text} onChange={(e) => setGoal({ ...goal, text: e.target.value })} /></label>
        <label>Done when the agent runs<select value={goal.action} onChange={(e) => setGoal({ ...goal, action: e.target.value })}>
          <option value="person">hand-over to a person</option>{actions.map((a) => <option key={a}>{a}</option>)}</select></label>
        <label>Only when (optional)<input maxLength={300} placeholder="@variables.refund_total <= 200" value={goal.condition} onChange={(e) => setGoal({ ...goal, condition: e.target.value })} /></label>
        <label>Contacts a month<input type="number" min="0" value={goal.volume} onChange={(e) => setGoal({ ...goal, volume: e.target.value })} /></label>
        <button disabled={busy || full || !goal.text.trim() || !/^\d{1,8}$/.test(goal.volume)} onClick={() => void add({ ...goal, text: goal.text.trim(), volume: Number(goal.volume) }, "G")}>Add this request</button>
        {full && <p className="soft">30 checks is the most this page takes.</p>}
      </div>
    </section>
  );
}
