import { useState } from "react";
import { ApiError, save } from "./api";
import type { Case, Problem } from "./types";
import { rowCount } from "./view";

type Props = { c: Case; apply: (c: Case) => Promise<void> };
const RULES: [string, string][] = [
  ["grace", "Forgiven gap (minutes)"], ["overtime", "Overtime factor, when approved"], ["holiday", "Holiday factor"],
  ["holidays", "Holidays (dates)"], ["credit_hour", "Credit per uncovered critical hour ($)"], ["credit_cap", "Credit limit (% of the bill)"],
  ["fill_target", "Fill rate target (%)"], ["cure_minutes", "Critical minutes allowed before a cure notice"],
  ["decide_days", "Days to dispute after receipt"], ["budget", "Weekly budget ($)"],
];
const INVOICE: [string, string][] = [
  ["invoice_number", "Invoice number"], ["invoice_total", "Invoice total ($)"], ["period_start", "Week starts"],
  ["period_days", "Days covered"], ["received", "Received on"],
];
const FILES: [string, string, string][] = [
  ["invoice", "Invoice lines", "One row per officer and shift. Type is REG, OT or HOL."],
  ["posts", "Post orders", "Which posts, when, how many officers, the contract rate and the credentials each needs."],
  ["records", "Clock records", "Badge reads or tour scans. Leave clock_out empty when it is missing."],
  ["credentials", "Officer credentials", "Guard cards, permits and training with their dates."],
  ["approvals", "Your approvals", "Extra officers and overtime you asked for."],
  ["outages", "Reader outages", "When a site could not record. Missing records in this time are held, not disputed."],
];

function useApply(apply: Props["apply"]) {
  const [problems, setProblems] = useState<Problem[]>([]);
  const [busy, setBusy] = useState(false);
  const go = async (next: Case) => {
    setBusy(true);
    setProblems([]);
    try { await apply(next); } catch (e) {
      setProblems(e instanceof ApiError && e.problems?.length ? e.problems : [{ table: "", row: 0, message: (e as Error).message }]);
      setBusy(false);
    }
  };
  return { problems, busy, go, setProblems };
}

const label = (field: string) => [...RULES, ...INVOICE].find(([k]) => k === field)?.[1] ?? field;

const Problems = ({ list }: { list: Problem[] }) => list.length ? <ul className="error" role="alert">
  {list.map((p, i) => <li key={i}>{p.row > 0 && <b>{FILES.find((f) => f[0] === p.table)?.[1] ?? p.table}, row {p.row}: </b>}{p.field ? <><b>{label(p.field)}: </b>{p.message.split(": ").slice(1).join(": ")}</> : p.message}</li>)}</ul> : null;

const Fields = ({ names, terms, set }: { names: [string, string][]; terms: Case["terms"]; set: (t: Case["terms"]) => void }) =>
  <div className="fields">{names.map(([k, label]) => <label key={k}>{label}
    <input value={terms[k] ?? ""} onChange={(e) => set({ ...terms, [k]: e.target.value })} /></label>)}</div>;

export function ContractTab({ c, apply }: Props) {
  const [terms, setTerms] = useState(c.terms);
  const { problems, busy, go } = useApply(apply);
  return (
    <section>
      <h2>Contract terms</h2>
      <p>The rules the review follows. Change one and the advice changes with it.</p>
      <Fields names={RULES} terms={terms} set={setTerms} />
      <Problems list={problems} />
      <button className="main" disabled={busy} onClick={() => go({ ...c, terms })}>Apply terms</button>
    </section>
  );
}

export function FilesTab({ c, apply }: Props) {
  const [terms, setTerms] = useState(c.terms);
  const [tables, setTables] = useState(c.tables);
  const { problems, busy, go, setProblems } = useApply(apply);
  const set = (k: string, v: string) => setTables((t) => ({ ...t, [k]: v }));
  const read = async (k: string, file?: File) => {
    if (!file) return;
    if (file.size > 1_000_000) return setProblems([{ table: k, row: 0, message: `${file.name} is larger than 1 MB.` }]);
    set(k, await file.text());
  };
  // Rulings name invoice lines, so they do not carry over to another invoice.
  const next = { tables, terms, rulings: tables.invoice === c.tables.invoice ? c.rulings : [] };
  return (
    <section>
      <h2>Your own files</h2>
      <p>Six CSV tables. Edit them here, paste from a spreadsheet, or choose a file. They are checked on the server and not kept there.</p>
      <Fields names={INVOICE} terms={terms} set={setTerms} />
      <div className="files">{FILES.map(([k, title, help]) => <div key={k}>
        <label htmlFor={`t-${k}`}><b>{title}</b> <span className="count">{rowCount(tables[k])} {rowCount(tables[k]) === 1 ? "row" : "rows"}</span></label>
        <p className="small">{help}</p>
        <textarea id={`t-${k}`} value={tables[k]} spellCheck={false} wrap="off" onChange={(e) => set(k, e.target.value)} />
        <div className="row">
          <input type="file" accept=".csv,.txt,text/csv" aria-label={`Choose a file for ${title}`} onChange={(e) => { read(k, e.target.files?.[0]); e.target.value = ""; }} />
          <button onClick={() => save(`${k}.csv`, tables[k], "text/csv")}>Download</button>
          <button onClick={() => set(k, tables[k].split("\n")[0] + "\n")}>Empty</button>
        </div></div>)}</div>
      <Problems list={problems} />
      <button className="main" disabled={busy} onClick={() => go(next)}>Check these files</button>
    </section>
  );
}
