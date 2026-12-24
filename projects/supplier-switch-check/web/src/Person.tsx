import { useEffect, useState } from "react";
import { call, type About, type OpenPerson, type Rebuilt, type Run } from "./api";
import { ANSWER, change, dollars, incomeOf, labelIn, REASON, show, steps, USE, type Step } from "./format";

type Side = "left" | "right";
/** A missing income is already said in the line before. */
const because = (reasons: string[]) => { const left = reasons.filter((r) => r !== "no number: average_income"); return left.length ? ` (${left.map((r) => REASON[r] ?? r).join(", ")})` : ""; };
const MOST = 60;

export function Person({ about, run, person, close }: { about: About; run: Run; person: string; close: () => void }) {
  const [data, setData] = useState<OpenPerson | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [name, setName] = useState("average_income");
  const [rebuilt, setRebuilt] = useState<Rebuilt | null>(null);
  const at = `/api/runs/${run.id}/people/${encodeURIComponent(person)}`;
  useEffect(() => { call<OpenPerson>(at).then(setData).catch((e: Error) => setProblem(e.message)); }, [at]);

  if (problem) return <section id="person" className="panel"><p role="alert">{problem}</p></section>;
  if (!data) return <section id="person" className="panel"><p role="status">Opening {person}</p></section>;
  const { left, right } = data.result;
  const suppliers = run.options.kind === "suppliers";
  const names: [string, string] = suppliers ? ["Current supplier", "New supplier"] : [left.definition_version, right.definition_version];
  const label = (n: string) => labelIn(about.definitions, run.options.left, run.options.right, names, n);
  const cause = (id: string) => about.causes[id]?.text ?? id;
  const [a, b] = [left.values[name]!, right.values[name]!];
  const how = data.detail.explain[name];
  const rows = data.detail.rows.filter((r) => name in r.moves && (!how?.causes.length || r.moves[name]!.some((c) => how.causes.includes(c))));

  return (
    <section id="person" className="panel">
      <div className="row spread"><h2>{person}</h2><button className="quiet" onClick={close}>Close</button></div>
      {([["left", left], ["right", right]] as const).map(([s, r], i) => (
        <p key={s}><strong>{names[i]}:</strong> {incomeOf(r.values.average_income!)}, {r.answer === "none" ? "" : "answer "}<strong>{ANSWER[r.answer]}</strong>
          {because(r.reasons)}</p>
      ))}
      {how?.kind === "shares" && a.kind === "number" && b.kind === "number" && <Bar title={label(name)} steps={steps(a.value, b.value, how, names, cause)} />}
      {how?.kind === "vanishes" && (
        <p className="blank">{a.kind === "none" && b.kind === "none" ? `Neither side has a number: ${a.reason}, then ${b.reason}.` : `${b.kind === "none" ? names[1] : names[0]} has no number: ${show(b.kind === "none" ? b : a)}.`}
          {" "}Nothing is estimated in its place. The smallest set of causes behind this: {how.causes.map(cause).join("; ")}.</p>
      )}
      {how?.kind === "together" && <p>These causes only have a number together, so the change cannot be shared out: {how.causes.map(cause).join("; ")}.</p>}
      {!how && <p>{label(name)} is the same on both sides.</p>}
      {rows.length > 0 && <Records name={name} rows={rows.slice(0, MOST)} total={rows.length} names={names} absent={suppliers ? "not there" : "outside the window"} at={at} cause={cause} />}
      {data.detail.rows_left_out > 0 && <p className="note">{data.detail.rows_left_out} more records are not listed.</p>}

      <h3>All numbers of {person}</h3>
      <div className="scroll">
        <table className="stack">
          <thead><tr><th>Number</th><th className="n">{names[0]}</th><th className="n">{names[1]}</th><th className="n">Change</th><th /></tr></thead>
          <tbody>{Object.keys(left.values).map((n) => (
            <tr key={n} className={n === name ? "chosen" : ""}>
              <td>{label(n)}</td><td className="n" data-label={names[0]}>{show(left.values[n]!)}</td><td className="n" data-label={names[1]}>{show(right.values[n]!)}</td>
              <td className="n" data-label="Change">{change(left.values[n]!, right.values[n]!)}</td>
              <td>{data.result.moved.includes(n) && <button className="link" aria-pressed={n === name} onClick={() => setName(n)}>Show causes</button>}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>

      <h3>Records in the files</h3>
      {(["left", "right"] as Side[]).slice(0, suppliers ? 2 : 1).map((s, i) => {
        const [c, f] = [data.result[s].counts, data.files[s]];
        return (
          <details key={s}>
            <summary>{suppliers ? names[i] : "The file"}: {c.used} used, {c.joined} joined, {c.dropped} dropped, {c.not_understood} not understood</summary>
            {data.result[s].problems.map((p) => <p key={p}>{p}.</p>)}
            {data.result[s].not_proven > 0 && <p>{data.result[s].not_proven} records are left out of income or spending by their wording alone: own transfer, not proven.</p>}
            {data.result[s].pay_patterns.map((p) => <p key={p.text}>Pay pattern of {p.text}: {p.pattern === "none" ? "no pattern" : p.pattern}, {p.deposits} deposits, {p.why}.</p>)}
            {f.not_used.length > 0 && <div className="scroll"><table>
              <thead><tr><th>Record</th><th>Outcome</th><th>Why</th><th /></tr></thead>
              <tbody>{f.not_used.slice(0, MOST).map((x) => <tr key={x.ref}><td>{x.ref + 1}</td><td>{x.outcome.replace("_", " ")}</td><td>{x.reason}</td><td><Raw url={`${at}/raw/${s}/${x.ref}`} /></td></tr>)}</tbody>
            </table></div>}
            {f.not_used.length > MOST && <p className="note">{f.not_used.length - MOST} more are not listed.</p>}
          </details>
        );
      })}

      <h3>Stored result</h3>
      <div className="row">
        <button className="quiet" onClick={() => { call<Rebuilt>(`${at}/rebuild`, {}).then(setRebuilt).catch((e: Error) => setProblem(e.message)); }}>Rebuild this result</button>
        {rebuilt && <strong role="status">{rebuilt.same ? "Same hash. The stored raw record gives this result again." : "Another hash. The result cannot be rebuilt from what is stored."}</strong>}
      </div>
      {rebuilt && <div className="scroll"><table>
        <thead><tr><th>Hash of</th><th>Stored</th><th>Rebuilt</th></tr></thead>
        <tbody>{Object.keys(rebuilt.stored).map((k) => <tr key={k}><td>{k.replace("_", " ")}</td><td><code>{rebuilt.stored[k]!.slice(0, 16)}</code></td><td><code>{rebuilt.rebuilt[k]!.slice(0, 16)}</code></td></tr>)}</tbody>
      </table></div>}
    </section>
  );
}

function Bar({ title, steps }: { title: string; steps: Step[] }) {
  const values = steps.flatMap((s) => [s.from, s.to]);
  const [low, high] = [Math.min(0, ...values), Math.max(1, ...values)];
  const place = (v: number) => (100 * (v - low)) / (high - low);
  return (
    <figure className="bar">
      <figcaption>{title}, from old to new</figcaption>
      {steps.map((s, i) => (
        <div key={i} className="step" title={`${s.label}: ${s.text}`}>
          <span>{s.label}</span>
          <span className="track"><span className={s.kind} style={{ left: `${place(Math.min(s.from, s.to))}%`, width: `${place(Math.max(s.from, s.to)) - place(Math.min(s.from, s.to))}%` }} /></span>
          <strong>{s.text}</strong>
        </div>
      ))}
    </figure>
  );
}

function Records({ name, rows, total, names, absent, at, cause }: { name: string; absent: string; rows: OpenPerson["detail"]["rows"]; total: number; names: [string, string]; at: string; cause: (id: string) => string }) {
  const why = (r: (typeof rows)[number]) => r.moves[name]!.map(cause).join("; ");
  const causes = new Set(rows.map(why));
  const counted = (r: (typeof rows)[number]["left"]) => (r ? `${USE[r.use]}, money ${r.direction}, ${r.date}` : absent);
  return (
    <>
      <h3>{total === 1 ? "The record" : `The ${total} records`} that moved it{causes.size === 1 ? `: ${why(rows[0]!)}` : ""}</h3>
      <div className="scroll">
        <table className="stack records">
          <thead><tr><th>Record</th><th className="n">Amount</th><th>{names[0]}</th><th>{names[1]}</th>{causes.size > 1 && <th>Cause</th>}<th>Raw record</th></tr></thead>
          <tbody>{rows.map((r, i) => {
            const one = (r.right ?? r.left)!;
            return (
              <tr key={i}>
                <td>{one.text}</td><td className="n">{dollars(one.cents)}</td><td data-label={names[0]}>{counted(r.left)}</td><td data-label={names[1]}>{counted(r.right)}</td>
                {causes.size > 1 && <td data-label="Cause">{why(r)}</td>}
                <td>{r.right ? <Raw url={`${at}/raw/right/${r.right.ref}`} /> : <Raw url={`${at}/raw/left/${r.left!.ref}`} />}</td>
              </tr>
            );
          })}</tbody>
        </table>
      </div>
      {total > rows.length && <p className="note">{total - rows.length} more are not listed.</p>}
    </>
  );
}

function Raw({ url }: { url: string }) {
  const [text, setText] = useState<string | null>(null);
  const toggle = () => { if (text) setText(null); else call<{ record: unknown }>(url).then((r) => setText(JSON.stringify(r.record, null, 2))).catch((e: Error) => setText(e.message)); };
  return <><button className="link" onClick={toggle}>{text ? "Hide JSON" : "Show JSON"}</button>{text && <pre>{text}</pre>}</>;
}
