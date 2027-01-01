import { useState } from "react";
import { api } from "./api";
import type { Plan } from "./types";
import { firstWorkday } from "./view";

type Props = { plan: Plan; busy: boolean; during: (what: string, job: () => Promise<void>) => Promise<void>; onPlan: (p: Plan, text: string) => Promise<void> };

export default function ImportList({ plan, busy, during, onPlan }: Props) {
  const [text, setText] = useState("");
  const [today, setToday] = useState(() => firstWorkday(new Date()));
  const [read, setRead] = useState<{ plan: Plan; report: { work: number; finished: number; skipped: string[] } } | null>(null);
  const [problem, setProblem] = useState("");

  const file = async (f: File | undefined, use: (t: string) => void) => {
    if (!f) return;
    if (f.size > 250_000) return setProblem("This file is larger than 250 KB.");
    setProblem("");
    use(await f.text());
  };
  const json = (t: string) => {
    try {
      void onPlan(JSON.parse(t) as Plan, "Your saved plan is loaded.");
    } catch {
      setProblem("This file is not a plan saved from this page.");
    }
  };
  const save = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(plan, null, 1)], { type: "application/json" }));
    a.download = "plan.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };

  return (
    <>
      <h1>Bring your own list</h1>
      <p className="lead">Paste the CSV export of your issue tracker. Open issues become the plan, finished ones become your overrun record. The page then shows your dates instead of the sample.</p>
      {problem && <p className="error" role="alert">{problem}</p>}
      <section>
        <h2>Work list as CSV</h2>
        <p>Needed columns: <b>Title, Assignee, Estimate, Project, Due Date</b>. Also read: ID, Status, Labels (first label is the area), Reviewer, Blocked by, Started, Completed. A project is one promise, its latest due date is the promised date. Where no reviewer is named, one is chosen who knows the area, if there is one.</p>
        <label>Your list<textarea rows={10} value={text} spellCheck={false} onChange={(e) => { setText(e.target.value); setRead(null); }} /></label>
        <p className="row">
          <label>The plan starts on<input type="date" value={today} onChange={(e) => setToday(e.target.value)} /></label>
          <label>Or a CSV file<input type="file" accept=".csv,text/csv" onChange={(e) => void file(e.target.files?.[0], (t) => { setText(t); setRead(null); })} /></label>
        </p>
        <p className="row">
          <button disabled={busy} onClick={() => during("Fetching the example", async () => { setText((await api.example()).text); setToday("2027-01-11"); setRead(null); })}>Fill in an example</button>
          <button className="main" disabled={busy || !text.trim() || !today} onClick={() => during("Reading the list", async () => setRead(await api.importList(plan, text, today)))}>Read the list</button>
        </p>
        {read && (
          <div className="news">
            <p><b>{read.report.work} open items and {read.report.finished} finished items read.</b>{read.report.finished < 8 && " Fewer than 8 finished items: a default overrun is used until you have more."}</p>
            {read.report.skipped.length > 0 && <><p>Left out:</p><ul>{read.report.skipped.map((s) => <li key={s}>{s}</li>)}</ul></>}
            <p>A tracker does not know handovers from other teams, days away or support weeks. Add them under "Edit the plan".</p>
            <button className="main" disabled={busy} onClick={() => void onPlan(read.plan, "Your list is the plan now.")}>Use this list</button>
          </div>
        )}
      </section>
      <section>
        <h2>Keep the whole plan as a file</h2>
        <p className="row">
          <button onClick={save}>Save the plan as a file</button>
          <label>Open a saved plan<input type="file" accept=".json,application/json" onChange={(e) => void file(e.target.files?.[0], json)} /></label>
        </p>
      </section>
    </>
  );
}
