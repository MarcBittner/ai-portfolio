import type { TabProps } from "./App";
import { money } from "./core/dates";
import { buildNotes, LOAD_COLUMNS, loadFile } from "./core/load";
import { and, download, plural } from "./ui";

export function FileTab({ desk, state, change }: TabProps) {
  const f = loadFile(desk, state.policy);
  const contractors = f.rows.filter((r) => r[LOAD_COLUMNS.indexOf("type")] === "Contractor").length;
  return (
    <>
      <section>
        <h2>{f.rows.length ? `Load file: ${and(f.divisions)}` : "No division is ready, so there is no load file"}</h2>
        {f.rows.length > 0 && (
          <>
            <p>Check these totals against the screen of the new system after the import. They should be the same.</p>
            <dl className="totals">
              <div><dt>People in the file</dt><dd>{f.rows.length}</dd></div>
              <div><dt>Of them contractors</dt><dd>{contractors}</dd></div>
              <div><dt>Yearly pay in the file</dt><dd>{money(f.yearly)}</dd></div>
              <div><dt>Yearly pay in payroll today</dt><dd>{money(f.payrollNow)}</dd></div>
              <div><dt>Difference</dt><dd>{money(f.yearly - f.payrollNow)}</dd></div>
            </dl>
            {f.differences.length > 0 ? <ul>{f.differences.map((d) => <li key={d.name}>{d.name}: {d.yearly > 0 ? "+" : ""}{money(d.yearly)}, {d.why}.</li>)}</ul> : <p>Nobody's pay changes.</p>}
            {f.byHand.length > 0 && <p>Paid by hand this run: {and(f.byHand)}.</p>}
          </>
        )}
        <div className="row">
          <button className="main" disabled={!f.rows.length} onClick={() => { download("hris-load.csv", f.text, "text/csv"); change((s) => ({ ...s, lastFile: f.fingerprint })); }}>Download load file{f.rows.length ? `, ${plural(f.rows.length, "person", "people")}` : ""}</button>
          <button onClick={() => download("hris-build-instructions.md", buildNotes(desk, state.policy), "text/markdown")}>Download build instructions</button>
        </div>
        {desk.fileChanges.length > 0 && <p className="alert">Your last download is out of date. {desk.fileChanges.slice(0, 4).join(". ")}{desk.fileChanges.length > 4 ? `, and ${desk.fileChanges.length - 4} more` : ""}.</p>}
      </section>
      {f.rows.length > 0 && (
        <section>
          <h2>What is in it</h2>
          <div className="scroll"><table className="ev"><thead><tr>{LOAD_COLUMNS.map((c) => <th key={c}>{c}</th>)}</tr></thead><tbody>{f.rows.slice(0, 100).map((r) => <tr key={r[0]}>{r.map((v, i) => <td key={LOAD_COLUMNS[i]}>{v}</td>)}</tr>)}</tbody></table></div>
          {f.rows.length > 100 && <p>The first 100 of {f.rows.length} rows.</p>}
        </section>
      )}
      <section>
        <h2>Build instructions for engineering</h2>
        <p>Written from the rules and answers in force: which system wins, how to clean, when to stop and ask, and the cases to test with.</p>
        <pre>{buildNotes(desk, state.policy)}</pre>
      </section>
    </>
  );
}
