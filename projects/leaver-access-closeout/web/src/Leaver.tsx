import { Fragment, useEffect, useRef, useState } from "react";
import { DAY, parseWhen, show, showShort, span, stamp } from "./lib/dates";
import { answer, except, markSent, NOBODY, NONE, pick, readySteps, sign, tell, viewOf, type Desk, type LeaverView, type Path, type State, type Step } from "./lib/desk";
import type { Person } from "./lib/people";
import { closingRecord } from "./lib/record";
import { carryOut, freshExports } from "./lib/sample";
import { script } from "./lib/script";
import { SYSTEM } from "./lib/systems";
import { download, slug } from "./download";

const STATE: Record<State, string> = { open: "Open", lingering: "Not finished", unproven: "Not proven", ask: "Whose is it?", sent: "Sent, not proven", accepted: "Accepted", closed: "Closed", due: "In use" };
const STATUS: Record<Step["status"], string> = { ready: "Ready", "needs-person": "Choose a person", waits: "Waits for the new administrator", sent: "Sent, not proven", later: "On the last day", manual: "By hand" };

type Props = { desk: Desk; l: LeaverView; people: Person[]; change: (d: Desk, note?: string) => void; toExports: () => void; scroll: boolean };
const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

function summary(l: LeaverView, asOf: number): string {
  const n = (s: State) => l.paths.filter((p) => p.state === s).length;
  if (l.person.id === NOBODY) return "Give each account an owner, or have it removed.";
  if (l.verdict === "leaving") return `${plural(n("due"), "entry", "entries")} to close on the last day. ${l.steps.some((s) => s.when === "before") ? "Some work has to be handed over before that." : "Nothing has to be handed over before that."}`;
  if (l.verdict === "closed") return `Every way in is closed, and an export taken after the last day shows it.`;
  if (l.verdict === "open") return `${plural(n("open"), "way in is", "ways in are")} open, ${span(asOf - l.person.lastDay!)} after the last day.`;
  const parts = [n("ask") && plural(n("ask"), "account needs an answer", "accounts need an answer"), n("unproven") && plural(n("unproven"), "entry has no proof", "entries have no proof"),
    n("sent") && plural(n("sent"), "removal waits for proof", "removals wait for proof"), n("lingering") && plural(n("lingering"), "entry is not finished", "entries are not finished")].filter(Boolean);
  return `No way in is known to be open, but ${parts.join(", ") || "the proof is missing"}.`;
}

export function Leaver({ desk, l, people, change, toExports, scroll }: Props) {
  const [by, setBy] = useState("");
  const [error, setError] = useState("");
  const box = useRef<HTMLElement>(null);
  // On a phone the list fills the screen, so a chosen person would open out of sight.
  useEffect(() => { if (scroll) box.current?.scrollIntoView(); }, [scroll]);
  const p = l.person, stray = p.id === NOBODY, sample = desk.mode === "sample";
  const ready = readySteps(l), stuck = l.steps.filter((s) => s.status === "needs-person" || s.status === "waits").length;
  const go = () => change(sample ? carryOut(desk, p.id) : markSent(desk, p.id),
    `${plural(ready.length, "step")} ${sample ? "sent" : "marked as sent"}.${stuck ? ` ${plural(stuck, "step waits", "steps wait")} for a decision.` : ""} Only a newer export proves that it worked.`);
  const fresh = () => {
    const next = freshExports(desk), after = viewOf(next, p.id);
    const left = after?.paths.filter((x) => !["closed", "accepted", "due"].includes(x.state)).length ?? 0;
    change(next, `New exports taken ${showShort(next.asOf)}. ${left ? `${plural(left, "entry", "entries")} for ${stray ? "accounts without an owner" : p.name} still not closed.` : "Nothing is left open here."}`);
  };
  return (
    <article className="leaver" ref={box}>
      <div className={`verdict v-${l.verdict}`}>
        <h3>{p.name}</h3>
        <p>{stray ? p.title : <>{p.title}. {l.phase === "leaving" ? "Last day" : "Left"} {show(p.lastDay!)}{p.involuntary ? ", let go" : ""}.{p.ticket && ` Ticket ${p.ticket} says ${p.ticketClosed ? "closed" : "open"}.`}</>}</p>
        <p className="big">{l.reopened ? "This was signed as closed, and it is open again. " : ""}{summary(l, desk.asOf)}</p>
        {l.blockers.map((b) => <p key={b}>{b}</p>)}
      </div>

      {l.usedAfter.length > 0 && <Handoff desk={desk} l={l} change={change} />}

      <section>
        <h4>Ways in</h4>
        {l.paths.length ? <div className="scroll"><table>
          <thead><tr><th>Where</th><th>Way in</th><th>State</th><th>What the export shows</th><th>Survives closing the main sign-in?</th></tr></thead>
          <tbody>{l.paths.map((x) => <Row key={x.id} x={x} desk={desk} l={l} people={people} change={change} />)}</tbody>
        </table></div> : <p>No account of this person is in any loaded export.</p>}
      </section>

      <section>
        <h4>Order of work</h4>
        {l.steps.length === 0 ? <p>{l.paths.some((x) => x.state === "ask") ? "Nothing to do until you have answered whose account it is." : "Nothing left to do."}</p> : <ol className="steps">
          {l.steps.map((s) => <StepItem key={s.id} s={s} l={l} people={people} onPick={(id) => change(pick(desk, `${p.id}/${s.id}`, id))} />)}
        </ol>}
        <div className="buttons">
          {l.steps.length > 0 && <button className="main" disabled={!ready.length} onClick={go}>{sample ? "Carry out ready steps" : "Mark ready steps as sent"} ({ready.length})</button>}
          {sample ? <button className={ready.length ? "" : "main"} onClick={fresh}>Take fresh exports</button> : <button onClick={toExports}>Load new exports</button>}
          {l.steps.length > 0 && <button onClick={() => download(`${slug(p.name)}-removal.ps1`, script(desk, p.id))}>Download script (PowerShell)</button>}
        </div>
        {l.steps.length > 0 && <details><summary>Show the script</summary><pre>{script(desk, p.id)}</pre></details>}
      </section>

      {!stray && l.phase === "left" && <section>
        <h4>Sign-off</h4>
        {l.signed && <p>Signed by {l.signed.by} on {show(l.signed.at)}. <button onClick={() => download(`${slug(p.name)}-closing-record.csv`, closingRecord(desk, p.id))}>Download closing record</button></p>}
        {(!l.signed || l.reopened) && <form className="buttons" onSubmit={(e) => { e.preventDefault(); const r = sign(desk, p.id, by); setError(r.error ?? ""); if (!r.error) change(r.desk, `${p.name} is signed as closed.`); }}>
          <label>Your name <input value={by} maxLength={80} onChange={(e) => setBy(e.target.value)} /></label>
          <button className="main">Sign as closed</button>
        </form>}
        {error && <p className="error" role="alert">{error}</p>}
      </section>}
    </article>
  );
}

/** Lets a long address break after its @ instead of in the middle of a word. */
function Label({ text }: { text: string }) {
  const [a, ...rest] = text.split("@");
  return <>{a}{rest.map((r, i) => <Fragment key={i}>@<wbr />{r}</Fragment>)}</>;
}

function Handoff({ desk, l, change }: { desk: Desk; l: LeaverView; change: Props["change"] }) {
  const [copied, setCopied] = useState("");
  const text = l.usedAfter.map((x) => `${l.person.name} (${l.person.id}) left on ${show(l.person.lastDay!)}. The account ${x.label} in ${SYSTEM[x.system].name} was used on ${show(x.usedAt!)}, ${span(x.usedAt! - l.person.lastDay!)} later.${x.reaches ? " It reaches member records." : ""} Source: ${x.evidence?.file}${x.evidence?.line ? `, line ${x.evidence.line}` : ""}. Please keep the access log and decide whether this needs a breach assessment.`).join("\n");
  return (
    <section className="handoff">
      <h4>Used after the last day</h4>
      <blockquote>{text}</blockquote>
      <div className="buttons">
        <button onClick={() => navigator.clipboard ? navigator.clipboard.writeText(text).then(() => setCopied("Copied."), () => setCopied("Copy it by hand.")) : setCopied("Copy it by hand.")}>Copy note</button> <span>{copied}</span>
        <label className="check"><input type="checkbox" checked={!!desk.told[l.person.id]} onChange={(e) => change(tell(desk, l.person.id, e.target.checked))} /> Passed to the security lead</label>
      </div>
    </section>
  );
}

function Row({ x, desk, l, people, change }: { x: Path; desk: Desk; l: LeaverView; people: Person[]; change: Props["change"] }) {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const [until, setUntil] = useState(stamp(desk.asOf + 7 * DAY).slice(0, 10));
  const [error, setError] = useState("");
  const stray = l.person.id === NOBODY;
  const say = (id: string, note: string) => change(answer(desk, x.id, id), note);
  return (
    <tr>
      <td>{SYSTEM[x.system].name}{x.reaches && <small>Reaches member records</small>}</td>
      <td className="way"><Label text={x.label} />{x.how !== "by address" && <small>Matched: {x.how}</small>}</td>
      <td><em className={`chip s-${x.state}`}>{STATE[x.state]}</em></td>
      <td className="shows">{x.why}
        {x.usedAt !== undefined && <strong> Used {showShort(x.usedAt)}, after the last day.</strong>}
        {x.evidence && <small>{x.evidence.file}{x.evidence.line ? `, line ${x.evidence.line}` : ""}, taken {showShort(x.evidence.takenAt)}</small>}
        {x.state === "ask" && !stray && <div className="buttons">
          {x.candidates!.map((c) => <button key={c.id} onClick={() => say(c.id, `${x.label} now belongs to ${c.name}, ${c.id}.`)}>{c.id} {c.name}, {c.title || "no title"}{c.lastDay !== null ? " (left)" : ""}</button>)}
          <button onClick={() => say(NONE, `${x.label} moved to the accounts without an owner.`)}>None of them</button>
        </div>}
        {x.state === "ask" && stray && <div className="buttons">
          <label>Keep, owned by <select value="" onChange={(e) => say(e.target.value, `${x.label} is now owned by ${people.find((q) => q.id === e.target.value)?.name}.`)}>
            <option value="" disabled>Choose</option>{people.filter((q) => q.lastDay === null).map((q) => <option key={q.id} value={q.id}>{q.name}, {q.title || q.id}</option>)}</select></label>
          <button onClick={() => say(NOBODY, `${x.label} is in the order of work, to be removed.`)}>Remove it</button>
        </div>}
        {x.state === "lingering" && (x.kind !== "device" || /pending/i.test(x.row?.["device state"] ?? "")) && !open && <div><button className="small" onClick={() => setOpen(true)}>Accept for now</button></div>}
        {x.state === "lingering" && open && <form className="buttons" onSubmit={(e) => { e.preventDefault(); const r = except(desk, l.person.id, x.id, reason, parseWhen(until)); setError(r.error ?? ""); if (!r.error) change(r.desk, "Accepted. It comes back on the date you set."); }}>
          <label>Reason <input value={reason} maxLength={200} onChange={(e) => setReason(e.target.value)} /></label>
          <label>Check again on <input type="date" value={until} onChange={(e) => setUntil(e.target.value)} /></label>
          <button>Accept</button><button type="button" onClick={() => { setOpen(false); setError(""); }}>Cancel</button>
        </form>}
        {error && <p className="error" role="alert">{error}</p>}
      </td>
      <td className="survives">{x.outlives}</td>
    </tr>
  );
}

function StepItem({ s, l, people, onPick }: { s: Step; l: LeaverView; people: Person[]; onPick: (id: string) => void }) {
  return (
    <li>
      <div className="step"><strong>{s.title}</strong> <em className={`chip t-${s.status}`}>{s.when === "before" && s.status === "ready" ? "Ready, before the last day" : STATUS[s.status]}</em></div>
      <p>{s.why}</p>
      {s.choose && s.status !== "sent" && <label>{s.choose} <select value={s.pick ?? ""} onChange={(e) => onPick(e.target.value)}>
        <option value="" disabled>Choose</option>{people.filter((q) => q.id !== l.person.id).map((q) => <option key={q.id} value={q.id}>{q.name}, {q.title || q.id}</option>)}</select></label>}
      {s.refusal && <p className="error" role="alert">Refused: {s.refusal}</p>}
    </li>
  );
}
