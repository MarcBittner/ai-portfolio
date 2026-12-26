import { useCallback, useEffect, useRef, useState } from "react";
import { call } from "./api";
import { Papers } from "./Papers";
import { Run } from "./Run";
import type { Answer, Doc, Question, Value } from "./types";
import { headline, reopen } from "./view";

const KEY = "deal-handover";
const newId = () => `deal-${Math.random().toString(36).slice(2, 10)}`;

export default function App() {
  const [now, setNow] = useState<Answer | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const turn = useRef(0);
  const top = useRef<HTMLParagraphElement>(null);
  const shown = useRef("");

  const ask = useCallback(async (path: string, body: unknown) => {
    const mine = ++turn.current;
    setBusy(true); setError("");
    try {
      const got = await call<Answer>(path, body);
      if (mine !== turn.current) return false;
      setNow(got);
      try { localStorage.setItem(KEY, JSON.stringify(got.case)); } catch { /* private window: the handover lives in the page only */ }
      return true;
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
      return false;
    } finally { if (mine === turn.current) setBusy(false); }
  }, []);

  const start = useCallback((docs?: Doc[]) => ask("/api/start", docs ? { id: newId(), docs } : { id: newId() }), [ask]);

  const open = useCallback(() => {
    let saved: string | null = null;
    try { saved = localStorage.getItem(KEY); } catch { /* no storage: start from the sample */ }
    const old = reopen(saved);
    void (old ? ask("/api/view", old) : start());
  }, [ask, start]);
  useEffect(open, [open]);

  const act = (action: string, args: Record<string, Value> = {}) => now ? ask("/api/do", { case: now.case, action, args }) : Promise.resolve(false);
  const v = now?.view;
  const stage = v?.stage ?? "";

  // A new stage changes the page above the button that was pressed, so bring its headline back into view.
  useEffect(() => {
    if (shown.current && stage && shown.current !== stage) top.current?.scrollIntoView({ block: "start" });
    shown.current = stage;
  }, [stage]);

  return (
    <main>
      <header>
        <div>
          <p className="kicker">For the team that hands signed deals from sales to customer success</p>
          <h1>A deal is signed. What may the agent write?</h1>
          <p className="lede">The agent reads the order form, call notes and emails and prepares four writes: CRM, onboarding, billing
            and a welcome email. You settle what the papers leave open and approve the exact values. If a system goes silent halfway, the agent
            checks before it sends again. <b>Start with the first decision below.</b></p>
          <p className="soft">The customer is invented. The four systems are simulated on this page's server.</p>
        </div>
        <button onClick={() => void start()} disabled={busy}>Reset sample data</button>
      </header>
      {error && <p className="error" role="alert">{error} {!now && <><button onClick={open}>Try again</button> <button onClick={() => void start()}>Start with the sample</button></>}</p>}
      {!now && !error && <p>Reading the papers. The first visit can take a few seconds.</p>}
      {now && v && <>
        <p ref={top} className={`big ${v.stage}`} aria-live="polite">{headline(v)}</p>
        <div className="split">
          <Papers key={now.case.id} data={now} busy={busy} start={start} />
          <div>
            {v.stage === "decide" && <section><h2>Decide</h2>
              {v.questions.map((q) => <Ask key={q.id} q={q} busy={busy} act={act} />)}</section>}
            {v.stage !== "decide" && <Run data={now} busy={busy} act={act} />}
            <Facts data={now} busy={busy} act={act} />
          </div>
        </div>
      </>}
    </main>
  );
}

type Act = (action: string, args?: Record<string, Value>) => Promise<boolean>;

function Ask({ q, busy, act }: { q: Question; busy: boolean; act: Act }) {
  const [own, setOwn] = useState("");
  if (q.id.startsWith("promise:")) {
    const o = q.options[0];
    const answer = (a: string) => void act("promise", { value: o.value, answer: a });
    return <article className="card"><h3>{q.label}</h3><p><b>"We will {o.value}"</b></p>
      <p className="soft">{q.why} {o.from}.</p>
      <div className="row"><button className="go" disabled={busy} onClick={() => answer("keep")}>Keep this promise</button>
        <button disabled={busy} onClick={() => answer("refuse")}>Do not keep it, and tell the customer</button></div></article>;
  }
  const pick = (value: Value) => void act("pick", { field: q.id, value });
  return (
    <article className="card"><h3>{q.label}</h3><p>{q.why}</p>
      {q.options.map((o) => <div className="option" key={`${o.doc}${o.value}`}>
        <button className={o.value === q.contract ? "go" : ""} disabled={busy} onClick={() => pick(o.value)}>{o.label ?? `Use ${o.value.toLocaleString("en-US")}`}</button>
        {o.from && <span>{o.from}{o.value === q.contract ? ", signed" : ""}: <q>{o.quote}</q></span>}</div>)}
      {q.id !== "billing" && <form className="row" onSubmit={(e) => { e.preventDefault(); if (own.trim()) pick(own.trim()); }}>
        <label>{q.options.length ? "Another value" : "Value"}<input maxLength={80} value={own} onChange={(e) => setOwn(e.target.value)}
          placeholder={q.id.includes("date") || q.id === "go_live" ? "2027-02-22" : ""} /></label>
        <button disabled={busy || !own.trim()}>Use my value</button></form>}
    </article>
  );
}

function Facts({ data, busy, act }: { data: Answer; busy: boolean; act: Act }) {
  const { view: v, case: c } = data;
  const [edit, setEdit] = useState("");
  const [text, setText] = useState("");
  const closed = c.ledger.length > 0;
  const save = async () => { if (await act("pick", { field: edit, value: text })) setEdit(""); };
  return (
    <section><h2>What the agent understood</h2>
      <div className="scroll"><table><tbody>{v.facts.map((f) => <tr key={f.id} className={f.open ? "openrow" : ""}>
        <th>{f.label}</th>
        <td>{edit === f.id && !closed ? <form className="row" onSubmit={(e) => { e.preventDefault(); void save(); }}>
          <input aria-label={f.label} maxLength={80} value={text} onChange={(e) => setText(e.target.value)} /><button disabled={busy || !text.trim()}>Save</button>
          <button type="button" onClick={() => setEdit("")}>Cancel</button></form>
          : <><b>{f.value === null ? "not settled" : f.value.toLocaleString("en-US")}</b><small>{f.open ? "waits for a decision" : `${f.from}${f.picked && f.from !== "typed by a person" ? ", chosen by a person" : ""}`}</small></>}</td>
        <td className="end">{!closed && edit !== f.id && <button className="link" onClick={() => { setEdit(f.id); setText(String(f.value ?? "")); }}>Change<span className="hidden"> {f.label}</span></button>}</td></tr>)}
        {v.billing && <tr><th>Billing charges</th><td><b>{v.billing === "signed" ? "the signed seats and price" : "all seats at the signed price per seat"}</b><small>chosen by a person</small></td>
          <td className="end">{!closed && <button className="link" disabled={busy} onClick={() => void act("reopen", { id: "billing" })}>Ask again<span className="hidden"> about billing</span></button>}</td></tr>}
        {v.promises.map((p) => <tr key={p.value} className={p.state === "open" ? "openrow" : ""}><th>Promise</th><td><b>{p.value}</b><small>{p.covers ? `the order form includes ${p.covers}` : p.state === "open" ? "waits for a decision" : `${p.state} by a person`}</small></td>
          <td className="end">{!closed && !p.covers && p.state !== "open" && <button className="link" disabled={busy} onClick={() => void act("reopen", { id: `promise:${p.value}` })}>Ask again<span className="hidden"> about {p.value}</span></button>}</td></tr>)}
      </tbody></table></div>
      <p className="soft">Read by {c.read_by === "rules" ? "built-in word rules, no model" : `a language model (${c.read_by})`}. Each fact needs a quote
        from a paper that contains its value. {c.dropped.length > 0 && `${c.dropped.length} left out or noted:`}</p>
      {v.model && !closed && c.read_by === "rules" && <p><button disabled={busy} onClick={() => void act("read")}>{busy ? "Working" : "Let the language model read them"}</button>
        <small>This can take half a minute. It clears the answers given so far.</small></p>}
      {c.dropped.length > 0 && <ul className="soft">{c.dropped.map((d, i) => <li key={i}>{d}</li>)}</ul>}
      {c.sent_to_model && <details><summary>What was sent to the model</summary><pre>{c.sent_to_model}</pre></details>}
      <details><summary>Log of this handover</summary><ol className="log">{c.log.map((l, i) => <li key={i}>{l}</li>)}</ol><p className="soft">Times are UTC.</p></details>
    </section>
  );
}
