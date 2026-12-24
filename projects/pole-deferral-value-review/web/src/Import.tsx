import { useState } from "react";
import type { Shared } from "./App";
import { ApiError, download, send, setReview, text } from "./api";
import type { FileColumns, Problem } from "./types";
import { count, problemRows } from "./view";

type Kind = "poles" | "plan" | "orders";
const KINDS: [Kind, string, string][] = [
  ["poles", "Pole list", "One row for each pole, or the results exported from your engineering model with its safety factor."],
  ["plan", "Replacement plan", "Pole, planned year and cost."],
  ["orders", "Work orders", "Order number, pole number or position, state and dates."]];
const LIMIT_MB = 8;
type Files = Partial<Record<Kind, { name: string; text: string }>>;

export function Import({ act, loaded, go }: Shared & { loaded: () => void }) {
  const [files, setFiles] = useState<Files>({});
  const [columns, setColumns] = useState<Record<Kind, FileColumns>>();
  const [chosen, setChosen] = useState<Record<string, Record<string, string>>>({});
  const [problem, setProblem] = useState<Problem>();
  const [busy, setBusy] = useState(false);

  const put = (kind: Kind, name: string, content: string) => {
    setFiles((f) => ({ ...f, [kind]: { name, text: content } }));
    setColumns(undefined);
    setProblem(undefined);
  };
  const pick = async (kind: Kind, file?: File) => {
    if (!file) return;
    if (file.size > LIMIT_MB * 1048576) {
      setProblem({ kind: "too_large", message: `${file.name} is ${(file.size / 1048576).toFixed(1)} MB. The limit is ${LIMIT_MB} MB for one file. Export fewer columns or one district.` });
      return;
    }
    put(kind, file.name, await file.text());
  };
  const attempt = async (work: () => Promise<void>) => {
    setBusy(true);
    setProblem(undefined);
    try { await work(); } catch (e) {
      setProblem(e instanceof ApiError ? e.problem : { kind: "error", message: String(e) });
    } finally { setBusy(false); }
  };
  const readColumns = (use: Files) => attempt(async () => {
    const found = await send<Record<Kind, FileColumns>>("/api/import/columns", use);
    setColumns(found);
    setChosen(Object.fromEntries(KINDS.map(([k]) => [k, found[k].suggested])));
  });
  const load = (use: Files, map: typeof chosen | undefined, centimetres = false) => attempt(async () => {
    const body = Object.fromEntries(KINDS.map(([k]) => [k, { ...use[k], columns: map?.[k] }]));
    const r = await send<{ review: string }>("/api/import", { ...body, centimetres });
    setReview(r.review);
    loaded();
    go("");
    await act(async () => undefined, () => "Your three files are loaded. Press Start the quarterly review.");
  });
  const trySample = (kind?: string) => attempt(async () => {
    const [poles, plan, orders] = await Promise.all([
      text(`/api/samples/poles.csv${kind ? `?problem=${kind}` : ""}`), text("/api/samples/plan.csv"), text("/api/samples/orders.csv")]);
    const all: Files = { poles: { name: "poles.csv", text: poles }, plan: { name: "plan.csv", text: plan }, orders: { name: "work_orders.csv", text: orders } };
    setFiles(all);
    setColumns(undefined);
    setChosen({});
    await send("/api/import/columns", all).then((f) => {
      const found = f as Record<Kind, FileColumns>;
      setColumns(found);
      setChosen(Object.fromEntries(KINDS.map(([k]) => [k, found[k].suggested])));
    });
  });
  const ready = KINDS.every(([k]) => files[k]?.text.trim());

  return (
    <>
      <h2>Use your own files</h2>
      <p>CSV exports, at most {LIMIT_MB} MB and 12,000 rows each. They stay in the server's memory and are never stored. They are forgotten after an hour without use, or earlier when many people are here.</p>
      <div className="files">
        {KINDS.map(([kind, title, what]) => (
          <fieldset key={kind}><legend>{title}</legend>
            <p className="quiet small">{what}</p>
            <input type="file" aria-label={`${title} file`} accept=".csv,.txt,text/csv" onChange={(e) => pick(kind, e.target.files?.[0])} />
            <textarea rows={3} aria-label={`${title}, pasted`} placeholder="or paste rows with their header" value={(files[kind]?.text.length ?? 0) > 20000 ? "" : files[kind]?.text ?? ""} onChange={(e) => put(kind, "pasted rows", e.target.value)} />
            <p className="small">{files[kind]?.text ? `${files[kind]!.name}, ${count(files[kind]!.text.trimEnd().split("\n").length - 1)} rows` : "Nothing chosen yet"}. <button className="link" onClick={() => attempt(() => download(`/api/templates/${kind}.csv`, `template-${kind}.csv`))}>Download the template</button></p>
          </fieldset>
        ))}
      </div>
      <div className="row"><button disabled={!ready || busy} onClick={() => readColumns(files)}>Match the columns</button></div>
      <p className="quiet small">No files at hand? Fill in the sample files: <button className="link" onClick={() => trySample()}>all correct</button>, <button className="link" onClick={() => trySample("missing")}>a missing column</button>, <button className="link" onClick={() => trySample("centimetres")}>some rows in centimetres</button> or <button className="link" onClick={() => trySample("duplicates")}>two poles listed twice</button>.</p>

      {columns && <>
        <h3>Which column is which</h3>
        <div className="files">
          {KINDS.map(([kind, title]) => {
            const f = columns[kind];
            return (
              <details key={kind} open={f.fields.some((x) => x.need && !chosen[kind]?.[x.name])}>
                <summary>{title}: {f.name}, {count(f.rows)} rows, {Object.values(chosen[kind] ?? {}).filter(Boolean).length} of {f.fields.length} columns found</summary>
                {f.fields.map((x) => (
                  <label key={x.name} className="map"><span>{x.name}{x.need && !chosen[kind]?.[x.name] && <b className="bad"> needed</b>}</span>
                    <select value={chosen[kind]?.[x.name] ?? ""} onChange={(e) => setChosen({ ...chosen, [kind]: Object.fromEntries(Object.entries({ ...chosen[kind], [x.name]: e.target.value }).filter(([, v]) => v)) })}>
                      <option value="">not in the file</option>{f.columns.map((c, i) => <option key={i}>{c}</option>)}
                    </select></label>))}
              </details>
            );
          })}
        </div>
        <div className="row"><button disabled={busy} onClick={() => load(files, chosen)}>Load these files</button></div>
      </>}

      {problem && (
        <div role="alert">
          <p><b>The import stopped.</b> {problem.message} What was on screen before is unchanged.</p>
          {problem.fix === "centimetres" && <p><button disabled={busy} onClick={() => load(files, chosen, true)}>Convert these {problem.row_count} rows to inches and load</button></p>}
          {!!problem.rows?.length && <><p className="small">{problemRows(problem.rows, problem.row_count ?? 0)}:</p><div className="scroll tall"><table>
            <thead><tr><th className="n">Row</th><th>Column</th><th>Value</th></tr></thead>
            <tbody>{problem.rows.map((r, i) => <tr key={i}><td className="n">{r.row}</td><td>{r.column}</td><td>{r.value}</td></tr>)}</tbody>
          </table></div></>}
        </div>
      )}
    </>
  );
}
