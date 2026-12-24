import type { ReactNode } from "react";
import type { Finding, QueryResult, Result, Row } from "../core/types.ts";
import type { Pick } from "./Grid.tsx";
import { Status } from "./Grid.tsx";

export interface Verdict { fixed: boolean; text: string }
interface Props {
  result: Result;
  picked: Pick;
  query: QueryResult | null;
  finding: Finding | null;
  source: string;
  draft: string;
  verdict: Verdict | null;
  busy: boolean;
  onDraft: (text: string) => void;
  onTry: (text: string) => void;
  onClose: () => void;
}

function Rows({ rows }: { rows: Row[] }) {
  const columns = Object.keys(rows[0] ?? {});
  return (
    <div className="scroll">
      <table>
        <thead><tr>{columns.map((name) => <th key={name} scope="col">{name}</th>)}</tr></thead>
        <tbody>{rows.map((row, i) => <tr key={i}>{columns.map((name) => <td key={name}>{row[name] ?? "null"}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

const Fact = ({ name, children }: { name: string; children: ReactNode }) => <div className="fact"><h4>{name}</h4>{children}</div>;
const tooStrict = (sql: string): string => sql.replace(/(using|with check) \(.*?\)(?= with check|;)/g, "$1 (false)");

export function Panel(props: Props) {
  const { result, picked, query, finding, verdict } = props;
  const label = result.owner?.label ?? "Customer";
  const cell = picked.kind === "cell" ? result.objects.find((o) => o.name === picked.object && o.kind === picked.type)?.cells[picked.key] : null;
  const shown = query ?? cell;
  if (!shown) return null;
  const title = picked.kind === "query" ? `${picked.file}, line ${query?.line}` : `${picked.object}: ${picked.key.startsWith("anon") ? "no login" : `member of another ${label.toLowerCase()}`}, ${picked.key.split(".")[1]}`;
  return (
    <section className="panel" aria-labelledby="proof">
      <button className="quiet close" onClick={props.onClose}>Close</button>
      <h3 id="proof">{title}</h3>
      <p><Status state={shown.state} /></p>
      {shown.reason && <p>{shown.reason}</p>}
      {cell?.own && <p>{label} A reached {cell.own.seen} of {cell.own.of} of its own rows in the same way.</p>}
      {shown.sql && <Fact name="Statement that ran"><pre>{shown.sql}</pre></Fact>}
      {cell && cell.setup.length > 0 && <details><summary>Prepared before it, and rolled back with it</summary><pre>{cell.setup.join(";\n")}</pre></details>}
      {shown.sql && <Fact name="Ran as"><p>{cell ? `Role ${cell.role}, user ${cell.user}.` : "The server's own database user. Policies do not limit it."}</p></Fact>}
      {query && query.values.length > 0 && (
        <Fact name="Where its values come from">
          <ul>{query.values.map((v, i) => (
            <li key={i}><code>{v.expression}</code> {v.origin === "request" ? `comes from the request (${v.from})` : v.origin === "session" ? `comes from the session (${v.from})` : v.origin === "constant" ? "is fixed in the code" : `is unknown: ${v.from}`}{v.used && <>. Used here: <code>{v.used}</code></>}</li>
          ))}</ul>
        </Fact>
      )}
      {shown.rows.length > 0 && <Fact name={`${label} B's ${shown.rows.length === 1 ? "row" : "rows"} that came back or changed`}><Rows rows={shown.rows} /></Fact>}
      {finding?.place && finding.kind !== "query" && (
        <Fact name={shown.state === "reached" ? "What allowed it" : "What allowed it before the fix"}><p>{finding.cause}</p><p className="where">{finding.place.file}, line {finding.place.line}</p><pre>{finding.place.text}</pre></Fact>
      )}
      {picked.kind === "query" && query ? <CodeFix {...props} query={query} label={label} /> : finding && <SqlFix {...props} finding={finding} />}
      {verdict && <p className={`verdict ${verdict.fixed ? "good" : "bad"}`} role="status"><b>{verdict.fixed ? "✓" : "✕"}</b> {verdict.text}</p>}
    </section>
  );
}

function SqlFix({ finding, draft, busy, onDraft, onTry }: Props & { finding: Finding }) {
  if (!finding.fix) return <p>There is no fix that fits every app here. Decide by hand.</p>;
  return (
    <Fact name="Fix">
      {finding.fix.replaces && <pre className="old">{finding.fix.replaces.split("\n").map((line) => `- ${line}`).join("\n")}</pre>}
      <label>New lines, which you can edit
        <textarea className="new" rows={Math.min(12, draft.split("\n").length + 3)} spellCheck={false} value={draft} onChange={(e) => onDraft(e.target.value)} />
      </label>
      <div className="row">
        <button disabled={busy} onClick={() => onTry(draft)}>Apply and run again</button>
        {/ policy /.test(finding.fix.text) && <button className="quiet" disabled={busy} onClick={() => { const strict = tooStrict(finding.fix!.text); onDraft(strict); onTry(strict); }}>Try a fix that locks everyone out</button>}
      </div>
    </Fact>
  );
}

function CodeFix({ query, label, source, draft, busy, finding, onDraft, onTry }: Props & { query: QueryResult; label: string }) {
  const table = query.text.match(/\b(?:from|into|update)\s+([\w.]+)/i)?.[1]?.replace(/ies$/, "y").replace(/s$/, "").replaceAll("_", " ");
  const asked = query.values.filter((v) => v.origin === "request").length;
  return (
    <Fact name="The code, which you can edit">
      <textarea className="new" rows={Math.min(24, source.split("\n").length + 1)} spellCheck={false} aria-label={`Code of ${query.file}`} value={draft} onChange={(e) => onDraft(e.target.value)} />
      <div className="row">
        <button disabled={busy} onClick={() => onTry(draft)}>Run it as {label} A with {label} B's {asked === 1 && table ? `${table} id` : "values"}</button>
        {finding?.fix && draft !== finding.fix.text && <button className="quiet" onClick={() => onDraft(finding.fix!.text)}>Put in the missing comparison</button>}
      </div>
    </Fact>
  );
}
