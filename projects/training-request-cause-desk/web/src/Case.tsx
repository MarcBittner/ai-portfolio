import { useRef, useState } from "react";
import { api } from "./api";
import { Causes, Fair } from "./Causes";
import { Form } from "./Form";
import type { FollowUp, Queue, Reading, Reply, Settings, TrainingRequest } from "./types";
import { CAUSE, DECISION, money, num, pct, place } from "./view";

export function Case({ request: r, queue, settings, model, followUp, onBack, onChange, onRemove }: {
  request: TrainingRequest; queue: Queue; settings: Settings; model: boolean; followUp?: FollowUp; onBack: () => void;
  onChange: (part: Partial<TrainingRequest>) => Promise<void>; onRemove: () => Promise<void>;
}) {
  const a = queue.assessments.find((x) => x.id === r.id)!, d = DECISION[a.decision];
  const [sheet, setSheet] = useState("");
  const [reading, setReading] = useState<Reading | null>(null);
  const [reply, setReply] = useState<Reply | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);

  const verdict = useRef<HTMLDivElement>(null);
  const showVerdict = () => verdict.current?.scrollIntoView({ block: "nearest" });

  async function run(name: string, work: () => Promise<void>) {
    setBusy(name); setError("");
    try { await work(); } catch (e) { setError((e as Error).message); }
    setBusy("");
  }
  // A drafted answer belongs to the evidence it was written from.
  const change = async (part: Partial<TrainingRequest>) => { await onChange(part); setReply(null); };

  const watch = a.next_steps.find((s) => s.kind === "watch");
  const trial = followUp?.kind === "table" && a.next_steps.some((s) => s.kind === "separate");
  return (
    <section>
      <button className="link" onClick={onBack}>← All requests</button>
      <h1>{r.title}</h1>
      {r.ask && <p className="lead"><q>{r.ask}</q> <span className="muted">{r.sponsor}</span></p>}
      <div ref={verdict} className={`verdict ${d.tone}`} aria-live="polite">
        <span className={`tag ${d.tone}`}>{d.tag}</span>
        <h2>{a.headline}</h2>
        <p>{a.reason}</p>
        <p className="facts"><span><b>{pct(a.rate)}</b> today, target {pct(a.target)}</span>
          <span><b>{num(a.asked_hours)} h</b> asked, backed: <b>{place(queue, r.id)}</b></span>
          <span><b>{num(a.seat_hours_asked)} h</b> of staff time in the course as asked{a.decision !== "not_ready" && <>, <b>{num(a.seat_hours)} h</b> as advised</>}</span>
          {a.value > 0 && <span><b>{money(a.value)}</b> a year if the gap closes that far</span>}</p>
        {a.value_sum && <p className="muted sum">{money(a.value)} is {a.value_sum}, rounded.</p>}
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="layout">
        <div>
          <Fair a={a} />
          <Causes a={a} />
          <div className="panel">
            <h2>What people said</h2>
            <p className="source">{reading?.reader ?? (r.evidence?.some((e) => e.source === "model")
              ? "Read by keyword rules and a language model." : "Read by keyword rules.")}</p>
            {a.asks.length > 0 && <p className="muted">Set aside, because they ask for training and name no cause: {a.asks.map((x) => `“${x}”`).join(" ")}</p>}
            <ul className="quotes">
              {a.evidence.map((e, i) => (
                <li key={i} className={e.keep ? "" : "dropped"}>
                  <div><q>{e.quote}</q><small>{e.speaker}{e.own_work ? ", about their own work" : ""}. {CAUSE[e.cause]}: {e.direction === "for" ? "a cause" : "not the cause"}{e.source === "model" ? ". Found by the model" : ""}</small></div>
                  <button className="quiet" disabled={!!busy} onClick={() => run("keep", () => change({ evidence: a.evidence.map((x, j) => (i === j ? { ...x, keep: !x.keep } : x)) }))}>{e.keep ? "Drop" : "Keep"}</button>
                </li>))}
            </ul>
            {!a.evidence.length && <p>No cause was found in the notes.</p>}
            {reading?.refused.map((x, i) => <p className="note" key={i}>Refused from the model: “{x.quote}” {x.why}.</p>)}
            <button className="quiet" disabled={!!busy || !r.notes.trim()} onClick={() => run("read", async () => {
              const got = await api.notes(r.notes);
              await change({ evidence: got.evidence }); setReading(got);
            })}>{busy === "read" ? (model ? "Reading, up to 25 seconds…" : "Reading…") : model ? "Read the notes with the model" : "Read the notes again"}</button>
            <p className="muted">Quotes open a question. Only the results table can settle it.</p>
          </div>
        </div>
        <div>
          <div className="panel">
            <h2>What to do next</h2>
            <ol className="steps">{a.next_steps.map((s, i) => <li key={i}><b>{s.owner}</b><p>{s.text}</p>{s.people.length > 0 && <p className="people">{s.people.join(" ")}</p>}</li>)}</ol>
            {watch && <>
              <label>What the team leads saw, one <code>person,yes</code> or <code>person,no</code> per line
                <textarea className="code" rows={5} spellCheck={false} value={sheet} onChange={(e) => setSheet(e.target.value)} /></label>
              <div className="row">
                {followUp?.kind === "sheet" && <button className="quiet" onClick={() => setSheet(followUp.text)}>Fill in the sample sheet</button>}
                <button disabled={!!busy || !sheet.trim()} onClick={() => run("sheet", async () => {
                  const { csv } = await api.checks(r.csv, sheet);
                  await change({ csv }); setSheet(""); showVerdict();
                })}>Add these results</button>
              </div></>}
            {trial && <button className="apart" disabled={!!busy} onClick={() => run("trial", async () => { await change({ csv: followUp!.text }); showVerdict(); })}>Load the one-month trial results</button>}
          </div>
          <div className="panel">
            <h2>Answer to the sponsor</h2>
            <button disabled={!!busy} onClick={() => run("reply", async () => { setCopied(false); setReply(await api.reply(r, settings)); })}>
              {busy === "reply" ? (model ? "Writing, up to 25 seconds…" : "Writing…") : "Write the answer"}</button>
            {reply && <>
              <p className="source">{reply.writer} {reply.check}</p>
              <div className="letter">{reply.text}</div>
              <button className="quiet" onClick={() => navigator.clipboard.writeText(reply.text).then(() => setCopied(true),
                () => setError("The browser did not allow copying. Select the text instead."))}>{copied ? "Copied" : "Copy"}</button></>}
          </div>
        </div>
      </div>
      <details className="panel">
        <summary>Change the target, the results or the notes</summary>
        <Form key={r.csv + r.notes} start={r} submit="Check again" onSave={async (n) => { await change(n); setReading(null); showVerdict(); }} />
        <button className="quiet" disabled={!!busy} onClick={() => run("remove", onRemove)}>Remove this request</button>
      </details>
    </section>
  );
}
