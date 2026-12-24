import { useEffect, useState, type ReactNode } from "react";
import { LIMIT_MS, START } from "../supervise.ts";
import type { Options, Result } from "../core/types.ts";

export function Stages({ result, running }: { result: Result | null; running: string | null }) {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    setSeconds(0);
    if (!running) return;
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, [running]);
  return (
    <ol className="stages" aria-label="Stages of this run">
      {result?.stages.map((stage) => <li key={stage.name}>{stage.label} <span>{stage.ms} ms</span></li>)}
      {running && <li className="now" aria-live="polite">{running} <span>running{seconds > 2 ? `, ${seconds} s${running === START ? "" : ` of at most ${LIMIT_MS / 1000} s`}` : ""}</span></li>}
    </ol>
  );
}

export function Stopped({ result, busy, onContinue }: { result: Result; busy: boolean; onContinue: (() => void) | null }) {
  const { stopped } = result;
  if (!stopped) return null;
  return (
    <section className="stopped" role="alert">
      <h2>The review stopped at "{stopped.stage}"</h2>
      <p>{stopped.reason} What was known until then is kept below. This is the statement:</p>
      <pre>{stopped.sql}</pre>
      {stopped.file && <p className="where">{stopped.file}, line {stopped.line}</p>}
      {onContinue && <button disabled={busy} onClick={onContinue}>Continue without it</button>}
    </section>
  );
}

/** What the tool decided by itself, and what only the reader can know. */
export function Questions({ result, busy, onChange }: { result: Result; busy: boolean; onChange: (patch: Partial<Options>) => void }) {
  const { options, owner } = result;
  const [helpers, setHelpers] = useState(options.sessionHelpers.join(", "));
  const [inserts, setInserts] = useState<Record<string, string>>({});
  const answer = (table: string, value: "shared" | "private") => onChange({ answers: { ...options.answers, [table]: value } });
  return (
    <section>
      <h2>What the tool assumed, and what it asks you</h2>
      {owner && (
        <p>
          <label>A row belongs to the customer in the table{" "}
            <select disabled={busy} value={owner.table} onChange={(e) => onChange({ owner: e.target.value })}>{owner.candidates.map((c) => <option key={c.table}>{c.table}</option>)}</select>
          </label>. Reason: {owner.reason}.
        </p>
      )}
      <p><label><input type="checkbox" disabled={busy} checked={result.direct} onChange={(e) => onChange({ direct: e.target.checked })} /> Browsers reach the database directly, so policies matter. Take the tick away if only the server does.</label></p>
      {result.objects.filter((o) => o.asks).map((o) => (
        <p key={o.name}>Nothing leads from <b>{o.name}</b> to {owner?.table}. Is it{" "}
          <button className="quiet" disabled={busy} onClick={() => answer(o.name, "shared")}>shared by everyone</button> or{" "}
          <button className="quiet" disabled={busy} onClick={() => answer(o.name, "private")}>private</button>? Until you answer it counts as not checked.</p>
      ))}
      {Object.entries(options.answers).map(([name, value]) => <p key={name}>You said that <b>{name}</b> is {value}. <button className="quiet" disabled={busy} onClick={() => answer(name, value === "shared" ? "private" : "shared")}>Change to {value === "shared" ? "private" : "shared"}</button></p>)}
      {result.objects.filter((o) => o.unfilled).map((o) => (
        <div key={o.name}>
          <p><b>{o.name}</b> could not be filled. {o.unfilled!.reason}</p>
          <label>Your own INSERT for {o.name}. It runs once for each side, and names in braces become that side's values.
            <textarea rows={3} spellCheck={false} value={inserts[o.name] ?? options.inserts[o.name] ?? o.unfilled!.insert} onChange={(e) => setInserts({ ...inserts, [o.name]: e.target.value })} />
          </label>
          <button className="quiet" disabled={busy} onClick={() => {
            const { [`fill:${o.name}`]: _, ...skip } = options.skip;
            onChange({ skip, inserts: { ...options.inserts, [o.name]: inserts[o.name] ?? options.inserts[o.name] ?? o.unfilled!.insert } });
          }}>Use this INSERT and run again</button>
        </div>
      ))}
      <form onSubmit={(e) => { e.preventDefault(); onChange({ sessionHelpers: helpers.split(/[\s,]+/).filter(Boolean) }); }}>
        <label>Functions that return the session
          <input value={helpers} onChange={(e) => setHelpers(e.target.value)} />
        </label>
        <button className="quiet" disabled={busy}>Use these and run again</button>
      </form>
      {result.failures.length > 0 && <>
        <h3>Statements that did not load: {result.failures.length} of {result.statements}</h3>
        <ul>{result.failures.map((f, i) => <li key={i}><span className="where">{f.file}, line {f.line}</span>: {f.message}{f.affects && <>. Not checked because of it: <b>{f.affects}</b></>}</li>)}</ul>
      </>}
    </section>
  );
}

export function CanGo({ result }: { result: Result }) {
  const { files, exports, packages, tables, lines } = result.unreached;
  const total = files.length + exports.length + packages.length + tables.length;
  return (
    <section id="can-go">
      <h2>What can go</h2>
      {total === 0 && <p>{result.files > result.migrations.length ? "Nothing was found that nothing uses." : "There is no code to read, only a schema."}</p>}
      {files.length > 0 && <><h3>{lines} lines in {files.length} files that no page or route reaches</h3>
        <ul>{files.map((f) => <li key={f.file}><code>{f.file}</code>, {f.lines} lines. {f.reason}</li>)}</ul></>}
      {packages.length > 0 && <><h3>Packages</h3><ul>{packages.map((p) => <li key={p.name}><code>{p.name}</code>. {p.reason}</li>)}</ul></>}
      {tables.length > 0 && <><h3>Tables</h3><ul>{tables.map((t) => <li key={t.name}><code>{t.name}</code>. {t.reason}</li>)}</ul></>}
      {exports.length > 0 && <><h3>Exports</h3><ul>{exports.map((e) => <li key={e.file + e.name}><code>{e.name}</code> in {e.file}, line {e.line}. No other file uses it.</li>)}</ul></>}
    </section>
  );
}

/** Shows the note as text with headings. It knows only the few marks that writeNote uses. */
export function Note({ text }: { text: string }) {
  const inline = (line: string): ReactNode[] => line.split(/(\*\*.+?\*\*|`[^`]+`)/).map((part, i) =>
    part.startsWith("**") ? <b key={i}>{part.slice(2, -2)}</b> : part.startsWith("`") ? <code key={i}>{part.slice(1, -1)}</code> : part);
  return (
    <article className="note">
      {text.trim().split(/\n+/).map((line, i) =>
        line.startsWith("## ") ? <h3 key={i}>{line.slice(3)}</h3> : line.startsWith("# ") ? <h2 key={i}>{line.slice(2)}</h2>
          : <p key={i} className={/^( {3}|- )/.test(line) ? "in" : ""}>{inline(line.replace(/^- /, "• "))}</p>)}
    </article>
  );
}
