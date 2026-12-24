import { useState } from "react";
import { titleOf, type ExportReport, type Mapping } from "../csv.ts";
import { call, count, things } from "./api.ts";
import { Act, Names } from "./parts.tsx";

const COLUMNS = ["time", "action", "resource type", "resource id", "actor type", "key id", "graph id"] as const;

export function ExportPage() {
  const [csv, setCsv] = useState(""), [keys, setKeys] = useState(""), [mapping, setMapping] = useState<Mapping>({}), [report, setReport] = useState<ExportReport | null>(null);
  const run = async (map = mapping, text = csv) => setReport(await call<ExportReport>("/api/export", { csv: text, mapping: map, keys }));
  const save = async () => {
    const { grantsFile } = await import("../csv.ts"), url = URL.createObjectURL(new Blob([JSON.stringify(grantsFile(report!), null, 2)], { type: "application/json" }));
    Object.assign(document.createElement("a"), { href: url, download: "grants.json" }).click();
    URL.revokeObjectURL(url);
  };
  return (
    <article>
      <p><a href="#/">All keys</a></p>
      <h1>Use your own export</h1>
      <p className="lead">Paste an audit export in CSV. You get, per key, the permissions to grant, what was seen only once, and keys nobody uses.</p>
      <p>At most 5 MB. The file is read in memory, answered and forgotten. It is never stored. Or keep it on your machine: download <a href="/narrow.mjs" download>narrow.mjs</a> (one file, nothing to install, Node 20 or newer) and run <code>node narrow.mjs audit.csv --out grants.json</code></p>
      <label className="field">The file<textarea id="csv" rows={8} value={csv} onChange={(e) => { setCsv(e.target.value); setReport(null); }} placeholder={`${COLUMNS.join(",")}\n2026-09-16T09:20:00Z,schema.publish,part,prod/orders,api_key,ci-publish,shop`} spellCheck={false} /></label>
      <div className="row">
        <input type="file" accept=".csv,text/csv,text/plain" aria-label="Choose a CSV file" onChange={async (e) => { const f = e.target.files?.[0]; if (f) { setCsv(await f.text()); setReport(null); } }} />
        <Act run={async () => { const r = await fetch("/api/sample-export.csv"); if (!r.ok) throw new Error("The sample cannot be read now."); setCsv(await r.text()); setReport(null); }}>Fill in the sample export</Act>
      </div>
      <label className="field">All your key ids, one per line (optional)<textarea rows={2} value={keys} onChange={(e) => setKeys(e.target.value)} spellCheck={false} /></label>
      <Act main disabled={!csv.trim()} run={() => run()}>Work out the permissions</Act>

      {report && <section>
        <h2>Columns</h2>
        <p>{report.missing.length ? <b>Not found: {report.missing.join(", ")}. Choose them here.</b> : "Matched. Change one if it is wrong."}</p>
        <div className="mapping">{COLUMNS.map((c) => <label key={c}>{c}<select value={report.mapping[c] ?? ""} onChange={(e) => { const m = { ...report.mapping, [c]: e.target.value || undefined }; setMapping(m); void run(m); }}><option value="">not in the file</option>{report.columns.map((x) => <option key={x}>{x}</option>)}</select></label>)}</div>
      </section>}

      {report && !report.missing.length && <section>
        <h2>{titleOf(report)}</h2>
        {report.notes.map((n) => <p className={report.noReads && n.startsWith("This file has changes") ? "note ask" : "small"} key={n}>{n}</p>)}
        {report.skipped.map((s) => <p className="small" key={s.reason}>{things(s.rows, "row")} left out: {s.reason}.</p>)}
        {report.keys.length > 0 && <Act run={save}>Save grants.json</Act>}
        {report.keys.length > 0 && <div className="scroll"><table className="export">
          <thead><tr><th>Key</th><th>Grant</th><th>Ask the owner</th><th className="num">Rows</th><th>Last used</th></tr></thead>
          <tbody>{report.keys.slice(0, 100).map((k) => <tr key={k.key}><td><code>{k.key}</code><p className="small">{k.search} search</p></td>
            <td>{k.grants.map((g) => <p key={g.action + g.resources[0]}><code>{g.action}</code> <Names grant={g} max={4} /></p>)}</td>
            <td>{k.offers.map((o) => <p key={o.grant.action}>{o.covers} names start with <code>{o.grant.resources[0]}</code>: a list will be out of date</p>)}
              {k.once.slice(0, 5).map((o) => <p key={o.pair.join()}>seen on one day, {o.at}: {o.pair.join(" on ")}</p>)}{k.once.length > 5 && <p>and {k.once.length - 5} more seen on one day</p>}
              {k.rare.slice(0, 3).map((o) => <p key={o.pair.join()}>{o.pair.join(" on ")}: {o.why}</p>)}{k.rare.length > 3 && <p>and {k.rare.length - 3} more too rare</p>}</td>
            <td className="num">{count(k.calls)}</td><td className="nowrap">{k.lastUsed}</td></tr>)}</tbody>
        </table></div>}
        {report.keys.length > 100 && <p className="small">The first 100 keys are shown. grants.json has all {report.keys.length}.</p>}
        <h2>Keys nobody uses</h2>
        {report.unused.length ? <ul>{report.unused.slice(0, 100).map((u) => <li key={u.key}><code>{u.key}</code>: {u.why}</li>)}</ul> : <p>None found in this file.</p>}
      </section>}
    </article>
  );
}
