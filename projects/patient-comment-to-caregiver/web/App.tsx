import { useCallback, useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { call, uuid, type Checked, type Piece, type Preview, type Saved, type State } from "./api.js";
import { FAULTS } from "./faults.js";
import { sampleVisits } from "../server/sample.js";

const ROUTE: Record<Piece["route"], { label: string; count: (n: number) => string }> = {
  send: { label: "Thank-you board", count: (n) => `${n} on the thank-you board` },
  private: { label: "For the caregiver, not on the board", count: (n) => `${n} only for the caregiver` },
  hold: { label: "Needs a decision", count: (n) => `${n} ${n === 1 ? "needs" : "need"} a decision` },
  manager: { label: "Unit manager", count: (n) => `${n} for the unit manager` },
  safety: { label: "Safety review", count: (n) => `${n} for safety review` },
  none: { label: "Nothing to pass on", count: (n) => `${n} with nothing to pass on` },
};
const ORDER: Piece["route"][] = ["send", "private", "hold", "manager", "safety", "none"];
const JOBS = ["Nurse", "Nursing assistant", "Physical therapist", "Respiratory therapist"];
const TABS = ["waiting", "board", "write", "roster"] as const;
type Tab = (typeof TABS)[number];
const tabNow = (): Tab => TABS.find((t) => location.hash === `#${t}`) ?? "waiting";

const countOf = (ps: { route: Piece["route"] }[]) => ORDER.map((r) => [r, ps.filter((p) => p.route === r).length] as const).filter(([, n]) => n).map(([r, n]) => ROUTE[r].count(n));

const partsOf = (ps: { route: Piece["route"] }[]) => `${ps.length} ${ps.length === 1 ? "part" : "parts"}: ${countOf(ps).join(", ")}`;
const day = (d: string) => new Date(`${d}T00:00:00Z`).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
const stay = (v: { from: string; to: string }) => `${day(v.from)} to ${day(v.to)}, ${v.to.slice(0, 4)}`;

function verdict({ p, watch }: { p: Preview; watch: string }): string {
  if (watch) {
    const i = p.pieces.findIndex((x) => x.text.includes(watch));
    if (i >= 0) return `The check, part ${i + 1}: ${ROUTE[p.pieces[i].route].label}. ${p.pieces[i].reasons.join(" ")}`;
    const out = p.rejected.find((x) => x.quote.includes(watch));
    if (out) return `The check: thrown out. ${out.why}`;
  }
  return `After the check: ${countOf(p.pieces).join(", ")}${p.rejected.length ? `, ${p.rejected.length} thrown out` : ""}.`;
}

function Marked({ text, pieces, over, onOver }: { text: string; pieces: Piece[]; over: number; onOver: (i: number) => void }) {
  const out: ReactNode[] = [];
  let at = 0;
  pieces.forEach((p, i) => {
    out.push(text.slice(at, p.start));
    out.push(<mark key={i} className={`r-${p.route}${over === i ? " over" : ""}`} onMouseEnter={() => onOver(i)} onMouseLeave={() => onOver(-1)}><b>{i + 1}</b>{text.slice(p.start, p.end)}</mark>);
    at = p.end;
  });
  return <p className="comment">{out}{text.slice(at)}</p>;
}

function Parts({ pieces, nameOf, watch, over, onOver }: { pieces: Piece[]; watch: string; nameOf: (id: string) => string; over: number; onOver: (i: number) => void }) {
  return (
    <ol className="parts">
      {pieces.map((p, i) => (
        <li key={i} className={over === i || (watch && p.text.includes(watch)) ? "over" : ""} onMouseEnter={() => onOver(i)} onMouseLeave={() => onOver(-1)}>
          <span className={`num r-${p.route}`}>{i + 1}</span>
          <div>
            <b>{ROUTE[p.route].label}{["send", "private"].includes(p.route) && (p.caregiverIds.length ? `: ${p.caregiverIds.map(nameOf).join(", ")}` : p.team ? ": the whole team" : "")}</b>
            <span>{p.reasons.join(" ")}</span>
            {p.route === "send" && p.publicText !== p.text && <span>Others read: “{p.publicText}”</span>}
          </div>
        </li>
      ))}
    </ol>
  );
}

function Held({ p, s, act, busy }: { p: Saved; s: State; act: (path: string, body: unknown, say: string) => void; busy: boolean }) {
  const there = s.people.filter((c) => c.shifts.some((x) => x.visit === p.visitId));
  const [who, setWho] = useState("");
  const decide = (action: string, say: string, caregiverIds: string[] = []) => act(`pieces/${p.id}/decide`, { action, caregiverIds }, say);
  const label = (id: string) => {
    const c = s.people.find((x) => x.id === id)!;
    return `${c.name}, ${c.shifts.filter((x) => x.visit === p.visitId).map((x) => x.shift).join(" and ")} shift`;
  };
  const likely = p.candidates.filter((id) => there.some((c) => c.id === id));
  return (
    <li className="card">
      <blockquote>{p.text}</blockquote>
      <p className="why">{p.reasons.join(" ")}</p>
      <div className="row">
        {likely.slice(0, 3).map((id) => <button key={id} disabled={busy} onClick={() => decide("send", `Sent to ${label(id)}.`, [id])}>Thank {label(id)}</button>)}
      </div>
      <div className="row">
        <label>Somebody else <select value={who} onChange={(e) => setWho(e.target.value)}><option value="">Choose</option>{there.map((c) => <option key={c.id} value={c.id}>{label(c.id)}</option>)}</select></label>
        <button className="quiet" disabled={busy || !who} onClick={() => decide("send", `Sent to ${label(who)}.`, [who])}>Thank them</button>
        <button className="quiet" disabled={busy} onClick={() => decide("manager", "Moved to the unit manager.")}>To the unit manager</button>
        <button className="quiet" disabled={busy} onClick={() => decide("safety", "Moved to safety review.")}>To safety review</button>
        <button className="quiet" disabled={busy} onClick={() => decide("drop", "Closed. Nothing was passed on.")}>Pass nothing on</button>
      </div>
    </li>
  );
}

export function App() {
  const [s, setS] = useState<State | null>(null);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [at, setAt] = useState<number | null>(null);
  const [preview, setPreview] = useState<{ p: Preview; said: string; watch: string } | null>(null);
  const [draft, setDraft] = useState<string | null>(null);
  const [over, setOver] = useState(-1);
  const [tab, setTab] = useState<Tab>(tabNow);
  const [write, setWrite] = useState({ visitId: "v2", text: sampleVisits[1].comment, key: uuid() });
  const [sent, setSent] = useState<{ visitId: string; text: string; key: string } | null>(null);
  const [add, setAdd] = useState({ visitId: "v1", name: "", goesBy: "", role: "Nurse", shift: "day" });
  const lock = useRef(false);
  const head = useRef<HTMLDivElement>(null);

  const load = useCallback(async () => setS(await call<State>("state")), []);
  useEffect(() => { load().catch((e: Error) => setError(e.message)); }, [load]);

  useEffect(() => {
    const go = () => { setTab(tabNow()); setNote(""); setError(""); };
    window.addEventListener("hashchange", go);
    return () => window.removeEventListener("hashchange", go);
  }, []);

  const run = async (work: () => Promise<string | void>) => {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    setError("");
    setNote("");
    try {
      setNote((await work()) ?? "");
    } catch (e) {
      setError((e as Error).message);
      await load().catch(() => {});
    } finally {
      lock.current = false;
      setBusy(false);
    }
  };
  const act = (path: string, body: unknown, say: string) => run(async () => { await call(path, body); await load(); return say; });

  if (!s) return <main><h1>Patient comment to caregiver</h1><p role="status">{error || "Loading the sample…"}</p>{error && <button onClick={() => { setError(""); load().catch((e: Error) => setError(e.message)); }}>Try again</button>}</main>;

  const now = s.comments.find((c) => c.id === at) ?? s.comments[0];
  const visit = s.visits.find((v) => v.id === now.visitId)!;
  const nameOf = (id: string) => s.people.find((c) => c.id === id)?.name ?? id;
  const seen: Checked = preview?.p ?? now;
  const isSample = now.text === sampleVisits[0].comment;
  const waiting = s.held.length + s.safety.length + s.manager.length;
  const tryAnswer = (answer: string | undefined, said: string, watch = "") => run(async () => {
    const p = await call<Preview>("check", { commentId: now.id, ...(answer === undefined ? {} : { answer }) });
    setPreview({ p, said, watch });
    head.current?.scrollIntoView({ block: "nearest" });
    if (draft !== null || answer === undefined) setDraft(p.answer);
  });
  const post = (c: { visitId: string; text: string; key: string }) => run(async () => {
    const r = await call<{ commentId: number; repeated: boolean }>("comments", c);
    const fresh = await call<State>("state");
    setS(fresh);
    setSent(c);
    setWrite({ ...c, text: r.repeated ? write.text : "", key: r.repeated ? write.key : uuid() });
    if (r.repeated) return "The server had this comment already. It gave the first result again: no second thank-you, no second points.";
    setAt(r.commentId);
    setPreview(null);
    setDraft(null);
    return `Saved. ${partsOf(fresh.comments.find((k) => k.id === r.commentId)?.pieces ?? [])}. See the top of the page.`;
  });

  return (
    <main>
      <header>
        <div>
          <h1>Patient comment to caregiver</h1>
          <p>For hospital staff who read patient feedback. One comment can hold thanks, a complaint and a medication error. This app splits it, finds the right caregiver for the thanks, and keeps the rest off the thank-you board.</p>
          {isSample && <p><b>Start here:</b> press “{FAULTS[0].name}” and see how the check stops a wrong AI answer.</p>}
        </div>
      </header>
      {(error || note) && <div className={error ? "msg bad" : "msg"} role={error ? "alert" : "status"}><span>{error || note}</span><button className="quiet" onClick={() => { setError(""); setNote(""); }}>Close</button></div>}
      {busy && <div className="msg wait" role="status">Working…{s.model && " A model can take up to 25 seconds."}</div>}

      <section className="top">
        <div className="head" ref={head}>
          <h2>{preview ? "Test of an answer. Nothing is saved." : `One comment, ${partsOf(seen.pieces)}.`}</h2>
          {preview && <p><b>{preview.said}</b> {verdict(preview)}</p>}
          {preview && <button className="quiet" onClick={() => { setPreview(null); setDraft(null); }}>Back to the saved result</button>}
        </div>
        <div className="two">
          <div>
            <p className="meta">{visit.unit}, room {visit.room}, {visit.patient}. Stay {stay(visit)}.
              {s.comments.length > 1 && <> <label>Comment <select value={now.id} onChange={(e) => { setAt(Number(e.target.value)); setPreview(null); setDraft(null); }}>{s.comments.map((c) => <option key={c.id} value={c.id}>{c.text.slice(0, 40)}…</option>)}</select></label></>}</p>
            <Marked text={now.text} pieces={seen.pieces} over={over} onOver={setOver} />
            <p className="meta">Split by: {preview ? preview.p.source || "the answer under test" : now.source}. Checked by: code, on the roster of this stay.</p>
            {isSample && <div className="faults">
              <h3>Try a bad AI answer</h3>
              <p>Each button feeds the check a different mistake. Nothing is saved.</p>
              <div className="row">{FAULTS.map((f) => <button key={f.name} className={f === FAULTS[0] ? "" : "quiet"} disabled={busy} aria-pressed={preview?.said === f.said}
                onClick={() => tryAnswer(JSON.stringify({ pieces: f.make(JSON.parse(now.answer).pieces) }, null, 2), f.said, f.watch)}>{f.name}</button>)}</div>
            </div>}
            <div className="row">
              {s.model && <button className="quiet" disabled={busy} onClick={() => tryAnswer(undefined, "A new answer from the model.")}>Ask the model to read it</button>}
              <button className="quiet" onClick={() => setDraft(draft === null ? preview?.p.answer ?? now.answer : null)}>{draft === null ? "Edit the answer yourself" : "Close the editor"}</button>
            </div>
            {draft !== null && <div className="editor">
              <label>The answer as JSON<textarea rows={12} spellCheck={false} value={draft} onChange={(e) => setDraft(e.target.value)} /></label>
              <button disabled={busy} onClick={() => tryAnswer(draft, "Your own answer.")}>Check this answer</button>
            </div>}
          </div>
          <div>
            <Parts pieces={seen.pieces} watch={preview?.watch ?? ""} nameOf={nameOf} over={over} onOver={setOver} />
            {seen.rejected.map((r, i) => <p key={i} className="thrown"><b>Thrown out:</b> “{r.quote}” {r.why}</p>)}
          </div>
        </div>
      </section>

      <nav>
        {([["waiting", `Waiting for a person (${waiting})`], ["board", "Thank-you board"], ["write", "Write a comment"], ["roster", "Who worked when"]] as [Tab, string][]).map(([k, t]) =>
          <button key={k} aria-pressed={tab === k} onClick={() => { location.hash = k; }}>{t}</button>)}
      </nav>

      {tab === "waiting" && <section>
        <h2>Parts that need a decision</h2>
        {s.held.length ? <ul className="cards">{s.held.map((p) => <Held key={p.id} p={p} s={s} act={act} busy={busy} />)}</ul> : <p>Nothing waits.</p>}
        <h2>Safety review</h2>
        {s.safety.length ? <ul className="cards">{s.safety.map((p) => <li key={p.id} className="card"><blockquote>{p.text}</blockquote><p className="why">{p.reasons.join(" ")}</p><button className="quiet" disabled={busy} onClick={() => act(`pieces/${p.id}/decide`, { action: "read" }, "Marked as read.")}>Mark as read</button></li>)}</ul> : <p>Nothing waits.</p>}
        <h2>Unit manager</h2>
        {s.manager.length ? <ul className="cards">{s.manager.map((p) => <li key={p.id} className="card"><blockquote>{p.text}</blockquote><p className="why">{p.reasons.join(" ")}</p><button className="quiet" disabled={busy} onClick={() => act(`pieces/${p.id}/decide`, { action: "read" }, "Marked as read.")}>Mark as read</button></li>)}</ul> : <p>Nothing waits.</p>}
      </section>}

      {tab === "board" && <section className="two">
        <div>
          <h2>What the unit reads</h2>
          {s.board.items.length ? <ul className="cards">{s.board.items.map((p) => <li key={p.id} className="card">
            {p.route === "private" ? <p><b>{p.caregiverIds.map(nameOf).join(", ") || "The whole team"}</b> got a thank-you that names a treatment. The words stay off this board.</p>
              : <><blockquote>{p.publicText}</blockquote><p><b>For {p.caregiverIds.map(nameOf).join(", ") || "the whole team"}</b></p></>}
            <div className="row">{p.caregiverIds.map((id) => <button key={id} className="quiet" disabled={busy} onClick={() => act(`pieces/${p.id}/not-me`, { caregiverId: id }, `${nameOf(id)} gave the thanks back. They wait for a person again.`)}>{nameOf(id)}: this was not me</button>)}</div>
          </li>)}</ul> : <p>No thanks yet.</p>}
        </div>
        <div>
          <h2>Points</h2>
          <p>A caregiver gets 10 points when a patient thanks them. More thanks from the same stay add no points.</p>
          <div className="scroll"><table><thead><tr><th>Caregiver</th><th>Job</th><th>Thanks</th><th>Points</th></tr></thead><tbody>{s.board.people.map((c) => <tr key={c.id}><td>{c.name}</td><td>{c.role}</td><td>{c.thanks}</td><td><b>{c.points}</b></td></tr>)}</tbody></table></div>
          <h3>Points entries</h3>
          <ul>{s.ledger.map((l, i) => <li key={i}>{nameOf(l.caregiverId)}: {l.points > 0 ? "+" : ""}{l.points}, {l.why}</li>)}</ul>
        </div>
      </section>}

      {tab === "write" && <section>
        <h2>Write a comment as a patient</h2>
        <form onSubmit={(e: FormEvent) => { e.preventDefault(); post(write); }}>
          <label>Your stay <select value={write.visitId} onChange={(e) => setWrite({ ...write, visitId: e.target.value })}>{s.visits.map((v) => <option key={v.id} value={v.id}>{v.unit}, room {v.room}, {stay(v)}</option>)}</select></label>
          <label>Your comment<textarea className="big" rows={5} maxLength={3000} value={write.text} onChange={(e) => setWrite({ ...write, text: e.target.value })} /></label>
          <div className="row"><button disabled={busy || !write.text.trim()}>Send the comment</button>
            <button type="button" className="quiet" disabled={busy || !sent} onClick={() => sent && post(sent)}>Send the same one again</button></div>
          <p className="meta">The second button acts like a phone that lost its signal and sends the comment twice.</p>
        </form>
      </section>}

      {tab === "roster" && <section>
        <h2>Who worked when</h2>
        <p>The check sends thanks only to people on the roster of the patient's stay.</p>
        <div className="scroll"><table><thead><tr><th>Caregiver</th><th>Patients say</th><th>Job</th>{s.visits.map((v) => <th key={v.id}>{v.unit}, {stay(v)}</th>)}</tr></thead>
          <tbody>{s.people.map((c) => <tr key={c.id}><td>{c.name}</td><td>{c.goesBy || "-"}</td><td>{c.role}</td>{s.visits.map((v) => <td key={v.id}>{c.shifts.filter((x) => x.visit === v.id).map((x) => x.shift).join(", ") || "-"}</td>)}</tr>)}</tbody></table></div>
        <h3>Add a caregiver</h3>
        <form className="row" onSubmit={(e) => { e.preventDefault(); act("caregivers", add, `${add.name} is on the roster.`); setAdd({ ...add, name: "", goesBy: "" }); }}>
          <label>Name <input required maxLength={80} value={add.name} onChange={(e) => setAdd({ ...add, name: e.target.value })} /></label>
          <label>Short name <input maxLength={80} value={add.goesBy} onChange={(e) => setAdd({ ...add, goesBy: e.target.value })} /></label>
          <label>Job <select value={add.role} onChange={(e) => setAdd({ ...add, role: e.target.value })}>{JOBS.map((j) => <option key={j}>{j}</option>)}</select></label>
          <label>Stay <select value={add.visitId} onChange={(e) => setAdd({ ...add, visitId: e.target.value })}>{s.visits.map((v) => <option key={v.id} value={v.id}>{v.unit}</option>)}</select></label>
          <label>Shift <select value={add.shift} onChange={(e) => setAdd({ ...add, shift: e.target.value })}><option>day</option><option>night</option></select></label>
          <button disabled={busy}>Add to the roster</button>
        </form>
      </section>}
      <footer>All patients, caregivers, units and comments are invented. Do not enter real patient data. <span className="reset"><button className="quiet" disabled={busy} onClick={() => run(async () => { await call("reset", {}); await load(); setAt(null); setPreview(null); setDraft(null); setSent(null); setAdd({ visitId: "v1", name: "", goesBy: "", role: "Nurse", shift: "day" }); setWrite({ visitId: "v2", text: sampleVisits[1].comment, key: uuid() }); return "The sample is back."; })}>Reset sample data</button></span></footer>
    </main>
  );
}
