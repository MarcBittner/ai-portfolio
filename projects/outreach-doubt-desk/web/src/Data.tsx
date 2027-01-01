import { useState } from "react";
import { post, Problem } from "./api";
import type { Notice } from "./App";
import type { FeedName, TableName, View, Workspace } from "./types";

const TITLES: Record<TableName, string> = {
  messages: "Messages the agents want to send", crm: "CRM accounts", billing: "Billing plans", product: "Product usage",
  support: "Support tickets", people: "People you may write to",
};
const NOTES: Record<TableName, string> = {
  messages: "play is intro, expand or renew", crm: "deal_stage empty, Won or Lost means no open deal", billing: "status is active or ended",
  product: "used_tb is what the workspace stores now", support: "severity is P1 to P4, status is open or closed",
  people: "status is ok, unsubscribed, bounced or left",
};
const NUMBERS = [
  { id: "quiet_days", label: "Quiet days after any email to a company" }, { id: "full_percent", label: "Expansion message from this % of the plan" },
  { id: "renew_days", label: "Renewal message from this many days before" }, { id: "deal_days", label: "A deal counts as open for this many days after its last activity" },
] as const;

interface Props {
  ws: Workspace; columns: Record<TableName, string[]>; busy: boolean; say: (n: Notice | null) => void;
  run: (step: () => Promise<void>) => Promise<void>; use: (w: Workspace, v: View) => void; done: () => void;
}

export function Data({ ws, columns, busy, say, run, use, done }: Props) {
  const [edit, setEdit] = useState<Workspace>(() => structuredClone(ws));
  const change = (f: (w: Workspace) => void) => setEdit((w) => { const c = structuredClone(w); f(c); return c; });
  // Rows the sample holds back belong to the sample table only.
  const replace = (name: TableName, text: string) => change((w) => {
    w.tables[name] = text;
    if (name !== "messages") w.feeds[name].pending = "";
  });
  const load = async (name: TableName, file?: File) => {
    if (!file) return;
    if (file.size > 300_000) return say({ kind: "bad", text: `${file.name} is larger than 300 kB. Use fewer rows.` });
    const text = await file.text();
    replace(name, text);
  };
  const apply = () => run(async () => {
    say(null);
    const bad = NUMBERS.find((n) => !Number.isFinite(edit.rules[n.id]));
    if (bad) throw new Problem(`${bad.label}: enter a number.`);
    const { view } = await post<{ view: View }>("view", edit);
    use(edit, view);
    say({ kind: "good", text: `The desk now works on this data: ${view.messages.length} messages, ${view.counts.send} may go.` });
    done();
    window.scrollTo({ top: 0 });
  });
  return (
    <section className="page">
      <h1>Data and rules</h1>
      <p>Change a rule, edit a row, or paste your own tables as CSV. The first line names the columns. Press the button to decide every message again. Your data stays in this browser and is sent to the server for the calculation only. Use invented or cleaned data on a public demo.</p>
      <p>No system is connected here. A sync brings in the rows the sample held back. For a table you changed, it only marks the table as current.</p>
      <h2>Rules</h2>
      <div className="rules">
        {NUMBERS.map((n) => (
          <label key={n.id}>{n.label}
            <input type="number" value={Number.isFinite(edit.rules[n.id]) ? edit.rules[n.id] : ""} onChange={(e) => change((w) => { w.rules[n.id] = e.target.valueAsNumber; })} />
          </label>
        ))}
        <label>Desk time<input type="datetime-local" value={edit.now} onChange={(e) => change((w) => { w.now = e.target.value; })} /></label>
      </div>
      <label className="wide">Approved lines a message may quote, one per line
        <textarea rows={3} value={edit.rules.claims.join("\n")} onChange={(e) => change((w) => { w.rules.claims = e.target.value.split("\n"); })} />
      </label>
      <p><button className="main" disabled={busy} onClick={() => void apply()}>Decide again with this data</button></p>
      {(Object.keys(TITLES) as TableName[]).map((name) => (
        <div key={name} className="table-edit">
          <h2><label htmlFor={`t-${name}`}>{TITLES[name]}</label></h2>
          <p>Columns: <code>{columns[name].join(", ")}</code>. {NOTES[name]}.</p>
          <textarea id={`t-${name}`} rows={8} wrap="off" spellCheck={false} value={edit.tables[name]} onChange={(e) => replace(name, e.target.value)} />
          <div className="rules">
            <label>Load a CSV file<input type="file" accept=".csv,text/csv,text/plain" onChange={(e) => void load(name, e.target.files?.[0])} /></label>
            {name !== "messages" && <FeedTimes name={name} edit={edit} change={change} />}
          </div>
        </div>
      ))}
      <p><button className="main" disabled={busy} onClick={() => void apply()}>Decide again with this data</button></p>
    </section>
  );
}

function FeedTimes({ name, edit, change }: { name: FeedName; edit: Workspace; change: (f: (w: Workspace) => void) => void }) {
  return (
    <>
      <label>Last synced<input type="datetime-local" value={edit.feeds[name].synced} onChange={(e) => change((w) => { w.feeds[name].synced = e.target.value; })} /></label>
      <label>Late after hours<input type="number" value={Number.isFinite(edit.feeds[name].limit_hours) ? edit.feeds[name].limit_hours : ""} onChange={(e) => change((w) => { w.feeds[name].limit_hours = e.target.valueAsNumber; })} /></label>
    </>
  );
}
