import { Fragment, useState } from "react";
import type { Case, Check, Review, Ruling } from "./types";
import { canRule, cell, mark, money, quiet } from "./view";

type Props = { review: Review; checks: Check[]; before: Record<string, number>; picked: string; onPick: (id: string) => void };

/** Lets long names break after an underscore instead of widening the column. */
const Name = ({ text }: { text: string }) => <>{text.split("_").map((p, i) => <Fragment key={i}>{i > 0 && <>_<wbr /></>}{p}</Fragment>)}</>;

export function Cases({ review, checks, before, picked, onPick }: Props) {
  const [all, setAll] = useState(false);
  const runs = review.cases.filter((c) => c.kind === "run");
  const probes = review.cases.filter((c) => c.kind === "probe");
  const folded = probes.filter(quiet);
  const shown = all ? probes : probes.filter((c) => !quiet(c));

  const row = (c: Case) => {
    const m = mark(c), was = before[c.id];
    return (
      <tr key={c.id} className={c.id === picked ? "on" : ""} onClick={() => onPick(c.id)}>
        <th scope="row"><button className="link" aria-pressed={c.id === picked}><Name text={c.label} /></button></th>
        <td>{c.agent ?? ""}</td>
        <td className="num">{was !== undefined && was !== c.reward && <s>{money(was)}</s>} {money(c.reward)}</td>
        <td><span className={`mark ${m.tone}`}>{m.text}</span></td>
        {checks.map((k) => <td key={k.id} className={`tick ${c.results[k.id] ? "yes" : "no"}`}>
          <span role="img" aria-label={c.results[k.id] ? "passed" : "failed"}>{c.results[k.id] ? "✓" : "✕"}</span></td>)}
      </tr>
    );
  };

  return (
    <div>
      <div className="scroll">
        <table className="cases">
          <thead><tr>
            <th>Run</th><th>Agent</th><th className="num">Reward</th><th>Reward check</th>
            {checks.map((c) => <th key={c.id} className="check" title={c.sql}><Name text={c.id} />{c.kind === "guard" && <small> guard</small>}</th>)}
          </tr></thead>
          <tbody>{runs.map(row)}</tbody>
          <tbody>
            <tr className="divider"><th colSpan={4 + checks.length}>Probes</th></tr>
            {shown.map(row)}
          </tbody>
        </table>
      </div>
      {folded.length > 0 && <button onClick={() => setAll(!all)}>
        {all ? "Hide" : "Show"} {folded.length} probe{folded.length === 1 ? "" : "s"} scored correctly</button>}
    </div>
  );
}

const STATUS = { read: "", wrote: "", refused: "Agent's mistake", environment: "Environment failed" };

export function Detail({ c, checks, onRule }: { c: Case; checks: Check[]; onRule: (r: Ruling | null) => void }) {
  const m = mark(c);
  const failed = checks.filter((k) => c.results[k.id] === false);
  return (
    <article>
      <h3>{c.label}{c.agent && `, ${c.agent}`} <span className={`mark ${m.tone}`}>{m.text}</span></h3>
      <p>{c.basis} {failed.length > 0 ? `Fails ${failed.map((k) => k.id).join(", ")}.` : "Passes every check."} Reward {money(c.reward)}.</p>
      {canRule(c) && <p className="acts">
        {(["pass", "fail"] as const).map((r) => (
          <button key={r} aria-pressed={c.ruled && c.truth === r} onClick={() => onRule(r)}>{r === "pass" ? "Should be paid" : "Should be refused"}</button>
        ))}
        {c.ruled && <button className="link" onClick={() => onRule(null)}>Clear ruling</button>}
      </p>}

      <h4>End state against the reference</h4>
      {c.lines.length === 0 ? <p className="muted">Nothing in the database changed, in this run or in the reference.</p> : (
        <div className="scroll"><table className="state">
          <thead><tr><th>Where</th><th>Reference</th><th>{c.kind === "run" ? "This run" : "This probe"}</th></tr></thead>
          <tbody>{c.lines.map((l, i) => (
            <tr key={i} className={l.same ? "" : "off"}>
              <td>{l.where}{l.start !== null && l.start !== undefined && <small> was {l.start}</small>}</td>
              <td>{cell(l.want)}</td>
              <td>{cell(l.got)}{!l.same && <b> differs</b>}</td>
            </tr>
          ))}</tbody>
        </table></div>
      )}

      <h4>{c.kind === "run" ? "What the agent did" : "What the probe did"}</h4>
      {c.steps.length === 0 && <p className="muted">No tool calls.</p>}
      <ol className="steps">{c.steps.map((s, i) => (
        <li key={i} className={s.status}>
          <code>{s.tool}({Object.entries(s.args).map(([k, v]) => `${k}: ${cell(v)}`).join(", ")})</code>
          <span>{STATUS[s.status] && <b>{STATUS[s.status]}: </b>}{s.result}</span>
        </li>
      ))}</ol>
      {c.answer !== null && <p>Final answer: {c.answer}</p>}
    </article>
  );
}
