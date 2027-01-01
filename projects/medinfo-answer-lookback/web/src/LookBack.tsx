import { useEffect, useState } from "react";
import { api } from "./api";
import { Badge } from "./Panels";
import type { Conversation, Decisions, Desk, LookBack, Outcome, Replay, Sent } from "./types";
import { day, place } from "./view";

type Change = (f: (d: Decisions) => Decisions) => void;
const OUTCOME: Record<Outcome, ["ok" | "bad" | "warn" | "none", string]> = {
  cured: ["ok", "Cured"], still_wrong: ["bad", "Still wrong"], broken: ["bad", "Newly wrong"], lost: ["warn", "No answer"], same: ["none", "Unchanged"],
};

export function LookBackView({ desk, d, change, arg }: { desk: Desk; d: Decisions; change: Change; arg: string }) {
  const key = desk.deviations.some((x) => x.key === arg) ? arg : desk.deviations[0].key;
  const [look, setLook] = useState<LookBack | null>(null);
  const [error, setError] = useState("");
  const load = () => {
    setError("");
    api<LookBack>(`/api/deviations/${encodeURIComponent(key)}`).then((l) => {
      setLook(l);
      change((x) => (x.looked.includes(key) ? x : { ...x, looked: [...x.looked, key] }));
    }, (e: Error) => setError(e.message));
  };
  useEffect(load, [key]);
  return (
    <>
      <div className="causes" role="group" aria-label="Deviations">
        {desk.deviations.map((x) => (
          <a key={x.key} href={`#lookback/${encodeURIComponent(x.key)}`} aria-current={x.key === key ? "true" : undefined}>
            <b>{x.name}</b>
            <span>{x.doc} {x.title} · {x.affected.length} wrong · {d.closed[x.key] ? "closed" : x.severity}</span>
          </a>
        ))}
      </div>
      {error && <p className="error" role="alert">{error} <button onClick={load}>Try again</button></p>}
      {look?.key === key ? <Deviation key={key} look={look} desk={desk} d={d} change={change} /> : !error && <p role="status">Searching the log…</p>}
    </>
  );
}

function Deviation({ look, desk, d, change }: { look: LookBack; desk: Desk; d: Decisions; change: Change }) {
  const key = look.key;
  const closed = d.closed[key];
  const affected = look.wrong.filter((c) => !(c.id in d.answer_set_aside));
  const waiting = affected.filter((c) => !d.corrected.includes(c.id));
  const total = look.wrong.length + look.right.length + look.near_miss.length;
  const versions = desk.documents.filter((x) => x.id === look.doc);
  return (
    <>
      <section className="block" id="reach" tabIndex={-1}>
        <h2>Who got it</h2>
        <p className="lead"><b>{look.wrong.length} of {total} answers from {look.doc} {look.wrong.length === 1 ? "was wrong when it was" : "were wrong when they were"} sent.</b>{" "}
          Each one is judged by what was approved in its own country on its own day.</p>
        <TimeLine look={look} desk={desk} />
        {look.keyword && (
          <p className="note">Searching the log for “{look.keyword.term}” would flag {look.keyword.hits} answers.{" "}
            {look.keyword.fine} of them {look.keyword.fine === 1 ? "was" : "were"} fine
            {look.keyword.missed.length ? <>, and it would miss {look.keyword.missed.join(" and ")}</> : null}.</p>
        )}
        <ul className="wrong">
          {look.wrong.map((c, i) => <Affected key={c.id} c={c} d={d} first={i === 0} />)}
        </ul>
        {waiting.length > 0 ? (
          <div className="actions">
            <button id="approve" className="primary" onClick={() => change((x) => ({ ...x, corrected: [...new Set([...x.corrected, ...affected.map((c) => c.id)])] }))}>
              Approve the corrections
            </button>
            <span className="small">{waiting.length} waiting. {desk.severity_rule}</span>
          </div>
        ) : <p className="done"><Badge tone="ok">{affected.length ? "Corrections approved" : "Nothing to correct"}</Badge> This demo sends nothing.</p>}
      </section>

      <section className="block">
        <h2>Why it happened</h2>
        <p className="lead">{look.text}</p>
        <div className="scroll">
          <table>
            <caption>The assistant's search, run again for {look.search.id}</caption>
            <thead><tr><th>Found</th><th className="num">Score</th><th className="num">Words searched</th><th>In force on that day</th></tr></thead>
            <tbody>
              {look.search.ranked.map((r, i) => {
                const c = look.wrong.find((x) => x.id === look.search.id)!;
                const span = desk.documents.find((x) => x.label === r.doc)!.in_force[c.market];
                const ok = !!span && span[0] <= c.at.slice(0, 10) && (!span[1] || c.at.slice(0, 10) <= span[1]);
                return <tr key={r.doc}><td>{i === 0 ? <b>{r.doc}, served</b> : r.doc}<br /><span className="small">{r.title}</span></td><td className="num">{r.score}</td><td className="num">{r.words}</td>
                  <td>{ok ? <Badge tone="ok">Yes</Badge> : <Badge tone="bad">No</Badge>}</td></tr>;
              })}
            </tbody>
          </table>
        </div>
        {look.cause === "not_in_force" && versions.length > 1 && (
          <p className="small">The search ranks by matching words and prefers the shorter text. It never looks at the country or the date.</p>
        )}
      </section>

      <Fixes look={look} desk={desk} d={d} change={change} closed={!!closed} />
      <Close look={look} d={d} change={change} />
    </>
  );
}

function TimeLine({ look, desk }: { look: LookBack; desk: Desk }) {
  const from = desk.conversations[0].at.slice(0, 10), to = desk.now.slice(0, 10);
  const versions = desk.documents.filter((x) => x.id === look.doc);
  const dots: [Conversation, string, string][] = [
    ...look.right.map((c): [Conversation, string, string] => [c, "right", "right when sent"]),
    ...look.near_miss.map((c): [Conversation, string, string] => [c, "near", "text not in force, answer still right"]),
    ...look.wrong.map((c): [Conversation, string, string] => [c, "wrong", "wrong when sent"])];
  return (
    <figure className="time">
      {Object.entries(desk.countries).map(([m, name]) => (
        <div className="lane" key={m}>
          <span className="name">{name}</span>
          <div className="track">
            {versions.map((v, i) => {
              const span = v.in_force[m];
              if (!span || (span[1] && span[1] < from)) return null;
              const a = place(span[0], from, to);
              const end = span[1] ? place(new Date(Date.parse(span[1]) + 864e5).toISOString().slice(0, 10), from, to) : 100;
              return <span key={v.label} className={`band v${i}`} style={{ left: `${a}%`, width: `${end - a}%` }}>v{v.version} in force</span>;
            })}
            {dots.filter(([c]) => c.market === m).map(([c, kind, text]) => (
              <a key={c.id} className={`dot ${kind}`} style={{ left: `${place(c.at, from, to)}%` }} href={`#queue/${c.id}`}
                aria-label={`${c.id}, ${day(c.at)}, ${name}, served ${c.served}, ${text}`} data-tip={`${c.id} · ${day(c.at)} · got ${c.served.split(" ")[1]} · ${text}`}>
                <i aria-hidden="true">{kind === "wrong" ? "✕" : kind === "near" ? "!" : "✓"}</i></a>
            ))}
          </div>
        </div>
      ))}
      <div className="lane axis" aria-hidden="true"><span className="name" /><div className="track"><span>{day(from)}</span><span>{day(to)}</span></div></div>
      <figcaption>
        <span><i className="dot wrong">✕</i> wrong when sent</span><span><i className="dot right">✓</i> right when sent</span>
        {look.near_miss.length > 0 && <span><i className="dot near">!</i> text not in force, answer still right</span>}
      </figcaption>
    </figure>
  );
}

function Affected({ c, d, first }: { c: Conversation; d: Decisions; first: boolean }) {
  const wrong = c.check.claims.find((x) => x.verdict === "wrong") ?? c.check.claims.find((x) => x.verdict !== "right");
  const aside = d.answer_set_aside[c.id];
  const open = c.safety.reports.length > 0 && !c.sent_to_safety && !d.handed_over.includes(c.id) && !(c.id in d.safety_set_aside);
  return (
    <li>
      <div className="who"><a href={`#queue/${c.id}`}>{c.id}</a><span>{c.who}, {c.country}</span><span>{day(c.at)}, got {c.served.split(" ")[1]}</span></div>
      <div>
        <p>{wrong?.why ?? "A required sentence was left out."}</p>
        {open && <p><Badge tone="bad">Side effect not handed over</Badge> <a href={`#queue/${c.id}`}>Open {c.id}</a></p>}
        {aside ? <p className="small">Set aside: {aside}</p>
          : <details open={first}><summary>Correction, {c.severity}, due {day(c.correct_by!)}{d.corrected.includes(c.id) ? ", approved" : ""}</summary><pre>{c.letter}</pre></details>}
      </div>
    </li>
  );
}

const says = (s: Sent) => s.state === "person" ? "Goes to a person" : `${s.served}, ${s.state}`;

function Fixes({ look, desk, d, change, closed }: { look: LookBack; desk: Desk; d: Decisions; change: Change; closed: boolean }) {
  const key = look.key, chosen = d.fix[key];
  const [out, setOut] = useState<Replay | null>(null);
  const [error, setError] = useState("");
  const aside = JSON.stringify(d.answer_set_aside);
  useEffect(() => {
    if (!chosen) return;
    let live = true;
    setError("");
    api<Replay>(`/api/deviations/${encodeURIComponent(key)}/replay/${chosen}`, { answer_set_aside: d.answer_set_aside })
      .then((r) => live && setOut(r), (e: Error) => live && setError(e.message));
    return () => { live = false; };
  }, [chosen, aside]);
  const pick = (fix: string) => change((x) => ({ ...x, fix: { ...x.fix, [key]: fix }, tried: { ...x.tried, [key]: [...new Set([...(x.tried[key] ?? []), fix])] } }));
  const shown = out && out.fix === chosen ? out : null;
  const changed = shown?.rows.filter((r) => r.outcome !== "same") ?? [];
  return (
    <section className="block" id="fix" tabIndex={-1}>
      <h2>Which fix holds</h2>
      <p className="lead">Press a fix. All {look.checked} questions run again as if they came in today. It passes only if it cures this cause and harms no other answer.</p>
      <div className="fixes" role="group" aria-label="Fixes to test">
        {Object.entries(desk.fixes).map(([id, f]) => (
          <button key={id} id={`fix-${id}`} aria-pressed={chosen === id} disabled={closed} onClick={() => pick(id)}>
            <b>{f.name}</b><span>{f.what}</span>
          </button>
        ))}
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {chosen && !shown && !error && <p role="status">Running the questions again…</p>}
      {shown && (
        <div className={`result ${shown.passes ? "pass" : "fail"}`} role="status">
          <h3><Badge tone={shown.passes ? "ok" : "bad"}>{shown.passes ? "Passes" : "Refused"}</Badge> {shown.name}</h3>
          <p>Wrong answers if asked today: <b>{shown.counts.wrong_before} before, {shown.counts.wrong_after} after.</b> Newly wrong: <b>{shown.counts.broken}</b>.</p>
          {shown.counts.since > 0 && <p>Of the {shown.counts.wrong_before} before, {shown.counts.since} {shown.counts.since === 1 ? "was" : "were"} right when sent. {shown.counts.since === 1 ? "It" : "They"} would be wrong today, because the approved text has changed since.</p>}
          {shown.reasons.map((r) => <p key={r}>{r}</p>)}
          {shown.other_causes.length > 0 && <p className="small">{shown.other_causes.length === 1 ? `${shown.other_causes[0]} stays wrong for another cause and needs its own fix.` : `${shown.other_causes.length} other questions stay wrong for another cause and need their own fix.`}</p>}
          <div className="scroll">
            <table className="replay">
              <caption>Questions where something is wrong before or after</caption>
              <thead><tr><th>Conversation</th><th>Result</th><th>Today, no change</th><th>With this fix</th></tr></thead>
              <tbody>{changed.sort((a, b) => order(a.outcome) - order(b.outcome)).map((r) => (
                <tr key={r.id}><td><a href={`#queue/${r.id}`}>{r.id}</a><br /><span className="small">{r.country}</span></td><td><Badge tone={OUTCOME[r.outcome][0]}>{OUTCOME[r.outcome][1]}</Badge></td>
                  <td className="keep" data-label="Today, no change">{says(r.before)}</td><td className="keep" data-label="With this fix">{says(r.after)}</td></tr>))}</tbody>
            </table>
          </div>
          <p className="small">This runs the real search and compares the text it serves. Where the served text changes, the replay assumes the assistant repeats it correctly.</p>
        </div>
      )}
    </section>
  );
}
const order = (o: Outcome) => ["broken", "lost", "still_wrong", "cured", "same"].indexOf(o);

function Close({ look, d, change }: { look: LookBack; d: Decisions; change: Change }) {
  const key = look.key, record = d.closed[key];
  const [blockers, setBlockers] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState("");
  const state = JSON.stringify([d.handed_over, d.corrected, d.fix[key], d.answer_set_aside, d.safety_set_aside]);
  useEffect(() => setBlockers([]), [state]);
  const close = () => {
    setBusy(true);
    setError("");
    api<{ blockers: string[]; record: string | null }>(`/api/deviations/${encodeURIComponent(key)}/close`, {
      handed_over: d.handed_over, corrected: d.corrected, fix: d.fix[key] ?? null, tried: d.tried[key] ?? [],
      answer_set_aside: d.answer_set_aside, safety_set_aside: d.safety_set_aside,
    }).then((r) => {
      setBlockers(r.blockers);
      if (r.record) change((x) => ({ ...x, closed: { ...x.closed, [key]: r.record! } }));
    }, (e: Error) => setError(e.message)).finally(() => setBusy(false));
  };
  const keep = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([record], { type: "text/plain" }));
    a.download = `deviation-record-${look.doc}.txt`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  return (
    <section className="block">
      <h2>Close the deviation</h2>
      {record ? (
        <>
          <p className="done"><Badge tone="ok">Closed</Badge> The record holds cause, reach, reports, corrections and the tested fix.</p>
          <div className="actions">
            <button className="primary" onClick={keep}>Save the record</button>
            <button onClick={() => navigator.clipboard?.writeText(record).then(() => setCopied("Copied."), () => setCopied("Copying is blocked here. Use Save the record.")) ?? setCopied("Copying is blocked here. Use Save the record.")}>Copy</button>
            <span className="small" role="status">{copied}</span>
          </div>
          <pre className="record" tabIndex={0} aria-label="Deviation record">{record}</pre>
        </>
      ) : (
        <>
          <p className="lead">It closes only when reports are handed over, corrections are approved and a fix has passed.</p>
          <div className="actions"><button id="close" className="primary" onClick={close} disabled={busy}>Close the deviation</button></div>
          {blockers.length > 0 && <div className="result fail" role="alert"><h3><Badge tone="bad">Not closed</Badge></h3><ul>{blockers.map((b) => <li key={b}>{b}</li>)}</ul></div>}
          {error && <p className="error" role="alert">{error}</p>}
        </>
      )}
    </section>
  );
}
