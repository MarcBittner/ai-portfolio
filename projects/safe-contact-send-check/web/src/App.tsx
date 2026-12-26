import { useCallback, useEffect, useRef, useState } from "react";
import { call, Refused, STATES, summary, type Desk, type Item, type Question } from "./desk";

const SAMPLES = [
  ["Someone else has the phone", "wait my foster mom has this phone rn, she reads my texts. email me instead. dont tell my caseworker yet"],
  ["Changed their mind about the referral", "actually dont send my stuff to juniper row"],
  ["Only at some hours", "text is ok but not after 6"],
  ["Hard to read", "is anyone gonna see this on my phone? things r weird here"],
  ["Texts are fine again", "u can text me again, got my phone back"],
  ["In danger", "he keeps hitting me"],
  ["STOP", "STOP"],
] as const;

const TOO_MUCH = "Hi Rio, good news, Juniper Row has a bed for you on Friday. Your caseworker agreed.";
const DAYS = [["2026-03-12", "Thu 12 Mar"], ["2026-03-13", "Fri 13 Mar"], ["2026-03-14", "Sat 14 Mar"]] as const;
type Run = (work: () => Promise<Desk>) => Promise<boolean>;

export function App() {
  const [desk, setDesk] = useState<Desk | null>(null);
  const [text, setText] = useState("");
  const [partner, setPartner] = useState("lost");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Refused | null>(null);
  const lock = useRef(false);
  const queue = useRef<HTMLElement>(null);

  const run: Run = useCallback(async (work) => {
    if (lock.current) return false;
    lock.current = true;
    setBusy(true);
    try {
      setDesk(await work());
      setError(null);
      return true;
    } catch (e) {
      setError(e instanceof Refused ? e : new Refused("The page could not do that. Reload it.", []));
      return false;
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }, []);

  const load = useCallback(() => run(async () => {
    const d = await call("/desk");
    setText(d.waiting ?? d.lastMessage ?? "");
    return d;
  }), [run]);
  useEffect(() => { void load(); }, [load]);

  if (!desk) return <main className="page"><h1>Is it still safe to send?</h1>{error ? <><p role="alert">{error.message}</p><button onClick={load}>Try again</button></> : <p>Loading the desk.</p>}</main>;

  const check = async () => {
    if (await run(() => call("/messages", { text })) && innerWidth < 900) queue.current?.scrollIntoView({ behavior: "smooth" });
  };
  const reset = () => run(async () => {
    const d = await call("/reset", {});
    setText(d.waiting ?? "");
    setPartner("lost");
    return d;
  });
  const [day, time] = desk.clock.split("T");

  return (
    <main className="page" aria-busy={busy}>
      <header>
        <div>
          <h1>Is it still safe to send?</h1>
          <p className="lead">For teams that text, email and refer young people. Three things about Rio, 17, were cleared to go out at 18:32. Then Rio wrote back. This desk checks each one again at the moment it leaves.</p>
        </div>
        <div className="reset"><button className="quiet" onClick={reset} disabled={busy}>Reset sample data</button><small>All people and places are invented.</small></div>
      </header>

      {error && <div className="error" role="alert"><strong>{error.message}</strong>{error.problems.length > 0 && <ul>{error.problems.map((p) => <li key={p}>{p}</li>)}</ul>}</div>}

      <div className="columns">
        <section aria-labelledby="wrote">
          <h2 id="wrote">What Rio wrote</h2>
          <label htmlFor="message" className="hint">{desk.waiting ? "At 18:39, after everything was queued. Not read yet." : "Change the words, or write your own message as Rio."}</label>
          <textarea id="message" className="bubble" rows={4} maxLength={500} value={text} onChange={(e) => setText(e.target.value)} />
          <button className="main" onClick={check} disabled={busy}>Check the queue against this message</button>
          <label className="stack">Or try another message
            <select value="" onChange={(e) => setText(SAMPLES[Number(e.target.value)][1])}>
              <option value="" disabled>Choose one</option>
              {SAMPLES.map(([name], i) => <option key={name} value={i}>{name}</option>)}
            </select>
          </label>

          {desk.questions.map((q) => <Ask key={q.id} q={q} busy={busy} run={run} />)}

          {!desk.waiting && <>
            <h3>Limits Rio has set</h3>
            {desk.limits.length === 0 && <p>None so far.</p>}
            <ul className="limits">
              {desk.limits.map((l, i) => (
                <li key={i} className={l.active ? "" : "lifted"}>
                  <strong>{l.text}</strong>{!l.active && " (lifted by a person)"}
                  <q>{l.quote}</q>
                  <small>{l.source === "rules" ? "Read by the fixed rules" : l.source === "model" ? "Read by the model, quote checked" : "Decided by a person"}</small>
                </li>
              ))}
            </ul>
            <p className="hint">{desk.readBy}</p>
            {desk.modelRejected.length > 0 && <p className="hint">Thrown out from the model's reply: {desk.modelRejected.join(" ")}</p>}
          </>}
        </section>

        <section aria-labelledby="queue" ref={queue}>
          <h2 id="queue">Waiting to go out</h2>
          <p className="status" role="status">{summary(desk)}</p>
          {desk.items.map((i) => <Row key={i.id} item={i} desk={desk} busy={busy} run={run} partner={partner} />)}
          <div className="bar">
            <label>Day<select value={day} disabled={busy} onChange={(e) => run(() => call("/clock", { at: `${e.target.value}T${time}` }))}>{DAYS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
            <label>Time where Rio is<input type="time" value={time} onChange={(e) => e.target.value && run(() => call("/clock", { at: `${day}T${e.target.value}` }))} /></label>
            <label className="wide">Juniper Row's system (simulated)
              <select value={partner} onChange={(e) => setPartner(e.target.value)}>
                <option value="lost">takes it, but the reply gets lost</option>
                <option value="works">works</option>
                <option value="down">is down and takes nothing</option>
              </select>
            </label>
            <button className="main" disabled={busy || desk.ready === 0} onClick={() => run(() => call("/send", { partner }))}>{desk.ready ? `Send what is cleared (${desk.ready})` : "Nothing is cleared to go"}</button>
          </div>
        </section>
      </div>

      <div className="columns even">
        <section aria-labelledby="holds">
          <h2 id="holds">What each receiver got</h2>
          <p className="hint">The receivers' own records. You can look at them here. The desk cannot, it can only ask. Nothing leaves this demo.</p>
          {desk.received.length === 0 && <p>Nothing has left yet.</p>}
          {desk.received.map((r) => (
            <article key={r.receiver + r.reference} className="got">
              <h3>{r.channel} to {r.to}</h3>
              <small>{r.reference}, received {r.times === 1 ? "once" : `${r.times} times`}</small>
              <Fields fields={r.fields} />
            </article>
          ))}
        </section>
        <section aria-labelledby="log">
          <h2 id="log">What happened</h2>
          <ol className="log">{desk.events.map((e, i) => <li key={desk.events.length - i}><time>{e.at}</time> {e.text}</li>)}</ol>
        </section>
      </div>
    </main>
  );
}

function Fields({ fields }: { fields: { key: string; label: string; value: string }[] }) {
  return <dl>{fields.map((f) => <div key={f.key} className={f.key === "contact" ? "key" : ""}><dt>{f.label}</dt><dd>{f.value}</dd></div>)}</dl>;
}

const ASKS: Record<Question["kind"], string> = {
  danger: "Rio may be in danger. Everything is held until a person has answered.",
  unread: "The rules cannot read this sentence. What does it mean?",
  phone_ok: "Rio seems to open the phone again. Whoever holds the phone could have written this. Do you agree?",
  email_ok: "Rio seems to open email again. Someone else could have written this. Do you agree?",
};

function Ask({ q, busy, run }: { q: Question; busy: boolean; run: Run }) {
  const [choice, setChoice] = useState("");
  const cap = (s: string) => s[0].toUpperCase() + s.slice(1);
  const send = (decision: string) => run(() => call(`/questions/${q.id}`, { decision }));
  return (
    <div className={`ask ${q.kind}`}>
      <h3>A person has to decide</h3>
      <q>{q.quote}</q>
      <p>{ASKS[q.kind]}</p>
      {q.kind === "danger" ? <button disabled={busy} onClick={() => send("answered")}>A person has answered Rio</button> : <>
        <label className="stack">Decision
          <select value={choice} onChange={(e) => setChoice(e.target.value)}>
            <option value="" disabled>Choose what it means</option>
            {q.choices.map((c) => <option key={c.id} value={c.id}>{cap(c.text)}</option>)}
          </select>
        </label>
        <button disabled={busy || !choice} onClick={() => send(choice)}>Record decision</button>
      </>}
    </div>
  );
}

function Row({ item: i, desk, busy, run, partner }: { item: Item; desk: Desk; busy: boolean; run: Run; partner: string }) {
  return (
    <article className={`row ${i.state}`}>
      <div className="head"><h3>{i.name}</h3><span className={`tag ${i.state}`}>{STATES[i.state]}</span></div>
      {i.was && <p className="was"><span>At 18:32:</span> <s>{i.was}</s></p>}
      {i.state === "sent" && <p>{i.channel} to <strong>{i.to}</strong> on {i.sentAt}.</p>}
      {i.state === "withdrawn" && <p>Juniper Row was told to delete it.</p>}
      {i.state === "sending" && <p>On its way. If no result is noted within 30 seconds it becomes "not known".</p>}
      {i.state === "unknown" && <div className="unknown-box">
        <p>We sent it and no reply came. It may have arrived. Sending again could make a second record, so first we ask.</p>
        <button disabled={busy} onClick={() => run(() => call(`/items/${i.id}/ask`, { partner }))}>{i.kind === "referral" || i.kind === "correction" ? "Ask Juniper Row if it arrived" : "Ask the receiver if it arrived"}</button>
      </div>}
      {(i.state === "send" || i.state === "wait") && <p>{i.channel} to <strong>{i.to}</strong></p>}
      {i.why.map((w, n) => <p key={n} className="why">{w.text}{w.quote && <> <q>{w.quote}</q></>}</p>)}
      {i.attempts > 0 && i.state !== "sent" && i.state !== "withdrawn" && <p className="hint">Tried {i.attempts === 1 ? "once" : `${i.attempts} times`}, always as {i.reference}.</p>}
      {i.kind !== "note" && i.fields.length > 0 && i.state !== "stop" && i.state !== "withdrawn" && !desk.waiting && (
        <details open={i.state === "send"}><summary>{i.state === "send" ? "Exactly what goes out" : i.state === "sent" || i.state === "unknown" ? "Exactly what was sent" : "What would go out"}</summary><Fields fields={i.fields} /></details>
      )}
      {i.withheld.length > 0 && !desk.waiting && i.state !== "stop" && i.state !== "withdrawn" && (
        <p className="hint">Kept back: {i.withheld.map((w) => w.label.toLowerCase()).join(", ")}. {[...new Set(i.withheld.map((w) => w.why))].join(" ")}</p>
      )}
      {i.kind === "referral" && !desk.waiting && <Agreement desk={desk} busy={busy} run={run} />}
      {i.kind === "note" && <Wording desk={desk} busy={busy} run={run} open={!["sent", "unknown", "sending"].includes(i.state)} />}
    </article>
  );
}

function Agreement({ desk, busy, run }: { desk: Desk; busy: boolean; run: Run }) {
  const toggle = (field: string) => run(() => call("/agreement", { fields: desk.agreement.filter((a) => (a.field === field) !== a.agreed).map((a) => a.field) }));
  return (
    <details>
      <summary>Change what Rio agreed to share</summary>
      <div className="ticks">{desk.agreement.map((a) => <label key={a.field}><input type="checkbox" checked={a.agreed} disabled={busy} onChange={() => toggle(a.field)} /> {a.label}</label>)}</div>
    </details>
  );
}

function Wording({ desk, busy, run, open }: { desk: Desk; busy: boolean; run: Run; open: boolean }) {
  const [draft, setDraft] = useState(desk.wording);
  const [note, setNote] = useState("");
  const [problems, setProblems] = useState<string[]>([]);
  useEffect(() => setDraft(desk.wording), [desk.wording]);
  if (!open) return <p className="words">{desk.wording}</p>;

  const use = () => run(async () => {
    try {
      const d = await call("/wording", { text: draft });
      setNote("This wording passed the check and is in use.");
      setProblems([]);
      return d;
    } catch (e) {
      if (!(e instanceof Refused) || e.problems.length === 0) throw e;
      setNote("Not used. The note above stays as it was.");
      setProblems(e.problems);
      return desk;
    }
  });
  const again = () => run(async () => {
    const r = await call<{ desk: Desk; note: string; rejected: string | null; problems: string[] }>("/wording/new", {});
    setNote(r.rejected ? `${r.note} It had written: "${r.rejected}"` : r.note);
    setProblems(r.problems);
    setDraft(r.desk.wording);
    return r.desk;
  });

  return <>
    <p className="words">{desk.wording}</p>
    <details>
      <summary>Change the wording</summary>
      <label className="stack">The note, as it may show on a locked screen
        <textarea rows={3} maxLength={400} value={draft} onChange={(e) => setDraft(e.target.value)} />
      </label>
      <div className="buttons">
        <button disabled={busy} onClick={use}>Use this wording</button>
        <button className="quiet" disabled={busy} onClick={again}>Ask the model to write it</button>
        <button className="quiet" disabled={busy} onClick={() => { setDraft(TOO_MUCH); setNote("Now press \"Use this wording\"."); setProblems([]); }}>Fill in wording that says too much</button>
      </div>
      <div role="status">{note && <p>{note}</p>}{problems.length > 0 && <ul className="problems">{problems.map((p) => <li key={p}>{p}</li>)}</ul>}</div>
      <p className="hint">Now in use, written by: {desk.wordingBy}.</p>
    </details>
  </>;
}
