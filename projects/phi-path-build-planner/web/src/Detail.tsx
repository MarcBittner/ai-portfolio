import { Fragment, useEffect, useState } from "react";
import { tryFixes } from "./api";
import { places, w } from "./logic";
import type { Component, Cost, Design, Finding, Fix, FullHop, Hop, Shown, Tried } from "./types";

const SIGN_IN: Record<string, string> = {
  person: "the person", workload: "the program", shared_key: "a shared key", none: "nobody",
};

function Node({ c, last, broken }: { c?: Component; last: boolean; broken: boolean }) {
  if (!c) return null;
  return (
    <span className={`node${last && broken ? " bad" : ""}`}>
      <b>{c.name}</b>
      <small>
        {c.kind === "person" ? "person" : c.run_by === "us" ? "run by us" : "outside"}, {places(c.runs_in)}
      </small>
    </span>
  );
}

function PathLine({ f, design }: { f: Finding; design: Design }) {
  const part = (id: string) => design.components.find((c) => c.id === id);
  const identity = f.rule === "lost_identity";
  const label = (h: Hop) => (identity ? `signs in as ${SIGN_IN[h.auth]}` : (h.carries.length ? h.carries : h.fields).join(", "));
  return (
    <div className="path">
      {f.path.map((h, i) => {
        const last = i === f.path.length - 1;
        const hot = identity ? h.auth !== "person" : h.carries.length > 0 || last;
        return (
          <Fragment key={i}>
            {i === 0 && <Node c={part(h.from)} last={false} broken={false} />}
            <span className="leg">
            <span className={`arrow${hot ? " hot" : ""}`}>
              <span>{label(h)}</span>
              {last && f.label_wrong && <s>no patient data</s>}
            </span>
            <Node c={part(h.to)} last={last || h.to === f.at} broken={h.to === f.at || (last && !f.path.some((x) => x.to === f.at))} />
            </span>
          </Fragment>
        );
      })}
    </div>
  );
}

function FindingBox({ f, design }: { f: Finding; design: Design }) {
  return (
    <div className="finding">
      <h4>{f.title}</h4>
      <PathLine f={f} design={design} />
      <p>
        {f.text}
        {f.label_wrong && " The team's diagram says this hop carries no patient data. The trace says it does."}
      </p>
      <small className="basis">{f.basis}</small>
    </div>
  );
}

function Hops({ design }: { design: Design }) {
  const name = (id: string) => design.components.find((c) => c.id === id)?.name ?? id;
  const row = (h: FullHop, i: number) => (
    <tr key={i}>
      <td>{name(h.from)}</td>
      <td>{name(h.to)}</td>
      <td data-label="Patient data, traced: " className={h.carries.length ? "hot" : ""}>{h.carries.length ? h.carries.join(", ") : "none"}</td>
      <td data-label="The diagram says: ">{h.team_says || "not stated"}</td>
      <td data-label="Signs in as: ">{SIGN_IN[h.auth]}</td>
    </tr>
  );
  return (
    <div className="scroll">
      <table className="hops">
        <thead>
          <tr><th>From</th><th>To</th><th>Patient data, traced</th><th>The diagram says</th><th>Signs in as</th></tr>
        </thead>
        <tbody>{design.flows.map(row)}</tbody>
      </table>
    </div>
  );
}

type Props = {
  shown: Shown; text: string; fixes: Fix[]; costs: Record<string, Cost>; startOpen: boolean;
  onText: (t: string) => void; onRemove: () => void;
};

export function Detail({ shown, text, fixes, costs, startOpen, onText, onRemove }: Props) {
  const [on, setOn] = useState<string[]>([]);
  const [tried, setTried] = useState<Tried | null>(null);
  const [error, setError] = useState("");
  const [draft, setDraft] = useState(text);
  const [open, setOpen] = useState(startOpen);

  useEffect(() => { setDraft(text); setOn([]); }, [text]);
  useEffect(() => {
    setError("");
    if (!on.length || shown.error) { setTried(null); return; }
    const stop = new AbortController();
    tryFixes(text, on, stop.signal).then(setTried).catch((e) => { if (!stop.signal.aborted) { setTried(null); setError(e.message); } });
    return () => stop.abort();
  }, [on, text, shown.error]);

  const now: Design = tried?.design ?? shown;
  const options = fixes.filter((f) => shown.options?.includes(f.id));
  const own = on.reduce((s, id) => s + costs[id].adopt, 0);
  const build = on.reduce((s, id) => s + costs[id].build, 0);
  const flip = (id: string) => setOn((v) => (v.includes(id) ? v.filter((x) => x !== id) : [...v, id]));

  const editor = (
    <details className="editor" open={open || !!shown.error} onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>Design text: change it or paste your own</summary>
      <label htmlFor="design">What the parts are and what travels between them, as YAML</label>
      <textarea id="design" spellCheck={false} rows={16} value={draft} onChange={(e) => setDraft(e.target.value)} />
      <div className="buttons">
        <button className="main" disabled={draft === text} onClick={() => { setOn([]); onText(draft); }}>Check this design</button>
        <button disabled={draft === text} onClick={() => setDraft(text)}>Undo my changes</button>
        <button onClick={onRemove}>Remove project</button>
      </div>
      <p className="quiet">
        Anything left out counts as the unsafe answer: no agreement, no approval, not split by client.
        A field name the check does not know counts as patient data once the sender has seen any.
      </p>
    </details>
  );

  if (shown.error)
    return (
      <section className="detail" id="detail" aria-label="Selected project">
        <h2>This design cannot be read</h2>
        <p className="error" role="alert">{shown.error}</p>
        {editor}
      </section>
    );

  return (
    <section className="detail" id="detail" aria-label="Selected project">
      <button className="back" onClick={() => document.getElementById("projects")?.scrollIntoView({ behavior: "smooth" })}>
        Back to the projects
      </button>
      <h2>{shown.name}</h2>
      <p className="quiet">
        Serves {shown.clients} employer client{shown.clients === 1 ? "" : "s"}. Patient data must stay in: {places(shown.data_stays_in)}.
      </p>

      {options.length > 0 && (
        <div className="tryout">
          <h3>Try a safeguard. The whole design is checked again.</h3>
          <div className="toggles">
            {options.map((f) => (
              <button key={f.id} aria-pressed={on.includes(f.id)} title={f.what} onClick={() => flip(f.id)}>
                {f.name}
              </button>
            ))}
          </div>
          {on.map((id) => {
            const f = fixes.find((x) => x.id === id)!;
            return <p className="quiet what" key={id}><b>{f.name}.</b> {f.what}</p>;
          })}
          {error && <p className="error" role="alert">{error}</p>}
          {tried && (
            <p className={`result ${now.findings.length ? "still" : "clear"}`} role="status">
              <b>
                Closed {tried.closed.length}. Opened {tried.opened.length}. Still open {now.findings.length}.
              </b>{" "}
              {now.findings.length ? "This design may not go live yet." : "This design may go live."}{" "}
              {w(own)} for this project{build ? `, plus ${w(build)} to build the shared part${on.filter((id) => costs[id].build).length > 1 ? "s" : ""} once` : ""}.
            </p>
          )}
        </div>
      )}

      {tried && tried.opened.length > 0 && <h3 className="opened">New, opened by the safeguard</h3>}
      {tried?.opened.map((f) => <FindingBox key={f.rule + f.at} f={f} design={now} />)}
      {(tried ? tried.left : shown.findings).length > 0 && (
        <h3>{(tried ? tried.left : shown.findings).length} open: stops go-live</h3>
      )}
      {(tried ? tried.left : shown.findings).map((f) => <FindingBox key={f.rule + f.at} f={f} design={now} />)}
      {tried && tried.closed.length > 0 && (
        <ul className="closed">{tried.closed.map((f) => <li key={f.rule + f.at}>Closed at {shown.components.find((c) => c.id === f.at)?.name}: {f.title.toLowerCase()}</li>)}</ul>
      )}
      {!shown.findings.length && <p className="result clear">The check found nothing that stops this design.</p>}
      {shown.unknown_fields.length > 0 && (
        <p className="quiet">Field names the check does not know: {shown.unknown_fields.join(", ")}. They count as patient data.</p>
      )}

      <details>
        <summary>All {now.flows.length} hops{tried ? ", with the safeguards tried" : ""}</summary>
        <Hops design={now} />
      </details>
      {editor}
    </section>
  );
}
