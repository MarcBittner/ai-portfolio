import { useState } from "react";
import { download } from "./download";
import { COLUMNS, FILE_NAMES, readFiles, type FileName, type Problem } from "./engine/parse";

const ABOUT: Record<FileName, string> = {
  contracts: "Contract headers from the contract repository. intent is BUY or SELL, changed_clauses counts clauses that differ from the library.",
  contract_lines: "Priced items in the signed contracts.",
  amendments: "Amendments, SIGNED or PENDING.",
  agreements: "Purchase agreements from the old ERP. BLANKET has priced lines, CONTRACT has none. released_amount counts every order ever placed, open ones too.",
  agreement_lines: "Priced lines of the old agreements.",
  open_orders: "Purchase orders that are not finished.",
  suppliers: "Old supplier numbers with their tax number, Fusion number and Fusion site.",
  target_sites: "Supplier sites in the target environment, and whether purchasing may use them.",
  units: "Fusion units with the old codes that mean the same, separated by |.",
};

export function Extracts({ files, use }: { files: Record<FileName, string>; use: (f: Record<FileName, string>) => void }) {
  const [draft, setDraft] = useState(files);
  const [shown, show] = useState<FileName>("contracts");
  const [problems, setProblems] = useState<Problem[]>([]);
  const [message, setMessage] = useState("");

  const check = () => {
    const found = readFiles(draft).problems;
    setProblems(found);
    setMessage("");
    if (!found.length) use(draft);
    else show(found[0].file);
  };
  const upload = async (list: FileList | null) => {
    const next = { ...draft }, taken: string[] = [], unknown: string[] = [];
    for (const f of Array.from(list ?? [])) {
      const name = f.name.toLowerCase().replace(/\.csv$/, "") as FileName;
      if (!FILE_NAMES.includes(name)) { unknown.push(f.name); continue; }
      if (f.size > 2_000_000) { unknown.push(`${f.name} (over 2 MB)`); continue; }
      next[name] = await f.text();
      taken.push(name);
    }
    setDraft(next);
    if (taken.length) show(taken[0] as FileName);
    setMessage([taken.length && `Read ${taken.join(", ")}. Press "Check and use these files".`,
      unknown.length && `Not read: ${unknown.join(", ")}. Files must be named like the list here, for example contracts.csv.`].filter(Boolean).join(" "));
  };

  return (
    <section>
      <div className="bar">
        <h2>Extracts and crosswalks</h2>
        <div>
          <label className="upload">Upload CSV files<input type="file" accept=".csv,text/csv" multiple onChange={(e) => { void upload(e.target.files); e.target.value = ""; }} /></label>
          <button className="primary" onClick={check}>Check and use these files</button>
        </div>
      </div>
      <p>Edit a file, paste your own, or upload files with these names. They are read in this browser and not sent anywhere.</p>
      {message && <p role="status">{message}</p>}
      {problems.length > 0 && <div className="gate no-go" role="alert">
        <h3>{problems.length} problem{problems.length > 1 ? "s" : ""}. The desk still uses the earlier files.</h3>
        <ul>{problems.slice(0, 20).map((p, i) => <li key={i}><button className="link" onClick={() => show(p.file)}>{p.file}</button> row {p.row}: {p.message}</li>)}</ul>
        {problems.length > 20 && <p>And {problems.length - 20} more.</p>}
      </div>}
      <div className="files">
        {FILE_NAMES.map((f) => <button key={f} aria-pressed={f === shown} onClick={() => show(f)}>{f}{problems.some((p) => p.file === f) ? " !" : ""}</button>)}
      </div>
      <p className="hint">{ABOUT[shown]}</p>
      <textarea aria-label={`${shown} as CSV`} spellCheck={false} rows={16} wrap="off" value={draft[shown]} onChange={(e) => setDraft({ ...draft, [shown]: e.target.value })} />
      <p>
        <button onClick={() => download(`${shown}.csv`, draft[shown])}>Download {shown}.csv</button>{" "}
        <button onClick={() => setDraft({ ...draft, [shown]: COLUMNS[shown].join(",") + "\n" })}>Empty this file</button>
      </p>
    </section>
  );
}
