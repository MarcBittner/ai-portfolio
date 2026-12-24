import { useEffect, useRef, useState } from "react";
import { api, message } from "./api";
import type { Change } from "./App";
import { FormFields } from "./FormFields";
import { Source } from "./Source";
import { DECISIONS, many, money, moveDays, withAcceptance, withForm, withoutApp, withSource } from "./state";
import type { Check, Detail, Note, Place, State } from "./types";

const STATE = { open: "Open", proven: "Passed", "not needed": "Not needed", "not read": "Not read", accepted: "Accepted" };
const VERDICT = { blocked: "Not ready", conditions: "Ready with an accepted risk", ready: "Every check is met" };

export function AppPage({ id, state, change, model }: { id: string; state: State; change: Change; model: boolean }) {
  const [d, setD] = useState<Detail | null>(null);
  const [error, setError] = useState("");
  const [place, setPlace] = useState<Place | null>(null);
  const source = useRef<HTMLDivElement>(null);
  const turn = useRef(0);

  useEffect(() => {
    const mine = ++turn.current;
    api.app(state, id).then((x) => { if (mine === turn.current) { setD(x); setError(""); } },
      (e) => mine === turn.current && setError(message(e)));
  }, [state, id]);

  if (!d) return error ? <p role="alert" className="alert">{error} <a href="#/">Back to the decisions</a></p> : <p>Reading the code…</p>;

  const show = (p: Place) => { setPlace({ ...p }); source.current?.scrollIntoView({ behavior: "smooth", block: "start" }); };
  const At = ({ p }: { p: Place | null }) => p?.file ? <button className="link code" onClick={() => show(p)}>{p.file}:{p.line}</button> : null;
  const open = d.checks.filter((c) => c.state === "open");
  const mine = state.added.some((a) => a.form.id === id);
  const held = d.claims.filter((c) => c.held).length;

  return (
    <>
      <p><a href="#/">← All decisions</a></p>
      <div className="lead">
        <h1>{d.form.name}</h1>
        <p>{d.form.purpose}{d.form.purpose && ". "}Built by: {d.form.builder}. {many(d.form.people, "person", "people")}{d.form.live ? ", in use now" : ", not in use yet"}.</p>
      </div>
      {error && <p role="alert" className="alert">{error}</p>}
      <section className={`verdict ${d.release}`}>
        <div><small>Release</small><b>{VERDICT[d.release]}</b>
          <span>{d.release === "blocked" ? `${many(open.length, "check")} open` : d.security ? `Next: ${d.security} hours of security review` : "It can go out"}</span></div>
        <div><small>Plan</small><b>{DECISIONS[d.decision]}</b><span>{d.why}.</span></div>
        <div><small>Tier</small><b>{d.tier.tier}, {d.tier_name.toLowerCase()}</b>
          <span>{d.tier.form_tier === d.tier.tier ? "The form and the code agree" : `The form alone would say tier ${d.tier.form_tier}`}</span></div>
        <div><small>First-year worth</small><b>{money(d.worth.net)}</b>
          <span>{money(d.worth.gain)} gained, {money(d.worth.support + d.worth.run)} to run and support, {money(d.worth.once)} to finish</span></div>
      </section>
      {d.stop && <p className="alert">People use this app today and at least one open check can harm someone. Switch it off until it is closed.</p>}

      {(d.next_version || d.claims.length > 0 || (d.version === "edited" && !mine)) && (
        <section className="panel">
          {d.claims.length > 0 && (
            <>
              <h2>The builder says {d.claims.length} fixed. The code confirms {held}.</h2>
              <p className="quote">“{d.note}”</p>
              <div className="scroll"><table>
                <thead><tr><th>Check</th><th>The builder says</th><th>The code shows</th></tr></thead>
                <tbody>{d.claims.map((c) => (
                  <tr key={c.id}><td>{c.id}</td><td>{c.said}</td>
                    <td><b className={c.held ? "good" : "bad"}>{c.held ? "Passed" : "Not fixed"}</b> {c.found}</td></tr>))}</tbody>
              </table></div>
            </>
          )}
          {d.version === "edited" && !mine && <h2>You are looking at your own edit of the code.</h2>}
          <div className="row">
            {d.next_version && <button className="primary" onClick={() => { setPlace(null); change((s) => withSource(s, id, { version: d.next_version!.version })); }}>
              {d.version === "v1" ? "The builder sent fixes: check the second version" : "Check the third version"}</button>}
            {d.version !== "v1" && !mine && <button onClick={() => { setPlace(null); change((s) => withSource(s, id, null)); }}>Back to the first version</button>}
          </div>
        </section>
      )}

      <section>
        <h2>What the form says and what the code does</h2>
        <div className="scroll"><table className="differs">
          <thead><tr><th /><th>Form</th><th>Code</th><th>Where</th></tr></thead>
          <tbody>{d.differs.map((x) => (
            <tr key={x.what} className={x.gap ? "gap" : ""}><th>{x.what}</th><td data-label="Form">{x.form}</td><td data-label="Code">{x.gap ? <b className="bad">{x.code}</b> : x.code}</td><td><At p={x.at} /></td></tr>))}</tbody>
        </table></div>
        <h3>Why tier {d.tier.tier}</h3>
        <ul className="reasons">{d.tier.reasons.map((r) => (
          <li key={r.source + r.text}><b>Tier {r.tier}</b> {r.text} <small>({r.source})</small> <At p={r.at} /></li>))}</ul>
      </section>

      <div className="split">
        <section>
          <h2>What tier {d.tier.tier} must pass</h2>
          <ul className="checks">{[...d.checks].sort((a, b) => rank(a) - rank(b)).map((c) => (
            <CheckItem key={c.id} c={c} d={d} state={state} At={At}
              onAccept={async (asked) => { const a = await api.accept(state, { ...asked, app: id }); change((s) => withAcceptance(s, a)); }} />))}</ul>
        </section>
        <div ref={source} className="sticky">
          <Source key={d.version} files={d.files} checks={d.checks} place={place} onPick={setPlace}
            onSave={(files) => change((s) => withSource(s, id, { files }))} />
        </div>
      </div>

      {open.length > 0 && <BuilderNote state={state} id={id} model={model} />}

      <details className="panel">
        <summary>Change the intake form</summary>
        <FormFields form={d.form} onChange={(f) => change((s) => withForm(s, id, f))} />
      </details>
      {mine && <button className="link bad" onClick={() => {
        // Leave the page first, so it does not ask for an app that is gone.
        addEventListener("hashchange", () => change((s) => withoutApp(s, id)), { once: true });
        location.hash = "#/";
      }}>Remove this app</button>}
    </>
  );
}

const rank = (c: Check) => ["open", "accepted", "not read", "proven", "not needed"].indexOf(c.state);

function CheckItem({ c, d, state, At, onAccept }: {
  c: Check; d: Detail; state: State; At: (x: { p: Place }) => JSX.Element | null;
  onAccept: (a: { control: string; approver: string; until: string; instead: string }) => Promise<void>;
}) {
  const [asking, setAsking] = useState(false);
  const [approver, setApprover] = useState("director");
  const [until, setUntil] = useState(moveDays(state.today, 30));
  const [instead, setInstead] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try { await onAccept({ control: c.id, approver, until, instead }); setAsking(false); setError(""); }
    catch (x) { setError(message(x)); }
    setBusy(false);
  }

  return (
    <li className={c.state.replace(" ", "-")}>
      <div className="head"><span className="state">{STATE[c.state]}</span><b>{c.id}</b> {c.title}</div>
      {c.state === "proven" && <p>{c.proof}</p>}
      {c.note && <p className="bad">{c.note}.</p>}
      {c.state !== "accepted" && c.findings.slice(0, 5).map((f) => (
        <p key={f.key + f.line}>{f.message}. <At p={f} /></p>))}
      {c.findings.length > 5 && c.state !== "accepted" && <p>And {c.findings.length - 5} more.</p>}
      {c.accepted && <p>{c.accepted.by} accepted this until {c.accepted.until}. Instead: {c.accepted.instead}. {c.hours} engineer hours stay due.</p>}
      {c.state === "open" && (
        <p className="act">{c.fixer === "builder" ? "The builder has to do this" : `${many(c.hours, "engineer hour")} to close`}
          {!c.may_accept ? <span>Has to be fixed. At tier {d.tier.tier} nobody may accept this risk</span>
            : !asking && <button className="link" onClick={() => setAsking(true)}>Accept the risk for now</button>}</p>
      )}
      {asking && c.may_accept && c.state === "open" && (
        <form className="accept" onSubmit={submit}>
          <label>Who accepts it
            <select value={approver} onChange={(e) => setApprover(e.target.value)}>
              <option value="builder">Builder</option><option value="head">Department head</option>
              <option value="director">Director of AI operations</option><option value="security">Security lead</option>
            </select></label>
          <label>Until <input type="date" required value={until} onChange={(e) => setUntil(e.target.value)} /></label>
          <label className="wide">What protects people instead
            <input value={instead} maxLength={400} placeholder="The account manager reads every mail" onChange={(e) => setInstead(e.target.value)} /></label>
          {error && <p role="alert" className="bad wide">{error}.</p>}
          <div className="row wide"><button className="primary" disabled={busy}>Accept the risk</button>
            <button type="button" onClick={() => { setAsking(false); setError(""); }}>Cancel</button>
            {d.max_days > 0 && <small>Tier {d.tier.tier}: {d.max_days} days at most</small>}</div>
        </form>
      )}
    </li>
  );
}

function BuilderNote({ state, id, model }: { state: State; id: string; model: boolean }) {
  const [note, setNote] = useState<Note | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  const turn = useRef(0);
  useEffect(() => { turn.current++; setNote(null); setBusy(false); setCopied(false); }, [state]);

  async function write() {
    const mine = ++turn.current;
    setBusy(true);
    setError("");
    try { const n = await api.note(state, id); if (mine === turn.current) setNote(n); }
    catch (e) { if (mine === turn.current) setError(message(e)); }
    if (mine === turn.current) setBusy(false);
  }
  return (
    <section className="panel">
      <h2>Tell the builder</h2>
      <p>A note that names every open check, for someone who is not an engineer.{!model && " No model is connected, so fixed rules write it."}</p>
      <button onClick={write} disabled={busy}>{busy ? "Writing…" : "Write the note"}</button>
      {error && <p role="alert" className="bad">{error}</p>}
      {note && (
        <>
          <p className="by"><b>{note.by === "model" ? "Written by the model" : "Written by rules, not by a model"}</b> {note.why}.</p>
          <pre className="note">{note.text}</pre>
          <button onClick={() => navigator.clipboard.writeText(note.text).then(() => setCopied(true), () => setError("This browser does not allow copying. Select the text instead."))}>
            {copied ? "Copied" : "Copy the note"}</button>
        </>
      )}
    </section>
  );
}
