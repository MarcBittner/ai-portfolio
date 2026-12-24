import { type CSSProperties, useState } from "react";
import { MAX_CHARS } from "./csv";
import { show, toDay } from "./dates";
import { type Action, type Desk, type Entry, type Stage, hasRevision, reviewNotes, rollForward, runwayText } from "./desk";
import { download } from "./download";
import { DateField, NumberField } from "./fields";
import { PROGRAMS } from "./programs";
import { type FileId, type Paper, type Point, type Review, LABELS } from "./review";
import type { Runway } from "./runway";
import { frequencyLabel } from "./sampling";

type Run = (a: Action, done?: string) => boolean;
interface Props { desk: Desk; entry: Entry; r: Review; w: Runway | null; stage: Stage; run: Run; message: string }

export function Detail({ desk, entry, r, w, stage, run, message }: Props) {
  const p = entry.paper, id = p.id, prog = PROGRAMS[p.program];
  const many = prog.noun[1];
  const conclusion = p.conclusion === "effective" ? "effective" : "not effective";
  const blocks = r.points.filter((x) => x.level === "blocks"), skip = r.points.filter((x) => x.level === "skip"), notes = r.points.filter((x) => x.level === "note");
  const openCount = blocks.filter((x) => !x.accepted).length;
  return (
    <article>
      <h2><span className="ref">{p.ref}</span> {p.title}</h2>
      <p className="sub">{prog.control} {p.system}, tested by {p.preparer}.</p>

      <div className={`verdict ${r.outcome}`}>
        <h3>{r.headline}</h3>
        <p>{r.reason}{r.outcome === "effective" && ` ${rollForward(desk, entry)}`}</p>
        {r.outcome !== "unreadable" && <ul className="facts">
          <li><b>{r.population}</b> {many} in the period</li>
          <li><b>{r.required}</b> to test, as for a {frequencyLabel(r.frequency)} control</li>
          <li><b>{r.tested}</b> tested</li>
          <li><b>{r.exceptions}</b> failed</li>
        </ul>}
      </div>

      <div className="actions">
        {stage === "returned" ? <>
          {hasRevision(entry) ? <><p>With the preparer. In this sample the corrected files are ready.</p><button className="main" onClick={() => run({ type: "revise", id }, "Corrected files loaded and tested again.")}>Load corrected files</button></>
            : <p>With the preparer. Put the corrected files in under Files to test again.</p>}
        </> : <>
          {stage !== "signed" && <button className="main" disabled={!r.canSign} onClick={() => run({ type: "sign", id }, "Signed. The sign-off lapses if the files or the policy change.")}>{p.conclusion === "effective" ? "Sign as effective" : "Sign as not effective"}</button>}
          {!r.canSign && <button className={stage === "signed" ? "" : "main alt"} onClick={() => run({ type: "return", id }, "Returned to the preparer with the points below.")}>Return to preparer</button>}
        </>}
        <button onClick={() => download(`${p.ref}-review-notes.txt`.replace(/\s/g, "-"), reviewNotes(desk, entry))}>Download review notes</button>
        {entry.own && <button onClick={() => run({ type: "remove", id }, "Your test was removed.")}>Remove my test</button>}
      </div>
      {stage === "submitted" && !r.canSign && <p className="hint">Sign-off is locked: {r.errors.length ? "the files cannot be read in full" : `${openCount} point${openCount === 1 ? "" : "s"} open`}.</p>}
      {stage === "signed" && <p className="hint ok">Signed as {conclusion} on {show(entry.signed!.on)}, for exactly these files.</p>}
      {stage === "lapsed" && <p className="hint bad">Signed on {show(entry.signed!.on)}, but the files or the policy changed since. The sign-off no longer counts.</p>}
      <p className="message" role="status">{message}</p>

      {r.errors.length > 0 && <section><h3>Problems in the files</h3><ul className="errors">{r.errors.map((e) => <li key={e}>{e}</li>)}</ul></section>}

      {blocks.length > 0 && <section><h3>Must be settled before sign-off</h3>{blocks.map((x) => <PointCard key={x.code + x.key} id={id} x={x} run={run} locked={stage === "returned"} />)}</section>}
      {w && <FixPlan desk={desk} entry={entry} w={w} run={run} />}
      {skip.length > 0 && <section><h3>Stop: no longer worth the hours</h3><p>The control has failed. These gaps are real, but closing them cannot change the conclusion.</p>
        <ul>{skip.map((x) => <li key={x.code}>{x.title}</li>)}</ul></section>}
      {notes.length > 0 && <section><h3>Worth asking</h3><ul>{notes.map((x) => <li key={x.code}>{x.title}. {x.ask}{x.items.length > 0 && <Items items={x.items} />}</li>)}</ul></section>}

      {r.items.length > 0 && <Retest r={r} noun={prog.noun[0]} />}
      <Files key={id} p={p} run={run} />
      {entry.log.length > 0 && <section><h3>History</h3><ol className="log">{entry.log.map((l, i) => <li key={i}>{show(l.on)}: {l.text}</li>)}</ol></section>}
    </article>
  );
}

function Items({ items }: { items: string[] }) {
  const [all, setAll] = useState(false);
  const shown = all ? items : items.slice(0, 8);
  return <><ul className="items">{shown.map((t) => <li key={t}>{t}</li>)}</ul>
    {items.length > 8 && <button className="link" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${items.length}`}</button>}</>;
}

function PointCard({ id, x, run, locked }: { id: string; x: Point; run: Run; locked: boolean }) {
  const [asking, setAsking] = useState(false), [reason, setReason] = useState("");
  return (
    <div className={`point ${x.accepted ? "done" : ""}`}>
      <h4>{x.title}</h4>
      <Items items={x.items} />
      {x.accepted ? <p>Accepted by you: {x.accepted}</p> : <p><b>Do:</b> {x.ask}</p>}
      {!x.accepted && !locked && (x.canAccept
        ? asking
          ? <form onSubmit={(e) => { e.preventDefault(); if (run({ type: "accept", id, code: x.code, reason }, "Accepted with your reason. It lapses if the facts change.")) setAsking(false); }}>
              <label>Why is this acceptable? <input autoFocus value={reason} maxLength={300} onChange={(e) => setReason(e.target.value)} /></label>
              <button>Accept</button><button type="button" className="quiet" onClick={() => setAsking(false)}>Cancel</button></form>
          : <button className="link" onClick={() => setAsking(true)}>Accept with a reason</button>
        : <small>The evidence decides this one. A reason cannot settle it.</small>)}
    </div>
  );
}

function FixPlan({ desk, entry, w, run }: { desk: Desk; entry: Entry; w: Runway; run: Run }) {
  const from = toDay(desk.today), len = Math.max(1, toDay(desk.yearEnd) - from);
  const at = (d: string) => Math.min(100, Math.max(0, ((toDay(d) - from) / len) * 100));
  const title = { "in-time": "The fix can still be proven this year", "too-late": "The planned fix comes too late", closed: "Too late to fix and prove this year", contradicted: "That fix date does not match the evidence" }[w.state];
  return (
    <section className={`fix ${w.state}`}>
      <h3>{title}</h3>
      <label>Fix goes live on <DateField value={entry.fixOn} set={(on) => run({ type: "fix", id: entry.paper.id, on })} /></label>
      <div className="line" style={{ "--fix": `${at(entry.fixOn)}%`, "--last": `${at(w.latest)}%` } as CSSProperties} aria-hidden="true"><i className="room" /><i className="pin" /></div>
      <div className="ends"><span>Today, {show(desk.today)}</span><span>{w.daysLeft < 0 ? "Last day has passed:" : "Last day:"} <b>{show(w.latest)}</b></span><span>Year end, {show(desk.yearEnd)}</span></div>
      <p>{runwayText(desk, entry, w)}</p>
      {w.daysNeeded !== null && <small>{w.needed} {PROGRAMS[entry.paper.program].noun[1]} take {w.daysNeeded} days at the rate seen in the test period{w.daysNeeded === desk.settings.minDays ? ", or the shortest run your policy allows" : ""}.</small>}
    </section>
  );
}

const MAX_ROWS = 200;
function Retest({ r, noun }: { r: Review; noun: string }) {
  const odd = r.items.filter((i) => i.result !== i.staff || i.result === "fail" || !i.counted);
  const [all, setAll] = useState(false);
  const list = all || !odd.length ? r.items : odd;
  const shown = list.slice(0, MAX_ROWS);
  return (
    <section>
      <h3>Every tested item, done again</h3>
      {odd.length > 0 && <div className="switch" role="group" aria-label="Which items to show">
        <button aria-pressed={!all} onClick={() => setAll(false)}>Needs a look ({odd.length})</button><button aria-pressed={all} onClick={() => setAll(true)}>All ({r.items.length})</button></div>}
      <div className="scroll"><table className="retest">
        <thead><tr><th>{noun[0].toUpperCase() + noun.slice(1)}</th><th>Date</th><th>Team</th><th>Evidence</th><th>Why</th><th>Team's note</th></tr></thead>
        <tbody>{shown.map((i) => <tr key={i.id}><td className="id">{i.id}</td><td className="date">{i.on ? show(i.on) : "unknown"}</td><td data-label="Team">{i.staff}</td>
          <td data-label="Evidence"><span className={`tick ${i.result}`}>{i.result === "none" ? "nothing" : i.result}</span></td><td className="wide">{i.why}{i.on && !i.counted ? ". Outside the period, not counted" : ""}</td><td className="wide" data-label={i.note && "Note"}>{i.note}</td></tr>)}</tbody>
      </table></div>
      {list.length > MAX_ROWS && <p>Showing the first {MAX_ROWS} of {list.length}. All of them are counted above.</p>}
    </section>
  );
}

const FILES: FileId[] = ["population", "source", "sheet", "evidence"];
function Files({ p, run }: { p: Paper; run: Run }) {
  const prog = PROGRAMS[p.program], id = p.id;
  const [tab, setTab] = useState<FileId>("population");
  const [drafts, setDrafts] = useState<Partial<Record<FileId, string>>>({});
  const draft = drafts[tab] ?? p.files[tab];
  const edited = FILES.filter((f) => (drafts[f] ?? p.files[f]) !== p.files[f]);
  const [problem, setProblem] = useState("");
  const hint: Record<FileId, string> = { population: prog.listHint, source: `${prog.record}. ${prog.recordHint}`, sheet: "What the preparer recorded: pass or fail for each item.", evidence: "What the systems and tickets show for each tested item. Leave a field blank if there is nothing on file." };
  const cols: Record<FileId, string> = { population: `${prog.key}, ${prog.date}`, source: `${prog.key}, ${prog.date}`, sheet: `${prog.key}, result, note`, evidence: prog.evidence.map((c) => c.name).join(", ") };
  const send = (files: Partial<Record<FileId, string>>) => {
    const names = FILES.filter((f) => f in files).map((f) => LABELS[f].toLowerCase());
    if (run({ type: "files", id, files }, `Tested again with the new ${names.join(", ")}.`)) { setDrafts({}); setProblem(""); }
  };
  const upload = async (f?: File) => {
    if (!f) return;
    if (f.size > MAX_CHARS) return setProblem("That file is over 2 MB.");
    const text = await f.text();
    if (text.includes("\u0000")) return setProblem("That is not a text file. Save the sheet as CSV first.");
    send({ ...drafts, [tab]: text });
  };
  const set = (details: Extract<Action, { type: "details" }>["details"]) => run({ type: "details", id, details }, "Tested again with the new details.");
  return (
    <section>
      <h3>Files</h3>
      <div className="switch" role="group" aria-label="File">{FILES.map((f) => <button key={f} aria-pressed={f === tab} onClick={() => { setTab(f); setProblem(""); }}>{LABELS[f]}{edited.includes(f) ? " (edited)" : ""}</button>)}</div>
      <p>{hint[tab]}<br /><small>Columns: {cols[tab]}. Dates as YYYY-MM-DD. Commas, or cells pasted from a spreadsheet.</small></p>
      <textarea aria-label={LABELS[tab]} value={draft} onChange={(e) => setDrafts({ ...drafts, [tab]: e.target.value })} rows={9} spellCheck={false} wrap="off" />
      <div className="actions">
        <button className="main" disabled={!edited.length} onClick={() => send(Object.fromEntries(edited.map((f) => [f, drafts[f]!])))}>Test again</button>
        {edited.length > 0 && <button className="quiet" onClick={() => setDrafts({})}>Undo edits</button>}
        <label className="upload">Upload CSV <input type="file" accept=".csv,.tsv,.txt,text/csv,text/plain" onChange={(e) => { upload(e.target.files?.[0]); e.target.value = ""; }} /></label>
      </div>
      {problem && <p className="hint bad">{problem}</p>}
      <h4>Test details</h4>
      <div className="knobs">
        <label>Period from <DateField value={p.periodStart} set={(periodStart) => set({ periodStart })} /></label>
        <label>Period to <DateField value={p.periodEnd} set={(periodEnd) => set({ periodEnd })} /></label>
        <label>List pulled on <DateField value={p.extractedOn} set={(extractedOn) => set({ extractedOn })} /></label>
        {prog.limit && <label>{prog.limit} <NumberField label={prog.limit} min={0} max={90} value={p.limitDays} set={(limitDays) => set({ limitDays })} /></label>}
        <label>Risk <select value={p.risk} onChange={(e) => set({ risk: e.target.value as Paper["risk"] })}><option value="normal">Normal</option><option value="higher">Higher</option></select></label>
        <label>Team's conclusion <select value={p.conclusion} onChange={(e) => set({ conclusion: e.target.value as Paper["conclusion"] })}><option value="effective">Effective</option><option value="ineffective">Not effective</option></select></label>
      </div>
    </section>
  );
}
