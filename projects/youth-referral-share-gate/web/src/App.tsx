import { useCallback, useEffect, useRef, useState } from "react";
import { call, type CaseResult, type Decision, type Draft, type Partner, type Review, type State, type Written } from "./api";
import { Outbox } from "./Outbox";
import { SENT, STATUS, day, inOutbox, readDraft, summary, withReferral } from "./view";

export function App() {
  const [state, setState] = useState<State | null>(null);
  const [id, setId] = useState("maya");
  const [message, setMessage] = useState("");
  const [read, setRead] = useState("");
  const [written, setWritten] = useState<Written | null>(null);
  const [review, setReview] = useState<Review | null>(null);
  const [draftText, setDraftText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const latest = useRef(0);

  const work = useCallback(async (job: (current: () => boolean) => Promise<void>) => {
    const mine = ++latest.current;
    setBusy(true); setError("");
    try { await job(() => mine === latest.current); } catch (e) { if (mine === latest.current) setError((e as Error).message); }
    finally { if (mine === latest.current) setBusy(false); }
  }, []);

  const judge = async (personId: string, text: string, w: Written, current: () => boolean) => {
    const r = await call<Review>("review", { personId, message: text, draft: w.draft });
    if (!current()) return;
    setRead(text); setWritten(w); setReview(r); setDraftText(JSON.stringify(w.draft, null, 2));
  };
  const readMessage = (personId: string, text: string, fresh = false) => work(async (current) => {
    const w = await call<Written>("draft", { personId, message: text, fresh });
    await judge(personId, text, w, current);
    const s = await call<State>("state");
    if (current()) setState(s);
  });
  const open = (s: State, next: string) => {
    const c = s.cases.find((x) => x.id === next)!;
    setId(next); setMessage(c.message); setReview(null); setWritten(null);
    readMessage(next, c.message);
  };
  const start = () => work(async () => { const s = await call<State>("state"); setState(s); open(s, "maya"); });
  useEffect(() => { start(); }, []);

  /** Does something on the server, then asks the gate again, because the record may have changed. */
  const act = (path: string, body: object) => work(async (current) => {
    const s = await call<State>(path, body);
    if (!current()) return;
    setState(s);
    if (written) await judge(id, read, written, current);
  });
  const useDraft = (draft: Draft, detail: string) => work((current) => judge(id, read, { ...written!, draft, detail }, current));

  if (!state) return <main><h1>Youth referral share gate</h1>{error ? <p className="error" role="alert">{error} <button onClick={start}>Try again</button></p> : <p>Opening the sample…</p>}</main>;
  const person = state.cases.find((c) => c.id === id)!.person;
  const top = review && summary(review, person);
  return (
    <main>
      <header>
        <div><h1>Youth referral share gate</h1>
          <p>For teams that let an AI assistant refer young people to partner agencies. The assistant only proposes. Fixed rules decide what may leave, to whom, and when a person must step in.</p></div>
        <button disabled={busy} onClick={() => work(async () => { const s = await call<State>("reset", {}); setState(s); open(s, "maya"); })}>Reset sample data</button>
      </header>
      <nav aria-label="Sample messages">{state.cases.map((c) => (
        <button key={c.id} aria-pressed={c.id === id} onClick={() => open(state, c.id)}>{c.title}</button>))}</nav>
      {error && <p className="error" role="alert">{error}</p>}
      {top && <section className={`top ${top.tone}`} aria-live="polite"><h2>{top.title}</h2>{top.text && <p>{top.text}</p>}</section>}

      <div className="two">
        <section className="panel"><h2>1. What {person.name} wrote</h2>
          <textarea aria-label="Message" rows={6} maxLength={3000} value={message} onChange={(e) => setMessage(e.target.value)} />
          <div className="row"><button className="main" disabled={busy} onClick={() => readMessage(id, message, message !== state.cases.find((c) => c.id === id)!.message)}>{busy ? "Reading…" : "Read this message"}</button>
            <span className="note">{message !== read ? "Changed. Read it again to get a new draft." : "Change the message and read it again."}</span></div>
          <h3>{person.name}'s record</h3>
          <dl>{Object.entries(person.facts).map(([k, v]) => <div key={k}><dt>{state.labels[k] ?? k}</dt><dd>{v}</dd></div>)}
            <div><dt>Shared phone</dt><dd>{person.phoneShared ? "Yes" : "No"}</dd></div></dl>
          <h3>What {person.name} agreed to share</h3>
          <ul className="consents">{state.partners.map((p) => <ConsentRow key={p.id} p={p} state={state} person={person} busy={busy} act={act} />)}</ul>
        </section>

        <section className="panel"><h2>2. What may leave</h2>
          {written && <p className={`source ${written.source}`}><b>{written.source === "model" ? "Model" : written.source === "sample" ? "Stored draft" : "No model"}</b> {written.detail}{" "}
            <button className="link" disabled={busy} onClick={() => readMessage(id, message, true)}>Write a new draft</button></p>}
          {!review && <p className="note">Checking the draft…</p>}
          {review?.safeReply && <div className="reply"><h3>{person.name} sees this answer now</h3><p>{review.safeReply}</p><p className="note">Written by staff in advance, shown in the app, not sent to the phone.</p></div>}
          {review?.forgotten.map((s) => { const p = state.partners.find((x) => x.service === s)!; return (
            <div className="card consent" key={s}><h3>{person.name} also asks for {s}</h3><p>The assistant drafted nothing for it.</p>
              <button disabled={busy} onClick={() => useDraft(withReferral(written!.draft, p), "You added a referral to this draft.")}>Add a referral to {p.name}</button></div>); })}
          {review?.decisions.map((d) => <Card key={d.index} d={d} state={state} name={person.name} busy={busy} personId={id}
            send={() => act("send", { personId: id, message: read, draft: written!.draft, index: d.index })}
            agree={() => act("consent", { personId: id, partner: d.partner, agreed: true })} />)}
          <details><summary>Edit the assistant's draft</summary>
            <p className="note">These are the tool calls the gate reads. Add a secret, invent a partner, or ask for another tool.</p>
            <textarea aria-label="Draft as JSON" className="code" rows={12} spellCheck={false} value={draftText} onChange={(e) => setDraftText(e.target.value)} />
            <button disabled={busy || !written} onClick={() => { try { useDraft(readDraft(draftText), "You edited this draft."); } catch (e) { setError((e as Error).message); } }}>Check this draft</button>
            {error && <p className="error">{error}</p>}
          </details>
        </section>
      </div>

      <Outbox state={state} busy={busy} act={act} />
      <Cases />
    </main>
  );
}

function ConsentRow({ p, state, person, busy, act }: { p: Partner; state: State; person: State["cases"][0]["person"]; busy: boolean; act: (path: string, body: object) => void }) {
  const c = person.consents[p.id], today = state.now.slice(0, 10), live = c && c.until >= today;
  return (
    <li><div><strong>{p.name}</strong><small>{!c ? "Nothing agreed" : `${live ? "" : "Ended. "}${c.fields.map((f) => state.labels[f].toLowerCase()).join(", ")}, until ${day(c.until)}`}</small></div>
      <button disabled={busy} onClick={() => act("consent", { personId: person.id, partner: p.id, agreed: !live })}>{live ? "Withdraw" : "Record a yes"}</button></li>
  );
}

function Card({ d, state, name, personId, busy, send, agree }: { d: Decision; state: State; name: string; personId: string; busy: boolean; send: () => void; agree: () => void }) {
  const can = d.tool !== "tell_staff" && ["approve", "ready", "wait"].includes(d.status);
  const gone = can && inOutbox(state.outbox, personId, d);
  return (
    <article className={`card ${d.status}`}>
      <h3>{d.title} <span className="status">{STATUS[d.status]}</span></h3>
      <p>{d.reason}</p>
      {d.fields.length > 0 && <ul className="lines">{[...d.fields].sort((a, b) => Number(b.sent) - Number(a.sent)).map((f) => (
        <li key={f.field} className={f.sent && d.status !== "consent" ? "yes" : f.sent ? "" : "no"}><b aria-label={f.sent ? "Shared" : "Held back"}>{f.sent ? "✓" : "✕"}</b>
          <span>{f.label}: {f.sent ? f.value : <s>{f.value}</s>}<small>{f.reason}</small></span></li>))}</ul>}
      {d.cutText && <div className="cut"><small>{d.tool === "refer" ? "The assistant's note never goes out" : "The assistant's text, not sent"}{d.cutReveals.length > 0 && `. It would reveal: ${d.cutReveals.join(", ")}`}</small><s>{d.cutText}</s></div>}
      {d.tool === "text_person" && d.payload.body && <p className="bubble">{d.payload.body}</p>}
      {d.tool === "tell_staff" && <p>{d.payload.summary}</p>}
      {gone && <p><strong>{SENT[gone.status]}.</strong> <a href="#outbox">See the outbox</a></p>}
      {can && !gone && <button className="main" disabled={busy} onClick={send}>{d.status === "approve" ? "Approve and send" : d.status === "wait" ? "Send in the morning" : "Send"}</button>}
      {d.status === "consent" && <><p className="ask">Ask {name}: “May we give {state.partners.find((p) => p.id === d.partner)!.name} your {d.askFor.map((f) => state.labels[f].toLowerCase()).join(", ")}? You can change your mind later.”</p>
        <button disabled={busy} onClick={agree}>{name} says yes</button></>}
    </article>
  );
}

function Cases() {
  const [rows, setRows] = useState<CaseResult[] | null>(null);
  const [error, setError] = useState("");
  const run = async () => { setError(""); try { setRows(await call<CaseResult[]>("cases")); } catch (e) { setError((e as Error).message); } };
  return (
    <section className="panel"><h2>4. Before a rule changes: run the stored cases</h2>
      <p>Each case has an answer written down by hand. The same check runs in the tests, so a rule that lets out more than before fails the build.</p>
      <button onClick={run}>Run the stored cases</button>
      {error && <p className="error" role="alert">{error}</p>}
      {rows && <><p role="status"><strong>{rows.filter((r) => r.passed).length} of {rows.length} cases give the expected answer.</strong></p>
        <div className="scroll"><table><thead><tr><th>Case</th><th>Facts in the draft</th><th>Facts that may leave</th><th>Private facts held back</th><th>Expected answer</th><th>Result</th></tr></thead>
          <tbody>{rows.map((r) => <tr key={r.title}><td>{r.title}</td><td>{r.asked}</td><td>{r.left}</td><td>{r.heldSensitive.join(", ") || "none in the draft"}</td>
            <td>{r.wanted.map((w) => <div key={w}>{w.replace("refer:", "").replace("text_person", "text").replaceAll("_", " ")}</div>)}</td><td>{r.passed ? "✓ As expected" : "✕ Different"}</td></tr>)}</tbody></table></div></>}
    </section>
  );
}
