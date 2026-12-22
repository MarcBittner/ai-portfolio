import { useState } from "react";
import { api } from "./api";
import { dec, num, type Row, shortName } from "./model";
import { Badge } from "./parts";

type Result = { info: { rows: number; used: number; left_out: number; incomplete: number; split: string }; map: { types: (Row & { rule_text: string[][] })[] } };
type Preview = {
  rows: number;
  headers: string[];
  columns: Record<string, string>;
  sample: Record<string, string>;
  too_many_values?: number;
  decisions: { value: string; key: string; count: number; suggest: string }[];
  date: { problem: string | null; ask: boolean; examples: string[]; empty: number } | null;
};
type Choices = { columns?: Record<string, string>; decisions?: Record<string, string>; date_order?: string };

const COLUMNS: [string, string, string][] = [
  ["type", "Kind of case", "One verdict per kind."],
  ["decision", "Decision", "approve, deny, paid, refused and similar words."],
  ["facts", "Facts", "What was known before the decision, not the reason written after it."],
  ["date", "Date decided", "Optional. With it, the newest quarter is held back to test."],
  ["id", "Case id", "Optional."],
];

export default function OwnFile() {
  const [out, setOut] = useState<Result | null>(null);
  const [seen, setSeen] = useState<Preview | null>(null);
  const [choices, setChoices] = useState<Choices>({});
  const [file, setFile] = useState<{ blob: Blob; name: string } | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  const form = (blob: Blob, c: Choices) => {
    const body = new FormData();
    body.append("file", blob, "export.csv");
    body.append("choices", JSON.stringify(c));
    return { method: "POST", body };
  };
  const look = (blob: Blob, name: string, c: Choices) => {
    setBusy("Reading the file.");
    setError("");
    setOut(null);
    setFile({ blob, name });
    setChoices(c);
    api<Preview>("/api/upload/preview", form(blob, c))
      .then(setSeen)
      .catch((e: Error) => { setSeen(null); setError(e.message); })
      .finally(() => setBusy(""));
  };
  const score = () => {
    if (!file) return;
    setBusy("Finding rules and testing them.");
    setError("");
    setOut(null);
    api<Result>("/api/upload", form(file.blob, choices))
      .then(setOut)
      .catch((e: Error) => setError(e.message))
      .finally(() => setBusy(""));
  };
  const meaning = (d: Preview["decisions"][number]) => choices.decisions?.[d.value] ?? d.suggest;
  const ready =
    !!seen &&
    ["type", "decision", "facts"].every((k) => seen.columns[k]) &&
    !seen.too_many_values &&
    seen.decisions.every((d) => meaning(d)) &&
    !(seen.columns.date && seen.date?.ask && !choices.date_order) &&
    !(seen.columns.date && seen.date?.problem && !seen.date.ask);

  return (
    <>
      <section className="hero">
        <h1>Run it on your own export</h1>
        <p className="lead">A CSV of past decisions. It is scored in memory with keyword rules and then forgotten. No model sees it. Nothing about it is guessed without showing you.</p>
      </section>
      <section className="panel" data-tour="own">
        <h2>Choose a file</h2>
        <div className="actions">
          <label className="file">
            Choose a CSV (up to 5 MB)
            <input type="file" accept=".csv,text/csv" onChange={(e) => e.target.files?.[0] && look(e.target.files[0], e.target.files[0].name, {})} />
          </label>
          <button onClick={() => fetch("/api/sample.csv").then((r) => r.blob()).then((b) => look(b, "a generated warranty export", {}))}>Try a generated warranty export</button>
          <a href="/api/sample.csv">Download it</a>
        </div>
        {busy && <p className="muted">{busy}</p>}
        {error && <p className="error" role="alert">{error}</p>}
      </section>
      {seen && file && (
        <section className="panel">
          <h2>Check what it read: {num(seen.rows)} rows</h2>
          <div className="fields">
            {COLUMNS.map(([k, name, help]) => (
              <label key={k}>
                <span>
                  <strong>{name}</strong>. {help}
                </span>
                <select value={seen.columns[k]} onChange={(e) => look(file.blob, file.name, { columns: { ...seen.columns, [k]: e.target.value } })}>
                  <option value="">{k === "date" || k === "id" ? "none" : "choose a column"}</option>
                  {seen.headers.map((h) => (
                    <option key={h} value={h}>
                      {h}
                    </option>
                  ))}
                </select>
                {seen.columns[k] && <span className="sub">First row: {seen.sample[seen.columns[k]] || "(empty)"}</span>}
              </label>
            ))}
          </div>
          {seen.too_many_values ? <p className="error">The decision column has {num(seen.too_many_values)} different values. Pick the column that holds the decision.</p> : null}
          {seen.decisions.length > 0 && !seen.too_many_values && (
            <>
              <h3>What each decision value means</h3>
              <div className="fields">
                {seen.decisions.map((d) => (
                  <label key={d.key}>
                    <span>
                      “{d.value}”, {num(d.count)} rows
                    </span>
                    <select value={meaning(d)} onChange={(e) => setChoices({ ...choices, decisions: { ...choices.decisions, [d.value]: e.target.value } })}>
                      <option value="">choose</option>
                      <option value="approve">approve</option>
                      <option value="deny">not approve</option>
                      <option value="skip">leave out</option>
                    </select>
                  </label>
                ))}
              </div>
            </>
          )}
          {seen.columns.date && seen.date?.problem && <p className="warn">{seen.date.problem}</p>}
          {seen.columns.date && seen.date?.ask && (
            <label className="block">
              Order of the dates
              <select value={choices.date_order ?? ""} onChange={(e) => setChoices({ ...choices, date_order: e.target.value })}>
                <option value="">choose</option>
                <option value="mdy">month first (03/04 is 4 March)</option>
                <option value="dmy">day first (03/04 is 3 April)</option>
              </select>
            </label>
          )}
          <div className="actions">
            <button className="primary" disabled={!ready || !!busy} onClick={score}>
              Score it
            </button>
            {!ready && <span className="muted">Settle every choice above first.</span>}
          </div>
        </section>
      )}
      {out && file && (
        <section className="panel" role="status">
          {file.name.startsWith("a generated") && <p className="generated">Generated data. Invented products and decisions, to show the tool runs on a second kind of work.</p>}
          <h2>Result for {file.name}</h2>
          <p>
            {num(out.info.used)} of {num(out.info.rows)} rows used{out.info.left_out ? `, ${num(out.info.left_out)} left out by your choice` : ""}
            {out.info.incomplete ? `, ${num(out.info.incomplete)} without a kind or a decision` : ""}; {out.info.split}.
          </p>
          <div className="scroll">
            <table>
              <thead>
                <tr><th>Kind</th><th>Verdict</th><th className="r">Later cases</th><th className="r">Approved</th><th className="r">Wrong</th><th className="r">Floor</th><th>Why</th></tr>
              </thead>
              <tbody>
                {out.map.types.map((r) => (
                  <tr key={r.type}>
                    <td>{shortName(r.type)}</td>
                    <td><Badge v={r.verdict} /></td>
                    <td className="r">{num(r.later_cases)}</td>
                    <td className="r">{num(r.covered)}</td>
                    <td className="r">{r.errors}</td>
                    <td className="r">{r.covered ? dec(r.floor) : "n/a"}</td>
                    <td className="why">{r.why}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <h3>The rules it found</h3>
          <ul>
            {out.map.types.map((r) => (
              <li key={r.type}>
                <strong>{shortName(r.type)}:</strong>{" "}
                {r.approve_every_case ? "no rule needed, every case is approved." : r.rule_text.length ? r.rule_text.map((p) => p.join(" and ")).join("; or ") : "no rule."}
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}
