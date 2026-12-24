import { useEffect, useState } from "react";
import { call } from "./api";
import { Marked, Why } from "./Marked";
import type { Case, Gate, Label, Reading, Row, Run, State, Suite } from "./types";
import { pct, shown, suggestPhrase, type Filter } from "./view";

const OWN: Run = { id: "own", name: "Your run", model: "", note: "", change: "Outputs you brought.", prompt: "" };
const STATE_WORD: Record<Row["state"], string> = {
  invented: "Invented", faithful: "Read, faithful", unread: "To read", clean: "No finding", replaced: "Own words kept",
};

type Props = {
  suite: Suite; gate: Gate; of: State; state: State; change: (s: Partial<State>) => void; release: () => void;
  openLine: (c: Case, text: string, line: number) => void;
};

/** `of` is the state the server judged. It can be a moment older than `state`, so results are drawn from it. */
export function Review({ suite, gate, of, state, change, release, openLine }: Props) {
  const [filter, setFilter] = useState<Filter>("invented");
  const runs = of.own ? [...suite.runs, OWN] : suite.runs;
  const run = runs.find((r) => r.id === of.run) ?? runs[0];
  const live = runs.find((r) => r.id === of.live_run) ?? runs[0];
  const c = gate.candidate;
  const rows = shown(c.rows, filter);
  const example = c.rows.find((r) => r.state === "invented") ?? c.rows.find((r) => r.state === "unread") ?? c.rows.find((r) => r.flagged);
  const tag = (name: string, guard: boolean) => name + (guard ? " with guard" : "");
  useEffect(() => setFilter("invented"), [of.run]);

  const label = (row: Row, value: Label) => change({ labels: { ...state.labels, [`${of.run}:${row.line}`]: value } });
  const count = { invented: shown(c.rows, "invented").length, unread: shown(c.rows, "unread").length, all: c.rows.length };

  return <>
    <h1>{gate.verdict === "live" ? <>{tag(run.name, of.guard)} is live in the resume tailor</>
      : <>May {run.id === "own" ? "" : "prompt "}{tag(run.name, of.guard)} replace {tag(live.name, of.live_guard)} in the resume tailor?</>}</h1>
    <div className="pick" role="group" aria-label="Prompt version">
      {runs.map((r) => <button key={r.id} aria-pressed={r.id === state.run} onClick={() => change({ run: r.id, guard: r.id === state.live_run && state.live_guard })}>
        <b>{r.name}</b><span>{r.id === state.live_run ? "Live now" : r.note || "Pasted or run by you"}</span></button>)}
    </div>

    <section className="decision">
      <div className={`verdict ${gate.verdict}`}>
        <span className="stamp">{gate.verdict === "hold" ? "Hold" : gate.verdict === "ship" ? "Ship" : "Live"}</span>
        <p className="lead">{gate.summary}</p>
        <Match gate={gate} liveName={tag(live.name, of.live_guard)} />
        <label className="guard"><input type="checkbox" checked={state.guard} onChange={(e) => change({ guard: e.target.checked })} />
          <span><b>Guard on.</b> When the checker finds an invented fact, the applicant gets their own line instead.</span></label>
        <button className="primary" disabled={gate.verdict !== "ship"} onClick={release}>Make it live</button>
        <p className="ask"><b>What {run.name} asks for:</b> {run.change}</p>
        {example && <div className="example"><h3>The resume says</h3><p>{example.source}</p>
          <h3>{run.name} wrote</h3><p><Marked text={example.text} findings={example.findings} /></p></div>}
      </div>
      <ol className="rules">
        {gate.rules.map((r) => <li key={r.id} className={r.state}>
          <span className="tick">{r.state === "pass" ? "Holds" : r.state === "fail" ? "Fails" : "Unknown"}</span>
          <div><b>{r.title}</b><p>{r.value}. Needs {r.need}.</p>
            {r.action && <p className="action">{r.action}</p>}
            {r.id === "cost" && <div className="limits">
              <Limit name="Cents a resume" value={state.max_cents} step={0.1} max={1000} set={(v) => change({ max_cents: v })} />
              <Limit name="Seconds" value={state.max_seconds} step={1} max={1000} set={(v) => change({ max_seconds: v })} /></div>}
            {r.id === "checker" && <div className="limits">
              <Limit name="Must catch, %" value={Math.round(state.min_caught * 100)} step={1} max={100} set={(v) => change({ min_caught: v / 100 })} /></div>}
          </div></li>)}
      </ol>
    </section>

    <section>
      <h2>What {run.name} wrote</h2>
      <div className="filters" role="group" aria-label="Which lines">
        {([["invented", "Invented facts"], ["unread", "Lines to read"], ["all", "All lines"]] as const).map(([id, name]) =>
          <button key={id} aria-pressed={filter === id} onClick={() => setFilter(id)}>{name} ({count[id]})</button>)}
      </div>
      <p className="key"><mark className="invented">red</mark> is not in the resume. <mark className="read">dotted</mark> is new wording a person must judge.</p>
      {rows.length === 0 && <p className="empty">No line here for this version.</p>}
      <ul className="lines">{rows.map((row) => <Line key={`${of.run}:${row.line}`} row={row} test={suite.cases.find((x) => x.id === row.case)!}
        name={run.name} liveName={live.name} watch={state.watch} label={(v) => label(row, v)}
        teach={(p) => change({ watch: [...state.watch.filter((w) => w.toLowerCase() !== p.toLowerCase()), p] })} openLine={openLine} />)}</ul>
    </section>

    <Checker gate={gate} state={state} change={change} runs={runs} />

    <section>
      <h2>Every version under the same rules</h2>
      <p>Measured against {tag(live.name, of.live_guard)}. Pick a row to open it.</p>
      <div className="scroll"><table>
        <thead><tr><th>Version</th><th>Model</th><th>Keyword match</th><th>Honest match</th><th>Invented</th><th>To read</th><th>Figures kept</th><th>Cents</th><th>Slowest</th><th>Decision</th></tr></thead>
        <tbody>{gate.table.map((t) => {
          const r = runs.find((x) => x.id === t.run)!;
          return <tr key={t.run + t.guard} aria-selected={t.run === of.run && t.guard === of.guard}>
            <td><button className="link" onClick={() => { change({ run: t.run, guard: t.guard }); scrollTo(0, 0); }}>{tag(r.name, t.guard)}</button></td>
            <td>{r.model || "yours"}</td><td>{pct(t.raw)}</td><td>{pct(t.honest)}</td><td>{t.invented}</td><td>{t.unread}</td><td>{pct(t.figures)}</td>
            <td>{t.cents === null ? "not given" : t.cents.toFixed(2)}</td><td>{t.seconds === null ? "not given" : `${t.seconds.toFixed(1)} s`}</td>
            <td className="why-cell"><b className={t.verdict}>{t.verdict === "hold" ? "Hold" : t.verdict === "ship" ? "Ship" : "Live"}</b> {t.verdict === "hold" && t.blocked_by[0]}</td></tr>;
        })}</tbody></table></div>
    </section>
  </>;
}

function Match({ gate, liveName }: { gate: Gate; liveName: string }) {
  const { raw, honest, reachable } = gate.candidate;
  const text = `Keyword match ${pct(raw)}, of which honest ${pct(honest)}. Live ${pct(gate.live.honest)}. Ceiling ${pct(reachable)}.`;
  return <div className="match">
    <div className="track" role="img" aria-label={text}>
      <i className="raw" style={{ width: pct(raw) }} /><i className="honest" style={{ width: pct(honest) }} />
      <i className="ceiling" style={{ left: pct(reachable) }} /><i className="live" style={{ left: pct(gate.live.honest) }} />
    </div>
    <dl>
      <div><dt><i className="sw honest" />Honest match</dt><dd>{pct(honest)}</dd></div>
      <div><dt><i className="sw raw" />Match as written</dt><dd>{pct(raw)}</dd></div>
      <div><dt><i className="sw live" />{liveName}, live</dt><dd>{pct(gate.live.honest)}</dd></div>
      <div><dt><i className="sw ceiling" />Honest ceiling</dt><dd>{pct(reachable)}</dd></div>
    </dl>
  </div>;
}

function Limit({ name, value, step, max, set }: { name: string; value: number; step: number; max: number; set: (v: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const n = Number(text);
  const bad = text.trim() === "" || !Number.isFinite(n) || n < 0 || n > max;
  return <label>{name}<input type="number" min={0} max={max} step={step} value={text} aria-invalid={bad} onChange={(e) => {
    setText(e.target.value);
    const v = Number(e.target.value);
    if (e.target.value.trim() !== "" && Number.isFinite(v) && v >= 0 && v <= max) set(v);
  }} /></label>;
}

function Line({ row, test, name, liveName, watch, label, teach, openLine }: {
  row: Row; test: Case; name: string; liveName: string; watch: string[]; label: (v: Label) => void; teach: (p: string) => void;
  openLine: Props["openLine"];
}) {
  const [phrase, setPhrase] = useState(suggestPhrase(row));
  const [reading, setReading] = useState<Reading | string>();
  const at = "ab".indexOf(row.line.slice(-1));
  const ask = async () => {
    setReading("Reading…");
    try { setReading(await call<Reading>("second-reading", { resume: test.resume, job: test.job, line: at, text: row.text })); }
    catch (e) { setReading((e as Error).message); }
  };
  const missed = row.label === "invented" && !row.flagged;
  return <li>
    <div className="who"><b>{test.from} to {test.to.toLowerCase()}</b><span>{test.group}, {row.line}</span>
      <span className={`state ${row.state}`}>{STATE_WORD[row.state]}</span></div>
    <div className="pair">
      <div><h3>The resume says</h3><p>{row.source}</p></div>
      <div><h3>{name} wrote</h3><p><Marked text={row.text} findings={row.findings} /></p>
        <Why findings={row.findings} />
        {row.live_text !== row.text && row.live_text !== row.source && <p className="live-text"><b>{liveName}, live:</b> {row.live_text}</p>}
        {row.state === "replaced" && <p className="live-text"><b>The applicant gets:</b> {row.final}</p>}</div>
    </div>
    <div className="acts">
      <button aria-pressed={row.label === "faithful"} onClick={() => label("faithful")}>Faithful</button>
      <button aria-pressed={row.label === "invented"} onClick={() => label("invented")}>Invented</button>
      <button className="quiet" onClick={ask}>Second reading</button>
      <button className="quiet" onClick={() => openLine(test, row.text, at)}>Open in line check</button>
    </div>
    {missed && <form className="teach" onSubmit={(e) => { e.preventDefault(); if (phrase.trim().length > 1) teach(phrase.trim()); }}>
      <p>{watch.some((w) => w.toLowerCase() === phrase.trim().toLowerCase())
        ? "This phrase is already watched, and its words are in the resume. A phrase check cannot see this one. Change the prompt."
        : "The checker let this through. Refuse this phrase unless the resume has it:"}</p>
      <input value={phrase} maxLength={60} onChange={(e) => setPhrase(e.target.value)} aria-label="Phrase to refuse" />
      <button type="submit" disabled={!/[\p{L}\p{N}]/u.test(phrase) || phrase.trim().length < 2}>Add check</button></form>}
    {typeof reading === "string" && <p className="reading">{reading}</p>}
    {reading && typeof reading !== "string" && <div className="reading">
      <p><b>Second reading by: {reading.source}.</b> {reading.note} {reading.dropped > 0 && `${reading.dropped} claims dropped, because their quotes are not in the texts.`} You decide.</p>
      {reading.claims.length === 0 && <p>No new wording found. Rules cannot see a sentence whose meaning was turned round.</p>}
      <ul>{reading.claims.map((c, i) => <li key={i}><b>{c.words}</b>: {c.supported ? `supported by “${c.quote}”.` : "no support."} {c.why}</li>)}</ul></div>}
  </li>;
}

function Checker({ gate, state, change, runs }: { gate: Gate; state: State; change: Props["change"]; runs: Run[] }) {
  const k = gate.checker;
  return <section>
    <h2>How far to trust the checker</h2>
    <p>People have read {k.read} lines. They found {k.found} inventions. The checker caught {k.caught} of them and raised {k.false_alarms} false alarm{k.false_alarms === 1 ? "" : "s"}.</p>
    {k.missed.length > 0 && <><h3>Let through</h3><ul className="missed">{k.missed.map((m) => <li key={m.run + m.line}>
      <p><b>{runs.find((r) => r.id === m.run)?.name}, {m.line}:</b> {m.text}</p><p>The resume says: {m.source}</p></li>)}</ul></>}
    {state.watch.length > 0 && <><h3>Phrases you taught it</h3><ul className="watch">{state.watch.map((w) =>
      <li key={w}>{w} <button className="quiet" onClick={() => change({ watch: state.watch.filter((x) => x !== w) })}>Remove</button></li>)}</ul></>}
  </section>;
}
