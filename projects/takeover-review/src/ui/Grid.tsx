import { Fragment } from "react";
import type { Finding, ObjectResult, QueryResult, Result, State } from "../core/types.ts";

const WORDS: Record<State | "unread", [mark: string, words: string]> = {
  reached: ["●", "reached"], apart: ["✓", "kept apart"], unchecked: ["?", "not checked"], unread: ["?", "not read"],
  nobody: ["–", "nobody can do this"], shared: ["=", "shared"], none: ["", "does not apply"],
};
export function Status({ state }: { state: State | "unread" }) {
  const [mark, words] = WORDS[state];
  return <span className={`state ${state}`}>{mark && <b aria-hidden="true">{mark}</b>} {words}</span>;
}

export type Pick = { kind: "cell"; object: string; type: ObjectResult["kind"]; key: string } | { kind: "query"; file: string; nth: number };
const COLUMNS = ["anon.read", "anon.change", "member.read", "member.change", "member.add", "member.delete"];
const GROUPS = [["table", "Tables"], ["view", "Views"], ["function", "Functions that a browser can call"]] as const;

export function Grid({ result, picked, onPick }: { result: Result; picked: Pick | null; onPick: (pick: Pick) => void }) {
  const label = (result.owner?.label ?? "customer").toLowerCase();
  return (
    <div className="scroll" tabIndex={0} role="region" aria-label="What was reached">
      <table className="grid">
        <thead>
          <tr><th rowSpan={2} scope="col">Name</th><th colSpan={2} scope="colgroup">no login</th><th colSpan={4} scope="colgroup">member of another {label}</th></tr>
          <tr>{COLUMNS.map((key) => <th key={key} scope="col">{key.split(".")[1]}</th>)}</tr>
        </thead>
        {GROUPS.map(([kind, title]) => {
          const objects = result.objects.filter((o) => o.kind === kind);
          return objects.length > 0 && (
            <tbody key={kind}>
              {kind !== "table" && <tr className="group"><th colSpan={7} scope="colgroup">{title}</th></tr>}
              {objects.map((object) => (
                <tr key={object.name}>
                  <th scope="row">{object.name}</th>
                  {COLUMNS.map((key) => {
                    const { state } = object.cells[key]!;
                    const on = picked?.kind === "cell" && picked.object === object.name && picked.type === kind && picked.key === key;
                    return (
                      <td key={key}>
                        {state === "none" ? <Status state={state} />
                          : <button className={`cell ${on ? "on" : ""}`} aria-label={`${object.name}, ${key.replace(".", " ").replace("anon", "no login")}: ${WORDS[state][1]}`} onClick={() => onPick({ kind: "cell", object: object.name, type: kind, key })}><Status state={state} /></button>}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          );
        })}
      </table>
    </div>
  );
}

/** Every place that was reached, by name, so that nobody has to look for the red cells. */
export function Reached({ result, onPick }: { result: Result; onPick: (pick: Pick) => void }) {
  if (!result.findings.length) return null;
  const pick = (f: Finding): Pick => f.kind === "query"
    ? { kind: "query", file: f.object, nth: nthInFile(result.queries, result.queries.find((q) => `query:${q.id}` === f.id)!) }
    : { kind: "cell", object: f.object, type: f.kind, key: f.ways[0]! };
  return (
    <p className="places">Open a proof:{" "}
      {result.findings.map((f) => <button key={f.id} className="link" title={f.sees} onClick={() => onPick(pick(f))}>{f.object}</button>)}
    </p>
  );
}

const Path = ({ file }: { file: string }) => <>{file.split("/").map((part, i) => <Fragment key={i}>{i > 0 && <>/<wbr /></>}{part}</Fragment>)}</>;

export const nthInFile = (queries: QueryResult[], query: QueryResult): number => queries.filter((q) => q.file === query.file).indexOf(query);

export function Queries({ result, picked, onPick }: { result: Result; picked: Pick | null; onPick: (pick: Pick) => void }) {
  if (!result.queries.length) return <p>No SQL was found in server code.</p>;
  return (
    <div className="scroll" tabIndex={0} role="region" aria-label="SQL in the server code">
      <table className="queries">
        <thead><tr><th scope="col">Where</th><th scope="col">Result</th><th scope="col">Why</th></tr></thead>
        <tbody>
          {result.queries.map((query) => {
            const nth = nthInFile(result.queries, query);
            const on = picked?.kind === "query" && picked.file === query.file && picked.nth === nth;
            return (
              <tr key={query.id}>
                <th scope="row"><button className={`link ${on ? "on" : ""}`} onClick={() => onPick({ kind: "query", file: query.file, nth })}><Path file={query.file} />, line {query.line}</button></th>
                <td><Status state={query.state} /></td>
                <td>{query.reason || "A row of the other side came back."}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
