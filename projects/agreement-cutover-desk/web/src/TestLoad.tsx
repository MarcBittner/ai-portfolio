import { useState } from "react";
import { download } from "./download";
import { LOAD_FILES, type LoadFile } from "./engine/files";
import type { Fix, Result } from "./engine/importer";
import type { Data } from "./engine/parse";
import type { Plan } from "./engine/plan";

const ORDER = { rejected: 0, loaded: 1, skipped: 2 };
const NAMES = Object.keys(LOAD_FILES) as LoadFile[];

type Props = {
  data: Data; plan: Plan; files: Record<LoadFile, string>; results: Result[]; fixed: string[];
  run: () => void; fix: (f: Fix, value: string) => void; empty: () => void; toProof: () => void;
};

export function TestLoad({ data, plan, files, results, fixed, run, fix, empty, toProof }: Props) {
  const [shown, show] = useState<LoadFile>("agreement_headers");
  const count = (s: Result["status"]) => results.filter((r) => r.status === s).length;
  const rows = [...results].sort((a, b) => ORDER[a.status] - ORDER[b.status]);
  const rejected = count("rejected");
  return (
    <div className="split even">
      <section>
        <div className="bar">
          <h2>Test load</h2>
          <div>
            <button className="primary" onClick={run}>{results.length ? "Run the load again" : "Run test load"}</button>
          </div>
        </div>
        <p className="hint">This desk plays the import itself, from the files on this page. It is not connected to a Fusion environment.</p>
        {plan.undecided > 0 && <p className="hint">{plan.undecided} {plan.undecided === 1 ? "decision is" : "decisions are"} still open. The files use the proposals for them.</p>}
        {!results.length && <p>Agreements load first, then the orders that draw on them, then the contract records that point to them. A document loads whole or not at all.</p>}
        {results.length > 0 && <>
          <p className="tally"><b>{count("loaded")} loaded</b><b>{count("skipped")} already there</b><b className={rejected ? "bad" : ""}>{rejected} rejected</b></p>
          {rejected === 0 && <p>Nothing was rejected. <button className="primary" onClick={toProof}>See the proof</button></p>}
          <div className="scroll">
            <table className="cards">
              <thead><tr><th>Document</th><th>Result</th><th>Reason</th></tr></thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.type + r.number} className={r.status}>
                    <td className="doc-no">{r.type} {r.number}</td>
                    <td data-label="Result"><span className={`state ${r.status}`}>{r.status}</span></td>
                    <td data-label="Reason">{r.reason}{r.fix && (fixed.includes(JSON.stringify(r.fix))
                      ? <p className="ok">Corrected. Run the load again.</p>
                      : <Repair f={r.fix} data={data} save={(v) => fix(r.fix!, v)} />)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p><button onClick={empty}>Empty the test environment</button></p>
        </>}
      </section>
      <section>
        <div className="bar">
          <h2>Load files</h2>
          <div>
            <select aria-label="Load file" value={shown} onChange={(e) => show(e.target.value as LoadFile)}>
              {NAMES.map((f, i) => <option key={f} value={f}>{i + 1} {LOAD_FILES[f].label}</option>)}
            </select>
            <button onClick={() => download(`${NAMES.indexOf(shown) + 1}_${shown}.csv`, files[shown])}>Download file</button>
          </div>
        </div>
        <p className="hint">{shown === "contract_links" ? "Which agreement fulfils which contract." : <>A working file for interface table <code>{LOAD_FILES[shown].table}</code>, with only the columns this test needs. Map it to the import template of your release before a real load.</>}</p>
        <pre className="scroll" tabIndex={0}>{files[shown].split("\n").slice(0, 200).join("\n")}</pre>
      </section>
    </div>
  );
}

function Repair({ f, data, save }: { f: Fix; data: Data; save: (v: string) => void }) {
  const options = f.kind === "unit" ? data.unitNames : data.sites.filter((s) => s.supplier === f.vendor && s.purchasing).map((s) => s.site);
  const [value, set] = useState("");
  if (!options.length) return <p>No {f.kind === "unit" ? "unit is listed in units" : "site of this supplier is open for purchasing in target_sites"}. Correct the file under Extracts.</p>;
  return (
    <p className="repair">
      <select aria-label={f.kind === "unit" ? `Fusion unit for ${f.code}` : `Purchasing site for ${f.vendor}`} value={value} onChange={(e) => set(e.target.value)}>
        <option value="">{f.kind === "unit" ? "Choose a Fusion unit" : "Choose a purchasing site"}</option>
        {options.map((o) => <option key={o}>{o}</option>)}
      </select>
      <button disabled={!value} onClick={() => save(value)}>{f.kind === "unit" ? "Map unit" : "Change site"}</button>
    </p>
  );
}
