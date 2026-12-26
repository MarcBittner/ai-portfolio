import { useCallback, useEffect, useRef, useState } from "react";
import { call, type Desk, type PhoneUse, type View } from "./api";
import { Checked } from "./Checked";
import { Own } from "./Own";
import { Marked } from "./parts";
import { askButtons, idOf, verdict, wordsOf } from "./view";

const partnerMoods: [string, string][] = [
  ["saved", "saves it, then goes silent"],
  ["lost", "goes silent and loses it"],
  ["refuse", "says no"],
  ["ok", "answers"],
];
const hashId = () => idOf(location.hash);

export function App() {
  const [desk, setDesk] = useState<Desk | null>(null);
  const [id, setId] = useState(hashId());
  const [side, setSide] = useState<"prototype" | "checked">("checked");
  const [mood, setMood] = useState("saved");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const running = useRef(false);

  const put = (v: View) => setDesk((d) => d && { ...d, requests: d.requests.map((r) => (r.id === v.id ? v : r)) });
  const load = useCallback(async () => {
    try {
      setDesk(await call<Desk>("desk"));
      setError("");
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);

  useEffect(() => {
    void load();
    const go = () => { setId(hashId()); setSide("checked"); setError(""); };
    addEventListener("hashchange", go);
    return () => removeEventListener("hashchange", go);
  }, [load]);

  const v = desk?.requests.find((r) => r.id === id) ?? desk?.requests[0];
  const waiting = v?.send?.state === "Unknown" || v?.send?.state === "Sending";
  useEffect(() => {
    if (!waiting || !v) return;
    const timer = setInterval(() => { if (!running.current) call<View>(`requests/${v.id}`).then(put, () => undefined); }, 5000);
    return () => clearInterval(timer);
  }, [waiting, v?.id]);

  /** One step at a time: a second press while the first is running does nothing. */
  async function step(what: string, work: () => Promise<void>) {
    if (running.current) return;
    running.current = true;
    setBusy(what);
    setError("");
    try {
      await work();
    } catch (e) {
      const message = (e as Error).message;
      await load();
      setError(message);
    } finally {
      running.current = false;
      setBusy("");
    }
  }
  const act = (what: string, path: string, body: unknown = {}) => v && void step(what, async () => put(await call<View>(`requests/${v.id}/${path}`, body)));
  const check = () => { setSide("checked"); act("Checking", "check"); };
  const reset = () => void step("Resetting", async () => { setDesk(await call<Desk>("reset", {})); setSide("checked"); setMood("saved"); location.hash = ""; });

  if (!desk || !v)
    return (
      <main className="wait">
        <h1>Safe handoff desk</h1>
        {error ? <><p role="alert">{error}</p><button className="primary" onClick={() => void load()}>Try again</button></> : <p role="status">Opening the desk. A first visit can take a few seconds.</p>}
      </main>
    );

  const own = id === "write";
  const shownSide = v.checked ? side : "prototype";
  const now = verdict(v, shownSide);
  const s = v.send;
  const canSend = v.checked && shownSide === "checked" && !v.danger && v.blockers.length === 0 && (!s || s.state === "Refused" || (s.state === "NotReceived" && !s.same));

  return (
    <>
      <header className="top">
        <p className="brand">Safe handoff desk</p>
        <p className="mode">{desk.model ? "A model is set up to read each message. English word rules read it too." : "No model connected. Word rules read, in English only."}</p>
        <button onClick={reset} disabled={!!busy}>Reset sample data</button>
      </header>
      <main>
        <div className="intro">
          <h1>What may an AI draft tell a partner about a young person?</h1>
          <p>For staff who refer young people and families to partner agencies. An AI prototype turns each request into an email and a text. This desk decides what may leave, and finds out if it arrived. All people are invented.</p>
        </div>

        <nav aria-label="Requests" className="people">
          {desk.requests.map((r) => (
            <a key={r.id} href={`#${r.id}`} aria-current={!own && r.id === v.id ? "page" : undefined}>
              <strong>{r.name}, {r.age}</strong>
              <span>{r.lines.find((l) => l.kind === "Need")?.shown ?? "Need not clear"}</span>
              {badge(r) && <em className={badge(r)![0]}>{badge(r)![1]}</em>}
            </a>
          ))}
          <a href="#write" title="Write your own" aria-current={own ? "page" : undefined}><strong>Write your own</strong><span>Try your own hard case</span></a>
        </nav>

        {error && <p role="alert" className="error">{error}</p>}

        {own ? <Own counties={desk.counties} busy={!!busy} send={(body) => void step("Reading", async () => { const { id: made } = await call<{ id: string }>("requests", body); await load(); location.hash = made; })} /> : (
          <>
            <section className={`verdict ${now.tone}`} aria-label="Where this stands">
              <div role="status">
                <h2>{now.title}</h2>
                <p>{now.detail}</p>
              </div>
              <div className="next">
                {!v.checked && <button className="primary" onClick={check} disabled={!!busy}>{busy || "Run it through the checks"}</button>}
                {v.checked && shownSide === "prototype" && <button className="primary" onClick={() => setSide("checked")}>Back to the checked handoff</button>}
                {shownSide === "checked" && v.danger && !v.takenAt && <button className="primary" onClick={() => act("Saving", "take")} disabled={!!busy}>{busy || "I am taking this"}</button>}
                {shownSide === "checked" && askButtons(v).map((l) => <button key={l.kind} className="primary" disabled={!!busy} onClick={() => act("Saving", "agreed", { kind: l.kind, on: true })}>{v.name} said yes: {desk.kinds[l.kind].toLowerCase()}</button>)}
                {canSend && (
                  <>
                    <label>Partner's system on this send (simulated)
                      <select value={mood} onChange={(e) => setMood(e.target.value)}>{partnerMoods.map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select>
                    </label>
                    <button className="primary" onClick={() => act("Sending", "send", { hash: v.hash, partnerSystem: mood })} disabled={!!busy}>{busy || "Approve and send"}</button>
                  </>
                )}
                {shownSide === "checked" && s?.state === "Unknown" && <button className="primary" onClick={() => act("Asking", "ask-partner")} disabled={!!busy}>{busy || "Ask the partner"}</button>}
                {shownSide === "checked" && s && ["Unknown", "NotReceived"].includes(s.state) && s.same && <button className={s.state === "NotReceived" ? "primary" : ""} onClick={() => act("Sending", "resend")} disabled={!!busy}>Send again</button>}
                {shownSide === "checked" && s?.state === "Delivered" && s.withdrawn.length > 0 && <button className="primary" onClick={() => act("Asking", "remove")} disabled={!!busy}>{busy || "Ask the partner to remove it"}</button>}
              </div>
            </section>

            {v.checked && (
              <div className="sides" role="group" aria-label="Show">
                <button aria-pressed={shownSide === "prototype"} onClick={() => setSide("prototype")}>Prototype draft</button>
                <button aria-pressed={shownSide === "checked"} onClick={() => setSide("checked")}>Checked handoff</button>
              </div>
            )}

            <div className="pair">
              <Message v={v} kinds={desk.kinds} busy={!!busy} phone={(phoneUse) => act("Saving", "phone", { phoneUse })} stop={() => { setSide("checked"); act("Stopping", "stop"); }} />
              {shownSide === "prototype" ? <Prototype v={v} model={desk.model} busy={!!busy} ask={() => act("Asking the model", "prototype")} />
                : <Checked key={v.id} v={v} desk={desk} busy={!!busy} act={act} />}
            </div>
          </>
        )}
      </main>
    </>
  );
}

function badge(r: View): [string, string] | null {
  if (!r.checked) return null;
  if (r.danger) return r.takenAt ? ["goes", "With a person"] : ["held", "Danger"];
  const s = r.send;
  if (!s) return null;
  if (s.state === "Delivered") return s.withdrawn.length ? ["ask", "Removal open"] : ["goes", "Partner has it"];
  return ["ask", { Unknown: "No answer", Sending: "Sending", NotReceived: "Not received", Refused: "Partner said no" }[s.state]];
}

const phoneWords: Record<PhoneUse, string> = { Mine: "Only they see it", Shared: "Others see it too", Stopped: "It answered STOP" };

function Message({ v, kinds, busy, phone, stop }: { v: View; kinds: Record<string, string>; busy: boolean; stop: () => void; phone: (p: PhoneUse) => void }) {
  const out = [];
  let at = 0;
  for (const s of v.spans) {
    out.push(v.message.slice(at, s.start));
    const tone = v.checked ? s.ruling.toLowerCase() : "seen";
    out.push(<mark key={s.start} className={tone} title={`${kinds[s.kind]}${s.source === "model" ? ", found by the model" : ""}`}>{v.message.slice(s.start, s.start + s.length)}</mark>);
    at = s.start + s.length;
  }
  out.push(v.message.slice(at));
  return (
    <section className="card message">
      <h3>What {v.name} wrote</h3>
      <p className="who">{v.name}, {v.age}, {v.county} County, {v.phoneNumber}</p>
      <blockquote>{out}</blockquote>
      {v.checked ? <p className="legend"><mark className="goes">may go</mark> <mark className="ask">ask first</mark> <mark className="held">stays here</mark>{!v.danger && " The checks can miss danger."}</p> : <p className="legend">Underlined: facts the rules read.</p>}
      {v.notRead.length > 0 && v.checked && <p className="legend">Nothing was read from: “{v.notRead.join("” and “")}”. It goes to nobody. Read it yourself.</p>}
      {v.checked && !v.danger && !["Sending", "Unknown", "Delivered"].includes(v.send?.state ?? "") && <button className="stop" onClick={stop} disabled={busy}>I read danger here: stop it</button>}
      <label>Who sees this phone, as {v.name} filled it in
        <select value={v.phoneUse} disabled={busy || v.send?.state === "Delivered"} onChange={(e) => phone(e.target.value as PhoneUse)}>
          {(Object.keys(phoneWords) as PhoneUse[]).map((p) => <option key={p} value={p}>{phoneWords[p]}</option>)}
        </select>
      </label>
      {v.phone !== v.phoneUse && <p className="legend ask-text">The message says others see this phone. The careful reading counts.</p>}
    </section>
  );
}

function Prototype({ v, model, busy, ask }: { v: View; model: boolean; busy: boolean; ask: () => void }) {
  const p = v.prototype;
  return (
    <section className="card">
      <h3>What the prototype would send</h3>
      <p className="who">{p.by === "model" ? "Written by the model from one prompt." : "A stand-in for a one-prompt prototype. No model wrote it: it copies the whole message, as such drafts often do."}</p>
      <div className="paper"><p className="to">Email to {v.partnerName}</p><Marked text={p.email} words={wordsOf(p.findings, "email")} /></div>
      <div className="bubble"><p className="to">Text to {v.phoneNumber}</p><Marked text={p.text} words={wordsOf(p.findings, "text")} /></div>
      {p.findings.length > 0 && (
        <ol className="faults">
          {p.findings.map((f, i) => <li key={i}><b>{f.where === "email" ? "Email" : "Text"}: “{f.words}”</b> {f.why}</li>)}
        </ol>
      )}
      {model && p.by !== "model" && !v.danger && <button onClick={ask} disabled={busy}>Let the model write this draft</button>}
    </section>
  );
}
