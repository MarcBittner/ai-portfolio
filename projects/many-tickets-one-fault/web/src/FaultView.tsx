import { Fragment, useEffect, useRef, useState } from "react";
import * as api from "./api";
import { Steps, Tag } from "./Morning";
import type { Change, Fault, Files, Rehearsal, Report, Suggestion } from "./types";
import { count, reasons, silent, VERDICTS } from "./view";

function save(name: string, text: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  a.download = name;
  a.click();
  URL.revokeObjectURL(a.href);
}

/** Names that do not break at their hyphen. */
const Names = ({ of }: { of: string[] }) => (
  <>{of.map((n, i) => <Fragment key={i}><i className="id">{n}{i < of.length - 1 && ","}</i> </Fragment>)}</>);

function Result({ r, onApply, busy }: { r: Rehearsal; onApply: () => void; busy: boolean }) {
  const good = r.verdict === "safe" || r.verdict === "step";
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    box.current?.scrollIntoView({ block: "nearest" });
  }, []);
  const said = r.lines.filter((l) => l.level !== "ok");
  return (
    <div ref={box} className={`result ${good ? "good" : "no"}`} role="status">
      <h3>{VERDICTS[r.verdict]}</h3>
      {said.length > 0 && <ul className="said">{said.map((l, i) => <li key={i}><code>{l.text}</code> {l.message}</li>)}</ul>}
      {r.verdict !== "not_tested" && <dl>
        {r.broken.length > 0 && <div className="bad"><dt>{r.broken.length}</dt><dd><b>{r.broken.length === 1 ? "device" : "devices"} that
          work now would stop</b>
          {reasons(r).map((x) => <span key={x.why}>{x.why}: <Names of={x.assets} /></span>)}</dd></div>}
        {r.lost_switches.map((s) => <div className="bad" key={s}><dt>!</dt><dd><b>You would lose {s}</b>
          <span>Its management address goes too. Somebody has to walk there with a console cable.</span></dd></div>)}
        {r.opened.map((o) => <div className="bad" key={o.check}><dt>!</dt><dd><b>Opens a path that must stay closed</b>
          <span>{o.check}: <Names of={o.assets} />could reach {o.to} on {o.port}.</span></dd></div>)}
        {r.conflicts.map((c) => <div className="bad" key={c}><dt>!</dt><dd><b>Address conflict</b><span>{c}</span></dd></div>)}
        <div><dt>{r.fixed.length}</dt><dd><b>{r.fixed.length === 1 ? "device works" : "devices work"} again, {count(r.fixed_tickets.length, "ticket")} to
          close</b>{r.fixed.length > 0 && <span><Names of={r.fixed.map((d) => d.asset)} /></span>}</dd></div>
        {r.next_faults.map((n) => <div key={n.title}><dt>{n.devices.length}</dt><dd><b>{n.devices.length === 1 ? "device meets" : "devices meet"} the
          next fault</b><span>{n.title}: <Names of={n.devices} /></span></dd></div>)}
      </dl>}
      {good && r.rollback && <div className="back">
        <h4>Rollback</h4>
        {r.rollback.text && <pre>{r.rollback.text}</pre>}
        <p>{r.rollback.note || (r.rollback.proven ? "Rehearsed as well: it brings back the exact old configuration."
          : "Not proven: check it by hand.")}</p>
      </div>}
      {good && <p className="hint">Tested against these logs and this inventory only. Spanning tree, wireless and the rules inside the
        firewall are not part of the test.</p>}
      {r.verdict !== "not_tested" && <p className="actions">
        {good && <button className="button" disabled={busy} onClick={onApply}>Apply to this copy</button>}
        <button onClick={() => save(`change-${r.target.toLowerCase()}.txt`, r.record)}>Download change record</button>
      </p>}
    </div>
  );
}

export function FaultView({ fault, ticket, report, files, changes, onApplied }: {
  fault: Fault; ticket?: string; report: Report; files: Files; changes: Change[]; onApplied: (c: Change, r: Report) => void;
}) {
  const mine = report.tickets.filter((t) => fault.tickets.includes(t.id));
  const [chosen, setChosen] = useState((mine.find((t) => t.id === ticket) ?? mine[0])?.id);
  const [target, setTarget] = useState(fault.fix?.target ?? report.targets[0]);
  const [text, setText] = useState(fault.fix?.text ?? "");
  const [result, setResult] = useState<Rehearsal | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const trace = mine.find((t) => t.id === chosen)?.trace ?? fault.trace;
  const quiet = fault.devices.filter((d) => !d.ticket);

  const guard = async (work: () => Promise<void>) => {
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy(false);
  };
  const run = (c: Change) => guard(async () => {
    setTarget(c.target);
    setText(c.text);
    setResult(null);
    setResult(await api.rehearse(files, changes, { target: c.target, text: c.text }));
  });
  const edit = (change: () => void) => {
    change();
    setResult(null);
  };
  const isLoaded = (s: Suggestion | null) => s && s.text === text && s.target === target;

  return (
    <>
      <p className="crumb"><a href="#/">Back to this morning</a></p>
      <section className="lead">
        <h1><Tag letter={fault.letter} /> {fault.title}</h1>
        <p className="why">{fault.why}</p>
      </section>
      <div className="columns even">
        <div>
          <section>
            <h2>How far the traffic gets</h2>
            {mine.length > 0 && <div className="chips">{mine.map((t) => (
              <button key={t.id} aria-pressed={t.id === chosen} onClick={() => setChosen(t.id)}>{t.asset}</button>))}</div>}
            {mine.find((t) => t.id === chosen) && <p className="quote">“{mine.find((t) => t.id === chosen)!.text}”</p>}
            {trace && <Steps trace={trace} />}
          </section>
          <section>
            <h2>The lines that prove it</h2>
            {!fault.evidence.length && <p>No line in the files says it directly. The path above shows it.</p>}
            <ul className="proof">{fault.evidence.map((e, i) => (
              <li key={i}><a href={`#/files/${encodeURIComponent(e.file)}:${e.line}`}>{e.file}, line {e.line}</a><pre>{e.text}</pre></li>))}</ul>
          </section>
          {quiet.length > 0 && <section>
            <h2>{count(silent(fault), "device")} stopped, not reported yet</h2>
            <p>{quiet.map((d) => (d.user ? `${d.asset} (${d.user})` : d.asset)).join(", ")}</p>
          </section>}
        </div>
        <section className="bench">
          <h2>Rehearse before you type</h2>
          {fault.fix?.before && <p className="before"><b>Before you start:</b> {fault.fix.before}</p>}
          <div className="choices">
            {fault.shortcut && <button disabled={busy} onClick={() => run(fault.shortcut!)}>Rehearse the usual shortcut</button>}
            {fault.fix && <button disabled={busy} onClick={() => run(fault.fix!)}>Rehearse the suggested fix</button>}
          </div>
          {!fault.fix && <p>There is no command to suggest here. {fault.visit ? "Somebody has to go and look." : ""} You can still
            rehearse your own.</p>}
          <label>Where <select value={target} onChange={(e) => edit(() => setTarget(e.target.value))}>
            {report.targets.map((t) => <option key={t} value={t}>{t === "DHCP" ? "DHCP server (PowerShell)" : t}</option>)}
          </select></label>
          <label>Commands
            <textarea value={text} rows={Math.min(12, Math.max(4, text.split("\n").length + 1))} spellCheck={false}
              autoCapitalize="off" autoCorrect="off"
              onChange={(e) => edit(() => setText(e.target.value))} /></label>
          {isLoaded(fault.fix) && fault.fix!.why && <p className="hint">{fault.fix!.why}</p>}
          {isLoaded(fault.shortcut) && <p className="hint">{fault.shortcut!.why}</p>}
          <button disabled={busy || !text.trim()} onClick={() => run({ target, text })}>Rehearse these commands</button>
          {error && <p className="alert" role="alert">{error}</p>}
          {result && <Result r={result} busy={busy} onApply={() => guard(async () => {
            const change = { target: result.target, text: result.text };
            onApplied(change, await api.apply(files, changes, change));
          })} />}
          {fault.fix?.then && <p className="hint">{fault.fix.then}</p>}
        </section>
      </div>
    </>
  );
}
