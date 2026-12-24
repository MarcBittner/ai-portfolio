import { useEffect, useRef, useState } from "react";
import { call } from "./api";
import { added, day, headline, load, nextUp, plural, share, stands, type Saved } from "./desk";
import { QuestionCard } from "./QuestionCard";
import type { Answer, Board, Clinic, Message, Sample, Settings, Week } from "./types";

const KEY = "clinic-shadow-week-launch-desk";
const read = () => { try { return load(localStorage.getItem(KEY)); } catch { return null; } };
const write = (s: Saved | null) => {
  try { if (s) localStorage.setItem(KEY, JSON.stringify(s)); else localStorage.removeItem(KEY); } catch { /* private mode: the page still works */ }
};
type State = { week: Week; own: boolean; settings: Settings; answers: Record<string, Answer>; board: Board };

export function App() {
  const [s, setS] = useState<State | null>(null);
  const [model, setModel] = useState(false);
  const [picked, setPicked] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ at: string; text: string } | null>(null);
  const [said, setSaid] = useState("");
  const [message, setMessage] = useState<(Message & { clinic: string }) | null>(null);
  const [writing, setWriting] = useState(false);
  const [copied, setCopied] = useState("");
  const [form, setForm] = useState<Settings | null>(null);
  const [holidays, setHolidays] = useState("");
  const [draft, setDraft] = useState<Week | null>(null);
  const [show, setShow] = useState("differ");
  const [failed, setFailed] = useState("");
  const panel = useRef<HTMLHeadingElement>(null);

  const start = async (saved: Saved | null) => {
    setFailed("");
    try {
      const d = await call<Sample>("/api/sample");
      let next: State = { week: d.week, own: false, settings: d.settings, answers: {}, board: d.board };
      if (saved) {
        const board = await call<Board>("/api/board", { week: d.week, ...saved }).catch(() => null);
        if (board) next = { ...next, ...saved, board };
      }
      setS(next); setModel(d.model); setForm(next.settings); setHolidays(next.settings.holidays.join(", ")); setDraft(d.week);
      setPicked((next.board.clinics.find((c) => c.decision === "Hold") ?? next.board.clinics[0]).clinic);
      setMessage(null); setSaid(""); setError(null); setShow("differ");
    } catch (e) { setFailed((e as Error).message); }
  };
  useEffect(() => { void start(read()); }, []);

  if (!s || !form || !draft) {
    return <main className="wait"><h1>Clinic shadow week launch desk</h1>{failed ? <><p role="alert">{failed}</p><button onClick={() => void start(read())}>Try again</button></> : <p role="status">Replaying the shadow week…</p>}</main>;
  }

  const run = async (at: string, work: () => Promise<void>) => {
    if (busy) return;
    setBusy(true); setError(null);
    try { await work(); } catch (e) { setError({ at, text: (e as Error).message }); } finally { setBusy(false); }
  };
  const replay = async (change: Partial<State>, note: (b: Board) => string) => {
    const next = { ...s, ...change };
    const board = await call<Board>("/api/board", { week: next.week, settings: next.settings, answers: next.answers });
    const answers = Object.fromEntries(Object.entries(next.answers).filter(([k]) => !board.unused.includes(k)));
    setS({ ...next, answers, board }); setMessage(null); setCopied(""); setSaid(note(board));
    if (!next.own) write({ answers, settings: next.settings });
    return board;
  };
  const effects = (before: Board, after: Board) => {
    const text = after.clinics.flatMap((c) => {
      const b = before.clinics.find((x) => x.clinic === c.clinic);
      if (!b) return [];
      const parts = [
        b.decision !== c.decision ? `${b.decision} becomes ${c.decision}` : "",
        b.wrong !== c.wrong ? `wrong provider ${b.wrong} to ${c.wrong}` : "", b.missed !== c.missed ? `missed nurse line ${b.missed} to ${c.missed}` : "",
        b.to_staff !== c.to_staff ? `left to staff ${b.to_staff} to ${c.to_staff}` : "",
      ].filter(Boolean);
      return parts.length ? [`${c.clinic}: ${parts.join(", ")}.`] : [];
    });
    return `Replayed ${after.clinics.reduce((n, c) => n + c.total, 0)} calls. ${text.join(" ") || "No clinic's numbers changed."}`;
  };
  const answer = (id: string, a: Answer) => run("questions", async () => { const before = s.board; await replay({ answers: { ...s.answers, [id]: added(s.answers[id], a) } }, (b) => effects(before, b)); showPanel(); });
  /** Puts the clinic's result in view: on a phone the pressed button is far below it. */
  const showPanel = (top = false) => requestAnimationFrame(() => {
    panel.current?.focus({ preventScroll: true });
    panel.current?.scrollIntoView({ block: top || window.innerWidth <= 860 ? "start" : "nearest" });
  });
  const pick = (name: string, top = false) => { setPicked(name); setMessage(null); setSaid(""); setError(null); showPanel(top); };
  const next = nextUp(s.board.clinics);
  const undo = (id: string) => run("questions", async () => { const before = s.board; const { [id]: _, ...rest } = s.answers; await replay({ answers: rest }, (b) => effects(before, b)); });
  const c = s.board.clinics.find((x) => x.clinic === picked) ?? s.board.clinics[0];
  const fault = (at: string) => error?.at === at && <p className="error" role="alert">{error.text}</p>;
  const limit = (k: keyof Settings["limits"], label: string, max: number) => (
    <div><label htmlFor={k}>{label}</label><input id={k} type="number" step="any" min={k === "min_calls" ? 1 : 0} max={max} value={form.limits[k]} onChange={(e) => setForm({ ...form, limits: { ...form.limits, [k]: Number(e.target.value) } })} /></div>
  );
  const rows = c.calls.filter((x) => show === "all" || x.outcome !== "Agrees");
  const L = s.settings.limits;

  return (
    <>
      <header>
        <div>
          <p className="kicker">Clinic shadow week launch desk</p>
          <h1>{headline(s.board.clinics, s.settings.go_live)}</h1>
          <p>For the person who launches a scheduling assistant at a health system. For one week it listened in while the clinics' own schedulers booked. Where the two differ, the clinic has to say who is right. Its answers decide who goes live.</p>
          <div className="row start">
            {next && <button disabled={busy} onClick={() => pick(next.clinic, true)}>Open the questions for {next.clinic}</button>}
            <button className="quiet" disabled={busy} onClick={() => { write(null); void start(null); }}>Reset sample data</button>
          </div>
        </div>
      </header>
      <main>
        <section aria-labelledby="h-board">
          <h2 id="h-board">1. Go or hold, clinic by clinic</h2>
          <div className="scroll" tabIndex={0} role="region" aria-label="Clinics">
            <table className="board cards">
              <thead><tr><th>Clinic</th><th>Decision</th><th>Earliest go-live</th><th>What stands in the way</th><th>Missed nurse line</th><th>Wrong provider</th><th>Left to staff</th><th>Calls</th></tr></thead>
              <tbody>{s.board.clinics.map((x) => (
                <tr key={x.clinic} className={x.clinic === c.clinic ? "on" : ""}>
                  <th scope="row"><button className="link" aria-pressed={x.clinic === c.clinic} onClick={() => pick(x.clinic)}>{x.clinic}</button></th>
                  <td><b className={x.decision === "Go" ? "tag" : "tag red"}>{x.decision}</b></td>
                  <td className="full" data-label="Earliest go-live">{day(x.go_live)}</td><td className="full" data-label="In the way">{stands(x)}</td>
                  <td data-label="Missed nurse line" className={x.failed.includes("nurse") ? "bad" : ""}>{x.missed}</td>
                  <td data-label="Wrong provider" className={x.failed.includes("wrong") ? "bad" : ""}>{x.wrong} ({share(x.wrong, x.booked)})</td>
                  <td data-label="Left to staff" className={x.failed.includes("staff") ? "bad" : ""}>{x.to_staff} ({share(x.to_staff, x.total)})</td>
                  <td data-label="Calls" className={x.failed.includes("calls") ? "bad" : ""}>{x.total}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
          <p className="small by">Limits: no missed nurse line call, at most {L.wrong_pct}% wrong provider, at most {L.staff_pct}% left to staff, at least {L.min_calls} calls. Red breaks a limit.</p>
        </section>

        <section className="detail" aria-labelledby="h-clinic">
          <h2 id="h-clinic" ref={panel} tabIndex={-1}>2. {c.clinic}: {c.decision}</h2>
          <div role="status">{said && <p className="notice">{said}</p>}</div>
          {fault("questions")}
          <Verdict c={c} planned={s.settings.go_live} />
          <h3>{c.questions.length ? `Open questions (${c.questions.length})` : "No open question"}</h3>
          <ul className="qs">{c.questions.map((q) => <QuestionCard key={`${q.id}/${q.calls.length}`} q={q} busy={busy} calls={c.calls} must={!!c.needed?.includes(q.id)} stuck={c.needed === null} onAnswer={(a) => void answer(q.id, a)} />)}</ul>
          {c.answered.length > 0 && <>
            <h3>Answered</h3>
            <ul className="done">{c.answered.map((a) => (
              <li key={a.id}><span>{a.note || (a.id.startsWith("term") ? `"${a.id.split("|")[2]}" stays with staff` : `The sheet is right about ${a.id.split("|")[2]}. ${plural(a.calls, "staff booking")} to correct`)}</span>
                <button className="quiet" disabled={busy} onClick={() => void undo(a.id)}>Undo</button></li>
            ))}</ul>
          </>}
        </section>

        <section aria-labelledby="h-msg">
          <h2 id="h-msg">3. Tell the clinic</h2>
          <p>A message with the questions, the day the answers are due and the go-live date they lead to.</p>
          <button disabled={busy} onClick={() => void run("message", async () => { setCopied(""); setWriting(true); try { setMessage({ ...await call<Message>("/api/message", { week: s.week, settings: s.settings, answers: s.answers, clinic: c.clinic }), clinic: c.clinic }); } finally { setWriting(false); } })}>{writing ? "Writing…" : "Write the message"}</button>
          {fault("message")}
          <div role="status">
            {message?.clinic === c.clinic && <>
              <p className="small by"><b className="tag">{message.written_by === "template" ? "Template" : "Model"}</b> {message.written_by === "template" ? `${message.note ? `${message.note} ` : "No language model is connected. "}You are reading the fixed template.` : `Written by ${message.written_by}. Code checked the names, dates and numbers. Read it before you send it.`}</p>
              <pre>{message.text}</pre>
              <button className="quiet" onClick={() => (navigator.clipboard?.writeText(message.text) ?? Promise.reject()).then(() => setCopied("Copied"), () => setCopied("Copying is blocked here. Select the text instead."))}>Copy message</button> <span>{copied}</span>
            </>}
          </div>
        </section>

        <section className="wide" aria-labelledby="h-calls">
          <h2 id="h-calls">4. The calls of {c.clinic}</h2>
          <label htmlFor="show">Show</label>
          <select id="show" value={show} onChange={(e) => setShow(e.target.value)}>
            <option value="differ">Calls that differ ({c.calls.filter((x) => x.outcome !== "Agrees").length})</option><option value="all">All calls ({c.total})</option>
          </select>
          {rows.length ? <div className="scroll tall" tabIndex={0} role="region" aria-label="Calls"><table className="cards">
            <thead><tr><th>Call</th><th>Reason</th><th>Age</th><th>Patient</th><th>Payer</th><th>Note</th><th>Staff booked</th><th>Assistant could book</th><th>Result</th></tr></thead>
            <tbody>{rows.map((x) => <tr key={x.id}><th scope="row">{x.id}</th><td data-label="Reason">{x.reason}</td><td data-label="Age">{x.age}</td><td data-label="Patient">{x.patient}</td><td data-label="Payer">{x.payer || "none"}</td><td data-label="Note" className="full">{x.note || "none"}</td><td data-label="Staff booked">{x.booked}</td><td data-label="Assistant could book">{x.assistant.join(" or ") || "Leaves it to staff"}</td><td data-label="Result" className="full"><b>{x.outcome}</b></td></tr>)}</tbody>
          </table></div> : <p>The assistant could have booked each call as staff did.</p>}
        </section>

        <section className="wide" aria-labelledby="h-set">
          <h2 id="h-set">5. Dates, limits and your own week</h2>
          <p>The limits are a starting point. Agree them with the health system before the week begins.</p>
          <form onSubmit={(e) => { e.preventDefault(); void run("settings", async () => { const before = s.board; await replay({ settings: { ...form, holidays: holidays.split(",").map((h) => h.trim()).filter(Boolean) } }, (b) => effects(before, b)); }); }}>
            <div className="fields">
              <div><label htmlFor="today">Today</label><input id="today" type="date" value={form.today} onChange={(e) => setForm({ ...form, today: e.target.value })} /></div>
              <div><label htmlFor="live">Planned go-live</label><input id="live" type="date" value={form.go_live} onChange={(e) => setForm({ ...form, go_live: e.target.value })} /></div>
              <div><label htmlFor="hol">Holidays</label><input id="hol" placeholder="2027-05-31, 2027-07-05" value={holidays} onChange={(e) => setHolidays(e.target.value)} /></div>
              {limit("min_calls", "Fewest calls", 5000)}{limit("wrong_pct", "Wrong provider, at most %", 100)}{limit("staff_pct", "Left to staff, at most %", 100)}
            </div>
            <button type="submit" disabled={busy}>Apply dates and limits</button>
            {fault("settings")}
          </form>
          <details>
            <summary>Replay your own shadow week</summary>
            <p>Paste invented or de-identified data only. The text is sent to the server for the replay and is not stored. A reload brings back the sample.</p>
            <div className="fields two">
              {([["rules", "Rule sheet"], ["words", "Word list"], ["calls", "Calls"], ["phrases", "Nurse line phrases"]] as const).map(([k, label]) => (
                <div key={k}><label htmlFor={`w-${k}`}>{label}</label><textarea id={`w-${k}`} className="mono" wrap="off" rows={9} value={draft[k]} onChange={(e) => setDraft({ ...draft, [k]: e.target.value })} /></div>
              ))}
            </div>
            <button disabled={busy} onClick={() => void run("own", async () => {
              const b = await replay({ week: draft, own: true, answers: {} }, (x) => `Replayed ${x.clinics.reduce((n, y) => n + y.total, 0)} calls of your own week.`);
              setPicked((b.clinics.find((x) => x.decision === "Hold") ?? b.clinics[0]).clinic); window.scrollTo({ top: 0 });
            })}>Replay this week</button>
            {fault("own")}
          </details>
        </section>
      </main>
      <footer>The health system, clinics, providers, patients and payers are invented. {model ? "A language model is connected for the message." : "No language model is connected to this copy."}</footer>
    </>
  );
}

function Verdict({ c, planned }: { c: Clinic; planned: string }) {
  const why = {
    nurse: `${plural(c.missed, "call")} that staff sent to the nurse line would have been booked as a visit. The limit is zero.`,
    wrong: `${c.wrong} of the ${c.booked} calls it would book go to a provider staff did not choose.`,
    staff: `It leaves ${c.to_staff} of ${c.total} calls to staff.`,
    calls: `${c.total} calls are too few to judge.`,
  };
  return (
    <>
      {c.failed.length > 0 && <ul>{c.failed.map((f) => <li key={f}>{why[f]}</li>)}</ul>}
      <p>
        {c.decision === "Go" ? <>It agrees with staff on {c.agrees} of {c.total} calls{c.corrected > 0 && `, ${plural(c.corrected, "staff booking")} ${c.corrected === 1 ? "is" : "are"} to be corrected,`} and can go live on <b>{day(c.go_live)}</b>.</>
          : c.go_live === null ? "Even if every open question is answered the way staff booked, this clinic stays over a limit. Go through the calls with the clinic."
            : c.go_live === planned ? <><b>{day(planned)} still works</b> if {c.needed!.length === 1 ? "the answer comes" : "the answers come"} by {day(c.answer_by)}. One day is kept to replay and one to freeze changes.</>
              : <><b>{day(planned)} is out of reach.</b> {c.more_days ? "The extra days of calls" : "The answers"} would have to be in by {day(c.planned_due)}. The first day that works is <b>{day(c.go_live)}</b>.</>}
      </p>
      <p className="small">With {c.booked} calls it would book and {c.wrong} wrong, the true share of wrong providers could still be as high as {c.bound}% (95% upper bound). {c.answered.length > 0 && "These calls also shaped the answers, so new calls may go worse. "}Keep listening in after go-live.</p>
    </>
  );
}
