import { useState } from "react";
import { assess, recover, type Progress } from "./api";
import { Proof } from "./Findings";
import { Timeline } from "./Plan";
import type { Answer, Recovery, Space, Step } from "./types";
import { at } from "./view";

type Entry = { time: number; text: string; tone: "ok" | "break" | "warn" };

export function Run({ space, first, close }: { space: Space; first: Answer; close: () => void }) {
  const [plan, setPlan] = useState(first.plan);
  const [left, setLeft] = useState<Step[]>(first.plan.go);
  const [progress, setProgress] = useState<Progress>({ applied: [], out: [], clock: 0 });
  const [log, setLog] = useState<Entry[]>([]);
  const [failed, setFailed] = useState<{ step: Step; back: Recovery } | null>(null);
  const [ended, setEnded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  const { start } = space.window;
  const name = (id: string) => `${id} ${space.changes.find((c) => c.id === id)!.title}`;
  const step = left[0];
  const over = ended || (!step && !failed);

  async function ask(work: () => Promise<void>) {
    setBusy(true);
    setError("");
    try { await work(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  function done() {
    setProgress({ ...progress, applied: [...progress.applied, step.id], clock: Math.max(progress.clock, step.end) });
    setLog([...log, { time: step.end, text: `${name(step.id)}: done`, tone: "ok" as const }].sort((a, b) => a.time - b.time));
    setLeft(left.slice(1));
  }
  const fail = () => ask(async () => {
    const clock = Math.max(progress.clock, step.end);
    const back = await recover(space, progress.applied, step.id, clock);
    setFailed({ step, back });
    setLog([...log, { time: clock, text: `${name(step.id)}: failed`, tone: "break" }]);
  });
  /** Plan what is left again, from where production stands now. */
  async function again(next: Progress, entries: Entry[]) {
    const answer = await assess(space, next);
    const before = new Set(left.map((s) => s.id));
    const kept = new Set(answer.plan.go.map((s) => s.id));
    const dropped = answer.plan.hold.filter((h) => before.has(h.id) && !kept.has(h.id) && !next.out.includes(h.id));
    const joined = answer.plan.go.filter((s) => !before.has(s.id));
    setPlan(answer.plan);
    setLeft(answer.plan.go);
    setProgress(next);
    setLog([...log, ...entries, ...dropped.map((h): Entry => (
      { time: next.clock, text: `${name(h.id)}: called off. ${h.reasons[0].finding.title}`, tone: "warn" })),
      ...joined.map((s): Entry => ({ time: next.clock, text: `${name(s.id)}: fits now, added to tonight`, tone: "ok" }))]
      .sort((a, b) => a.time - b.time));
    setFailed(null);
  }
  const unwind = () => ask(() => {
    const { back } = failed!;
    return again({ applied: back.applied, out: [...progress.out, ...back.undo.map((u) => u.id)], clock: back.clock },
      back.undo.map((u) => ({ time: u.end, text: `${name(u.id)}: taken back`, tone: "warn" })));
  });
  const forward = () => ask(() => {
    const { step: bad, back } = failed!;
    const repair = space.changes.find((c) => c.id === bad.id)!.undo_minutes;
    const clock = back.clock + repair;
    return again({ applied: [...back.applied, bad.id], out: progress.out, clock },
      [{ time: clock, text: `${name(bad.id)}: repaired in place`, tone: "ok" }]);
  });

  const waiting = plan.hold.filter((h) => !progress.out.includes(h.id));
  const record = [
    `Release window ${start}, ${space.window.minutes} minutes`,
    ...log.map((l) => `${at(start, l.time)}  ${l.text}`),
    "", "Next window:",
    ...plan.hold.map((h) => `- ${name(h.id)}: ${h.next.text}`),
    ...(ended ? [...(failed ? [`- ${name(failed.step.id)}: left half applied, repair first`] : []),
      ...left.filter((s) => s.id !== failed?.step.id).map((s) => `- ${name(s.id)}: not started`)] : []),
  ].join("\n");

  return (
    <div className="split">
      <section>
        <div className="planhead">
          <h2>{over ? "Window closed" : `${at(start, step?.start ?? progress.clock)}`}</h2>
          <button onClick={close}>Back to planning</button>
        </div>
        {error && <p role="alert" className="alert">{error}</p>}

        {!over && !failed && step && (
          <div className="now">
            <small>Now</small>
            <h3>{name(step.id)}</h3>
            <p>{at(start, step.start)} to {at(start, step.end)}. {step.one_way.length ? "There is no way back from this step."
              : `If it fails, it can be out again by ${at(start, step.safe_until)}.`}</p>
            {step.findings.map((f, i) => <p key={i} className="warnline"><b>{f.title}.</b> {f.detail}</p>)}
            <div className="bar">
              <button className="main" disabled={busy} onClick={done}>It worked</button>
              <button className="bad" disabled={busy} onClick={fail}>It failed</button>
            </div>
          </div>
        )}

        {failed && !over && (
          <div className="now failed">
            <small>Failed</small>
            <h3>{name(failed.step.id)}</h3>
            {failed.back.possible ? (
              <>
                <p>Take back {failed.back.undo.length === 1 ? "this change only" : `${failed.back.undo.length} changes, in this order`}:</p>
                <ol>{failed.back.undo.map((u) => (
                  <li key={u.id}><b>{name(u.id)}</b> {at(start, u.start)} to {at(start, u.end)}. {u.why}</li>
                ))}</ol>
                <button className="main" disabled={busy} onClick={unwind}>Take it back and plan the rest</button>
              </>
            ) : (
              <>
                <p><b>No way back.</b> {failed.back.why}</p>
                <Proof space={space} evidence={failed.back.evidence} />
                {failed.back.others.length > 0 && <p>Safe to take back while you repair it:{" "}
                  {failed.back.others.filter((o) => o.way_back).map((o) => o.id).join(", ") || "none"}.</p>}
                <div className="bar">
                  <button className="main" disabled={busy} onClick={forward}>Repaired in place, go on</button>
                  <button disabled={busy} onClick={() => setEnded(true)}>Stop here</button>
                </div>
              </>
            )}
          </div>
        )}

        {over && (
          <div className="now">
            <h3>Record for the handover</h3>
            <textarea readOnly rows={Math.min(18, record.split("\n").length + 1)} value={record} />
            <div className="bar"><button className="main" onClick={() => navigator.clipboard.writeText(record)
              .then(() => setCopied(true), () => setCopied(false))}>{copied ? "Copied" : "Copy the record"}</button></div>
          </div>
        )}
        {left.length > 0 && !over && <><h3>Still to run</h3><Timeline space={space} steps={left} /></>}
      </section>
      <section>
        <h3>So far</h3>
        {!log.length && <p>Nothing has run yet.</p>}
        <ol className="log">{log.map((l, i) => <li key={i} className={l.tone}><time>{at(start, l.time)}</time> {l.text}</li>)}</ol>
        {waiting.length > 0 && <><h3>Not tonight</h3>
          <ul className="log">{waiting.map((h) => <li key={h.id}><b>{name(h.id)}</b><br />{h.reasons[0]?.finding.title}</li>)}</ul></>}
      </section>
    </div>
  );
}
