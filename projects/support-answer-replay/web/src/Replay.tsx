import { useEffect, useState } from "react";
import { GoalLine, Phone } from "./Phone";
import type { Detail, Repair, Report, Run } from "./types";
import { customers, groups, headline, MEANING, NAMES, pieces, plain, worstRun } from "./view";

export function Text({ text }: { text: string }) {
  return <>{pieces(text).map((p, i) => (p.bold ? <b key={i}>{p.text}</b> : <span key={i}>{p.text}</span>))}</>;
}

export function List({ report, chosen, open }: { report: Report; chosen?: string; open: (id: string) => void }) {
  return (
    <div>
      {groups(report.answers).map((g) => (
        <section key={g.verdict} className={`group v-${g.verdict}`}>
          <h3>{NAMES[g.verdict]} <span className="count">{g.rows.length}</span></h3>
          <p className="muted">{MEANING[g.verdict]}</p>
          {g.rows.map((r) => (
            <button key={r.id} className={`item${r.id === chosen ? " chosen" : ""}`} onClick={() => open(r.id)}
              aria-pressed={r.id === chosen}>
              <span>{r.title}</span>
              <small>{r.id}{(r.version ?? 1) > 1 && `, version ${r.version}`}
                {r.depends_on.length > 0 && `, depends on the ${r.depends_on.join(" and ")}`}</small>
            </button>
          ))}
        </section>
      ))}
    </div>
  );
}

interface Props {
  detail: Detail; repair: Repair | null; busy: boolean; current: string; refusal: string; phoneOpen: boolean;
  setPhoneOpen: (open: boolean) => void; showShorter: boolean; setShowShorter: (show: boolean) => void;
  find: () => void; decide: (d: "approve" | "reject" | "redraft") => void;
}

export function Answer(p: Props) {
  const { detail: d, repair: r } = p;
  const waiting = r?.status === "waiting";
  const [side, setSide] = useState<"old" | "new">("old");
  const [who, setWho] = useState(worstRun(d.runs));
  useEffect(() => setWho(worstRun(d.runs)), [d]);
  useEffect(() => setSide(waiting ? "new" : "old"), [d.answer, r?.id, r?.map_hash, waiting]);
  const showNew = side === "new" && waiting;
  const run: Run | undefined = showNew ? r.runs[Math.max(0, r.runs.findIndex((x) => x.outcome === "reached"))] : d.runs[who];
  const known = new Set(d.steps.map((s) => s.control));
  const oldSteps = [...new Set(d.steps.map((s) => s.text))];
  return (
    <div>
      <button className="quiet narrow" onClick={() => document.querySelector(".item.chosen")?.scrollIntoView({ block: "center" })}>
        Back to the list</button>
      <h2>{d.title}</h2>
      <p><span className={`badge v-${d.verdict}`}>{NAMES[d.verdict]}</span>{" "}
        <span className="muted">{d.answer}, version {d.version}, approved on {d.verified_on}, replayed on {d.build}</span></p>
      <p>{plain(d.explanation)}</p>
      <div className="show">
        <div>
          <button className="quiet narrow" onClick={() => p.setPhoneOpen(!p.phoneOpen)} aria-expanded={p.phoneOpen}>
        {p.phoneOpen ? "Close the phone" : "Show it on the phone"}</button>
      <div className={`phonebox${p.phoneOpen ? " open" : ""}`}>{run && <Phone run={run} name={d.title} />}</div>
        </div>
        <div>
      {waiting && (
        <div className="tabs small" role="group" aria-label="Which steps the phone shows">
          <button aria-pressed={!showNew} onClick={() => setSide("old")}>Old steps</button>
          <button aria-pressed={showNew} onClick={() => setSide("new")}>New steps</button>
        </div>
      )}
      {!showNew && d.depends_on.length > 0 && (
        <div className="tabs small" role="group" aria-label="Customer">
          {customers(d).map((c) => (
            <button key={c.label} aria-pressed={c.index === who ||
              d.depends_on.every((f) => d.runs[c.index].facts[f] === d.runs[who]?.facts[f])}
              onClick={() => setWho(c.index)}>{c.label}</button>
          ))}
        </div>
      )}
      <ol>{(showNew ? r.steps : oldSteps).map((s, i) => (
        <li key={i}><Text text={s} />{showNew && !known.has(r.controls[i]) && <span className="new">new</span>}</li>
      ))}</ol>
          {run && <GoalLine run={run} />}
          {!showNew && <p className="versus">Comparing the words alone:{" "}
        {d.words_only_missing.length === 0
          ? <><b>pass</b>. Every control name in this answer is still somewhere in the app.</>
          : <><b>fail</b>. Not in the app any more: {d.words_only_missing.join(", ")}.</>}</p>}
      {d.verdict !== "works" && !r && <button onClick={p.find} disabled={p.busy}>Find a route that works</button>}
        </div>
      </div>
      {r && !waiting && r.status !== "approved" && (
        <p className="versus">{r.message} The search visited {r.states_visited} states.</p>)}
      {waiting && (
        <div className="card">
          <p><b>Proposed for {r.build}, waiting for a person.</b> {r.message} The replay code walked these steps to the goal.
            The search visited {r.states_visited} states. Steps {r.wording}.</p>
          {r.dropped_notes.length > 0 && <p>The old answer also said: {r.dropped_notes.join(" ")}</p>}
          {r.refused && (
            <details open={p.showShorter} onToggle={(e) => p.setShowShorter(e.currentTarget.open)}>
              <summary>Why not a shorter route?</summary>
              <p>{r.refused.controls.join(" → ")} takes {r.refused.controls.length} steps instead of {r.controls.length}. It
                was refused because it also changes something this answer may not touch:{" "}
                <code>{r.refused.would_change.map(plain).join(", ")}</code>.</p>
            </details>
          )}
          {p.refusal && <p role="alert">{p.refusal}</p>}
          <button onClick={() => p.decide("approve")} disabled={p.busy}>Approve</button>{" "}
          {r.stale && <button onClick={() => p.decide("redraft")} disabled={p.busy}>Replay and draft again</button>}{" "}
          <button className="quiet" onClick={() => p.decide("reject")} disabled={p.busy}>Reject</button>
          <p className="muted">You act as the sample reviewer. Evidence: map {r.map_hash}.</p>
        </div>
      )}
    </div>
  );
}

export function Headline({ report }: { report: Report }) {
  return <p className="headline" role="status">{headline(report)}</p>;
}
