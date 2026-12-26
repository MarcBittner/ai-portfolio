import { useEffect, useRef, useState } from "react";
import { call, usePost, type Branch, type Checked, type Result, type SampleCall } from "./api";
import type { Shared } from "./main";
import { day, daysLeft, marks, span, validDay, type Decision, type Pointer } from "./store";

const TITLE = { callback: "Call back", ask: "Ask one question first", lawyer: "A lawyer reads this", declined: "The turn-down stands" };
const ENDS = { callback: "still open", lawyer: "a lawyer reads it", declined: "turn-down stands" };

type Ref = { call_id: string } | { own: Record<string, unknown> };
type PanelProps = {
  options: Record<string, Record<string, string>>;
  who: Ref; asOf: string; answers: Record<string, string>; reading: Pointer[] | null;
  setAnswer: (field: string, value: string | null) => void; setReading: (r: Pointer[] | null) => void;
  children?: (r: Result) => React.ReactNode;
};

function If({ b }: { b: Branch }) {
  const parts = [b.from && b.to ? span(b.from, b.to) : "", ...b.given].filter(Boolean);
  return (
    <li className={b.outcome}>
      <b>{parts.length ? `If ${parts.join(", ")}` : "On these facts"}: {ENDS[b.outcome]}</b>
      <span>{b.text}</span>
      {b.deadline && b.deadline_to && <span className="date">
        {b.outcome === "callback" ? "Last day" : "Ended"}: {span(b.deadline < b.deadline_to ? b.deadline : b.deadline_to, b.deadline < b.deadline_to ? b.deadline_to : b.deadline)}
        {b.outcome === "callback" && b.days_left !== null && b.deadline === b.deadline_to ? ` (${daysLeft(b.days_left)})` : ""}</span>}
      {b.cite && <small>{b.cite}</small>}
    </li>
  );
}

function Question({ result, setAnswer }: { result: Result; setAnswer: PanelProps["setAnswer"] }) {
  const ask = result.ask!;
  const [value, setValue] = useState("");
  const [bad, setBad] = useState("");
  return (
    <form className="question" onSubmit={(e) => {
      e.preventDefault();
      if (ask.options ? !value : !/^(19|20)\d\d-\d\d-\d\d$/.test(value) || Number.isNaN(Date.parse(value)))
        return setBad(ask.options ? "Pick an answer." : "Enter a full date.");
      setAnswer(ask.field, value);
    }}>
      <label>{ask.question}
        {ask.options
          ? <select value={value} onChange={(e) => { setValue(e.target.value); setBad(""); }}>
              <option value="">Pick an answer</option>
              {Object.entries(ask.options).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          : <input type="date" min="1900-01-01" max="2099-12-31" value={value} onChange={(e) => { setValue(e.target.value); setBad(""); }} />}
      </label>
      <button>Use this answer</button>
      {bad && <small className="bad" role="alert">{bad}</small>}
    </form>
  );
}

function Panel({ options, who, asOf, answers, reading, setAnswer, setReading, children }: PanelProps) {
  const { data, error } = usePost<Checked>("/api/check", { ...who, as_of: asOf, answers, reading });
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [copied, setCopied] = useState("");
  const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  if (!data) return <p className="wait">{error ?? "Reading the call."}</p>;
  const r = data.result;
  const asked = Object.entries(answers);

  async function readAgain() {
    setBusy(true);
    setNote("The model is reading the call.");
    try {
      const got = await call<{ source: string; reading: Pointer[] | null; note: string }>("/api/read", who);
      if (!alive.current) return;
      setNote(got.note);
      setReading(got.reading);
    } catch (e) {
      if (alive.current) setNote((e as Error).message);
    }
    if (alive.current) setBusy(false);
  }

  async function copy() {
    try { await navigator.clipboard.writeText(data!.note); setCopied("Copied."); }
    catch { setCopied("This browser does not allow copying. Select the text instead."); }
  }

  return (
    <div className="call">
      <div className="verdict-side">
        <div className={`verdict ${r.verdict}`} role="status">
          <h2>{TITLE[r.verdict]}</h2>
          {r.due && <p className="last">{r.due_now ? "The last day may already be near. Call today." : r.verdict === "ask" ? `Could run out ${r.days_left === 0 ? "today" : `on ${day(r.due)}`}`
            : `Last day ${day(r.due)}, ${daysLeft(r.days_left!)}`}</p>}
          <p>{r.why}</p>
          {error && <p className="bad" role="alert">{error}</p>}
          {r.ask && <Question key={r.ask.field} result={r} setAnswer={setAnswer} />}
          {asked.length > 0 && <p className="given">With your answer: {asked.map(([k, v]) => (
            <span key={k}>{/^\d{4}-/.test(v) ? day(v) : options[k]?.[v] ?? v} <button className="link" onClick={() => setAnswer(k, null)}>Take it back</button></span>))}</p>}
          {children?.(r)}
        </div>

        {r.branches.length > 0 && <>
          <h3>{r.branches.length > 1 ? "Each way to read what the caller said" : "How the last day was worked out"}</h3>
          <ul className="ifs">{r.branches.map((b, i) => <If key={i} b={b} />)}</ul></>}

        {r.also_ask.length > 0 && <>
          <h3>Also ask on the call</h3>
          <ul className="plain">{r.also_ask.map((q) => <li key={q}>{q}</li>)}</ul></>}

        {(r.verdict === "callback" || r.verdict === "ask") && <details>
          <summary>Call back note</summary>
          <pre>{data.note}</pre>
          <button className="quiet" onClick={copy}>Copy note</button> <small role="status">{copied}</small>
        </details>}
      </div>

      <div>
        <h3>The call, with the words the check used</h3>
        <ol className="script">
          {data.lines.map((ln) => {
            const used = data.facts.filter((f) => f.line === ln.n);
            return (
              <li key={ln.n} className={ln.agent ? "agent" : "caller"}>
                <small>{ln.n}. {ln.agent ? "Intake" : "Caller"}</small>
                <p>{marks(ln.text, used.map((f) => f.quote)).map((m, i) => m.on ? <mark key={i}>{m.text}</mark> : m.text)}</p>
                {used.length > 0 && <small className="uses">{[...new Set(used.map((f) => f.name))].join(", ")}</small>}
              </li>);
          })}
        </ol>

        <div className="reader">
          <p><b>{data.facts.some((f) => f.by === "model") ? "Read by a model, checked by code."
            : reading ? "The model's answer was refused. Plain rules read this call." : "Read by plain rules, no model."}</b> {note}</p>
          <button className="quiet" disabled={busy} onClick={readAgain}>Read with the model</button>
          {reading && <button className="quiet" onClick={() => { setReading(null); setNote(""); }}>Use plain rules</button>}
          {data.refused.length > 0 && <Refusals list={data.refused} />}
        </div>
        <Fool who={who} asOf={asOf} answers={answers} first={data} />
        <details>
          <summary>What a model is sent</summary>
          <p>The caller's name, phone numbers, email addresses and social security numbers are masked. Other names stay in.</p>
          <pre>{data.sent.map((t, i) => `${i + 1}. ${t}`).join("\n")}</pre>
        </details>
      </div>
    </div>
  );
}

function Refusals({ list }: { list: Checked["refused"] }) {
  return <ul className="refused">{list.map((x, i) => <li key={i}><b>Refused: {x.field}</b><q>{x.quote || "nothing"}</q><span>{x.why}</span></li>)}</ul>;
}

function Fool({ who, asOf, answers, first }: { who: Ref; asOf: string; answers: Record<string, string>; first: Checked }) {
  const [text, setText] = useState(JSON.stringify(first.bad_reading, null, 1));
  const [out, setOut] = useState<Checked>();
  const [bad, setBad] = useState("");
  async function run() {
    setOut(undefined);
    let reading: unknown;
    try { reading = JSON.parse(text); } catch { return setBad("This is not valid JSON."); }
    if (!Array.isArray(reading)) return setBad("Start with [ and end with ]: a list of facts.");
    setBad("");
    try { setOut(await call<Checked>("/api/check", { ...who, as_of: asOf, answers, reading })); } catch (e) { setBad((e as Error).message); }
  }
  const same = out && out.result.verdict === first.result.verdict && out.result.due === first.result.due;
  return (
    <details>
      <summary>Try to fool the check</summary>
      <p>This is a made-up wrong model answer: a date nobody said, intake's words passed off as the caller's, and a quote that does not fit. Edit it as you like.</p>
      <textarea rows={12} value={text} onChange={(e) => setText(e.target.value)} aria-label="Model answer" spellCheck={false} />
      <button className="quiet" onClick={run}>Run this answer</button>
      {bad && <p className="bad" role="alert">{bad}</p>}
      {out && <div role="status">
        <p><b>{out.refused.length === 0 ? "Nothing was refused." : `${out.refused.length} refused.`}</b> {same
          ? "The verdict did not move." : `The verdict is now: ${TITLE[out.result.verdict].toLowerCase()}${out.result.due ? `, ${day(out.result.due)}` : ""}.`}</p>
        <Refusals list={out.refused} />
      </div>}
    </details>
  );
}

function drop<T>(from: Record<string, T>, key: string): Record<string, T> {
  const { [key]: _, ...rest } = from;
  return rest;
}

export function CallPage({ sample, setup, state, change }: Shared & { sample: SampleCall }) {
  const id = sample.id;
  const past = Boolean(sample.label);
  const [pastAnswers, setPastAnswers] = useState<Record<string, string>>({});
  const answers = past ? pastAnswers : state.answers[id] ?? {};
  const decide = (d: Decision | null) =>
    change((s) => ({ ...s, decisions: d ? { ...s.decisions, [id]: d } : drop(s.decisions, id) }));
  const decision = state.decisions[id];
  return (
    <>
      <a className="back" href={past ? "#/results" : "#/"}>{past ? "Back to test results" : "Back to today's calls"}</a>
      <h1>{sample.caller || `Past call ${id}`}</h1>
      <p className="intake"><b>Intake turned this down: {setup.reasons[sample.reason]}.</b> {sample.rep_note && `"${sample.rep_note}"`}{" "}
        Called {day(sample.called)}. Home state on the form: {setup.rules[sample.form_state]?.name}.</p>
      {past && <p className="intake"><b>The lawyer's answer: {TITLE[sample.label!].toLowerCase()}.</b> {sample.label_why}</p>}
      <Panel options={setup.options} who={{ call_id: id }} asOf={past ? sample.called : state.asOf} answers={answers} reading={state.readings[id] ?? null}
        setAnswer={(k, v) => {
          const next = v === null ? drop(answers, k) : { ...answers, [k]: v };
          if (past) setPastAnswers(next); else change((s) => ({ ...s, answers: { ...s.answers, [id]: next } }));
        }}
        setReading={(r) => change((s) => ({ ...s, readings: r ? { ...s.readings, [id]: r } : drop(s.readings, id) }))}>
        {past ? undefined : (r) => <Decide verdict={r.verdict} decision={decision} decide={decide} />}
      </Panel>
    </>
  );
}

const DID: Record<Decision, string> = {
  callback: "You put this caller on the call back list.", lawyer: "You sent this call to a lawyer.",
  keep: "You kept the turn-down. The caller is off the call back list." };

function Decide({ verdict, decision, decide }: { verdict: Result["verdict"]; decision?: Decision; decide: (d: Decision | null) => void }) {
  if (decision) return <p className="given" role="status">{DID[decision]} <button className="link" onClick={() => decide(null)}>Undo</button></p>;
  const main: Decision = verdict === "lawyer" ? "lawyer" : verdict === "declined" ? "keep" : "callback";
  return (
    <div className="decide">
      {(["callback", "lawyer", "keep"] as Decision[]).map((d) => (
        <button key={d} className={d === main ? "" : "quiet"} onClick={() => decide(d)}>
          {{ callback: "Put on call back list", lawyer: "Send to a lawyer", keep: "Keep turned down" }[d]}</button>))}
    </div>
  );
}

const EXAMPLE = `Agent: What happened?
Caller: I was hit by a county truck in Marietta. My wrist is broken.
Agent: When was that?
Caller: It happened sometime in January 2026.
Agent: That was a while ago. You should have called sooner.`;

export function OwnPage({ setup, state }: Shared) {
  const [f, setF] = useState({ text: "", reason: "too_old", state: "", born: "", called: state.asOf, caller: "" });
  const [sent, setSent] = useState<Record<string, unknown> | null>(null);
  const [round, setRound] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [reading, setReading] = useState<Pointer[] | null>(null);
  const [bad, setBad] = useState("");
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  function check(e: React.FormEvent) {
    e.preventDefault();
    if (!f.text.trim()) return setBad("Paste a transcript first.");
    if (!validDay(f.called)) return setBad("Pick the day of the call.");
    setBad("");
    setAnswers({});
    setReading(null);
    setSent({ ...f, born: f.born || null });
    setRound(round + 1);
  }
  return (
    <>
      <h1>Check a call you turned away</h1>
      <p className="note">Paste a transcript, one line per speaker. Start lines with "Agent:" or "Caller:". Lines without a name count as the caller. Nothing you paste is stored on the server. "Read with the model" sends the transcript, masked, to the connected model.</p>
      <form className="own" onSubmit={check}>
        <label className="wide">Transcript
          <textarea rows={8} value={f.text} maxLength={20000} onChange={set("text")} /></label>
        <label>Why intake turned it down
          <select value={f.reason} onChange={set("reason")}>{Object.entries(setup.reasons).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
        <label>Home state on the form
          <select value={f.state} onChange={set("state")}><option value="">Not given</option>
            {Object.entries(setup.rules).map(([k, v]) => <option key={k} value={k}>{v.name}</option>)}</select></label>
        <label>Caller's date of birth, if known <input type="date" min="1900-01-01" max="2099-12-31" value={f.born} onChange={set("born")} /></label>
        <label>Day of the call <input type="date" min="2000-01-01" max="2099-12-31" value={f.called} onChange={set("called")} /></label>
        <label>Caller's name, to mask it <input value={f.caller} maxLength={120} onChange={set("caller")} /></label>
        <div className="wide decide">
          <button>Check this call</button>
          <button type="button" className="quiet" onClick={() => { setF({ ...f, text: EXAMPLE, reason: "too_old", state: "GA", born: "1980-04-02" }); setBad(""); }}>Fill in an example</button>
        </div>
        {bad && <p className="bad wide" role="alert">{bad}</p>}
      </form>
      {sent && <Panel key={round} options={setup.options} who={{ own: sent }} asOf={sent.called as string} answers={answers} reading={reading}
        setAnswer={(k, v) => setAnswers(v === null ? drop(answers, k) : { ...answers, [k]: v })} setReading={setReading} />}
    </>
  );
}
