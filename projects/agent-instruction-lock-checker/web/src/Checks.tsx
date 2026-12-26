import { useEffect, useState } from "react";
import { call } from "./api";
import type { Repair, Report, Verdict, Work } from "./types";
import { label } from "./view";

interface Props { work: Work; report: Report; picked: string; pick: (id: string) => void; busy: boolean;
  change: (w: Work, what: string, added?: number[]) => Promise<boolean> }

export function Checks(p: Props) {
  const rules = p.report.checks.filter((c) => c.kind !== "goal");
  const goals = p.report.checks.filter((c) => c.kind === "goal");
  return (
    <section>
      <h2>Rules the client gave</h2>
      {rules.map((c) => <Item key={c.id} c={c} {...p} />)}
      {!rules.length && <p className="soft">No rules. Add one below.</p>}
      <h2>What customers must be able to do</h2>
      {goals.map((c) => <Item key={c.id} c={c} {...p} />)}
      {!goals.length && <p className="soft">No requests. Add one below.</p>}
    </section>
  );
}

function Item({ c, ...p }: Props & { c: Verdict }) {
  const open = p.picked === c.id;
  const remove = () => void p.change({ ...p.work, checks: p.work.checks.filter((x) => x.id !== c.id) }, `Removed: ${c.text}.`);
  return (
    <article className={`item ${c.state.replace(" ", "-")} ${open ? "open" : ""}`}>
      <button className="head" aria-expanded={open} onClick={() => p.pick(open ? "" : c.id)}>
        <span>{c.text}</span><em>{label(c)}</em></button>
      {open && <div className="body">
        <p className="soft">Checked as: {c.says}.</p>
        {c.steps.length > 0 && <>
          <p><b>{c.state === "broken" ? "The shortest way to break it:" : "The shortest way there:"}</b></p>
          <ol>{c.steps.map((s, i) => <li key={i}>{s.text} <span className="soft">line {s.line}</span></li>)}</ol></>}
        {c.why && <p>{c.why}</p>}
        {c.state === "holds" && c.kind !== "goal" && <p>No order of steps that the script allows breaks it.</p>}
        {c.state === "broken" && <Repairs id={c.id} {...p} />}
        <button className="link" disabled={p.busy} onClick={remove}>Remove this check</button>
      </div>}
    </article>
  );
}

function Repairs({ id, work, report, busy, change }: Props & { id: string }) {
  const [found, setFound] = useState<Repair[] | null>(null);
  const [error, setError] = useState("");
  const [tries, setTries] = useState(0);
  useEffect(() => {
    let live = true;
    setFound(null); setError("");
    call<Repair[]>("/api/repairs", { work, id }).then((r) => { if (live) setFound(r); }).catch((e: Error) => { if (live) setError(e.message); });
    return () => { live = false; };
  }, [work, id, tries]);
  const name = (x: string) => report.checks.find((c) => c.id === x)?.text ?? x;
  const good = found?.filter((r) => r.works) ?? [];
  if (error) return <p className="error" role="alert">{error} <button onClick={() => setTries(tries + 1)}>Try again</button></p>;
  if (!found) return <p className="soft">Trying repairs…</p>;
  if (!good.length) return <p>{report.checks.find((c) => c.id === id)?.kind === "goal"
    ? "No repair this page knows works here. A rule may forbid what this request needs. Ask the client which of the two counts, then remove the other or edit the script."
    : "No repair this page knows works here. Edit the script on this page and check again."}</p>;
  return (
    <div className="repairs"><p><b>Repairs, each one tried on all checks:</b></p>
      {good.map((r) => <div key={r.label}>
        <button className="go" disabled={busy} onClick={() => void change({ ...work, script: r.script }, `${r.label}.`, r.added.map((a) => a.line))}>{r.label}</button>
        <p>{r.breaks.length ? <b className="warn">But then this fails: {r.breaks.map(name).join("; ")}.</b> : "Nothing else fails."}
          {" "}Changes {r.added.length === 1 ? `line ${r.added[0].line}` : `${r.added.length} lines`}.</p></div>)}
    </div>
  );
}
