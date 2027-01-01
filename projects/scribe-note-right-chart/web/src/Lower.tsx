import { useEffect, useRef, useState } from "react";
import { call, type Files, type Msg, type Replay, type Sent, type Settings } from "./api";
import { repairLine } from "./view";

const STATUS: Record<Msg["status"], string> = { waiting: "Not sent", confirmed: "Confirmed", unknown: "No answer", refused: "Refused" };

type RepairProps = { files: Files | null; dayOne: Settings; data: Replay; sent: Sent | null; setSent: (s: Sent) => void };
export function Repair({ files, dayOne, data, sent, setSent }: RepairProps) {
  const [lose, setLose] = useState(true);
  const [at, setAt] = useState(4);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const { messages, by_hand } = sent ?? data.repair;
  const total = messages.length;
  const left = messages.filter((m) => m.status === "waiting" || m.status === "unknown").length;
  const lost = messages.findIndex((m) => m.status === "unknown") + 1;

  const go = async () => {
    setBusy(true);
    setError("");
    try {
      setSent(await call<Sent>("/api/send", {
        files, day_one: dayOne, delivered: sent?.delivered ?? [], confirmed: sent?.confirmed ?? [], drop_at: !sent && lose ? Math.min(at, total) : null,
      }));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section id="repair">
      <h2>3. Put day one right</h2>
      <p>New settings help the next note, not the notes already filed. Each wrong note is cancelled where it sits (MDM^T11), then filed where the clinic's list says it belongs (MDM^T02). Held notes are filed too. The EHR here is a stand-in that reads these messages.</p>
      {by_hand.map((h) => <p key={h.id} className="byhand"><b>Note {h.id} is signed.</b> A message cannot move a signed note. It goes to health records: from visit {h.sits} to visit {h.belongs}.</p>)}
      {total > 0 && <>
        {!sent && <div className="form lose">
          <label className="check"><input type="checkbox" checked={lose} onChange={(e) => setLose(e.target.checked)} /> Rehearse a lost connection</label>
          <label>The answer goes missing at message
            <input type="number" min={1} max={total} value={at} disabled={!lose} onChange={(e) => setAt(Math.max(1, Math.min(total, Math.trunc(Number(e.target.value)) || 1)))} />
          </label>
        </div>}
        <div className="act">
          {left > 0 && <button className="main" disabled={busy} onClick={() => void go()}>{busy ? "Sending…" : lost ? `Carry on from message ${lost}` : "Send the corrections"}</button>}
          <p role="status"><b>{repairLine(sent, total)}</b></p>
        </div>
        {lost > 0 && <p className="changed">Did the EHR apply message {lost} or not? From this side nobody can tell. So the same message goes again under the same ID, and the EHR must not apply it twice.</p>}
        {sent && <p className="calm">Counted inside the stand-in EHR: <b>{sent.charts.right}</b> notes on the right visit, <b>{sent.charts.wrong}</b> on a wrong one, <b>{sent.charts.double}</b> in two places, <b>{sent.charts.missing}</b> in no chart.</p>}
        <details open={!!sent}>
          <summary>The {total} messages, in order</summary>
          <ol className="msgs">{messages.map((m) => (
            <li key={m.id}><details><summary><span className={`chip ${m.status}`}>{STATUS[m.status]}</span> {m.what}{m.ack && <small> {m.ack}</small>}</summary><pre>{m.text}</pre></details></li>
          ))}</ol>
        </details>
      </>}
      {!total && <p className="calm">{by_hand.length ? "No message to send." : "Nothing to repair: no note is known to be wrong or held on a listed visit."}</p>}
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  );
}

type HandoverProps = { files: Files | null; dayOne: Settings; settings: Settings; limit: number; sent: Sent | null };
export function Handover({ files, dayOne, settings, limit, sent }: HandoverProps) {
  const [text, setText] = useState("");
  const [state, setState] = useState("");
  const [error, setError] = useState("");
  const [again, setAgain] = useState(0);
  const box = useRef<HTMLPreElement>(null);
  useEffect(() => {
    let live = true;
    setState("");
    setText("");
    setError("");
    call<{ text: string }>("/api/handover", { files, day_one: dayOne, settings, limit, delivered: sent?.delivered ?? [], confirmed: sent?.confirmed ?? [] })
      .then((r) => live && setText(r.text))
      .catch((e: Error) => live && setError(e.message));
    return () => { live = false; };
  }, [files, dayOne, settings, limit, sent, again]);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setState("Copied.");
    } catch {
      const range = document.createRange();
      range.selectNodeContents(box.current!);
      getSelection()?.removeAllRanges();
      getSelection()?.addRange(range);
      setState("The browser did not allow copying. The text is selected: copy it from there.");
    }
  };
  return (
    <section>
      <h2>4. Tell the clinic, and write down the setup</h2>
      <p className="hint">Written from the numbers above. It names visits, not patients.</p>
      <div className="act"><button disabled={!text} onClick={() => void copy()}>Copy the note</button><span role="status">{state}</span></div>
      {error ? <><p className="error" role="alert">{error}</p><button onClick={() => setAgain(again + 1)}>Write the note again</button></>
        : <pre ref={box} className="paper">{text || "Writing the note…"}</pre>}
    </section>
  );
}

const BOXES: [keyof Files, string, string][] = [
  ["feed", "Schedule feed (HL7 v2)", "SIU^S12 to S15, S17, S26, ADT^A04 for walk-ins and ADT^A40 for merged charts. Other messages are counted and left out."],
  ["recordings", "Recordings (CSV)", "Columns: recording_id, clinician_id, started_at, minutes, patient_mrn, signed, note. The last two may be missing."],
  ["visits", "The clinic's visit list (CSV)", "Columns: visit_number, account_number, patient_mrn, start, recording_id. May stay empty, but then no note can be called right or wrong."],
];

type OwnProps = { sample: Files; busy: boolean; error: string; check: (f: Files) => Promise<boolean> };
export function OwnFiles({ sample, busy, error, check }: OwnProps) {
  const [f, setF] = useState<Files>({ feed: "", recordings: "", visits: "" });
  const [tried, setTried] = useState(false);
  const read = async (key: keyof Files, file?: File) => {
    if (!file) return;
    const text = await file.slice(0, 2_000_000).text();
    setF((old) => ({ ...old, [key]: text }));
  };
  return (
    <section>
      <h2>Try your own day</h2>
      <p>This is a public demo, so do not paste real patient data. The files are checked in memory and not kept. The settings chosen above count as the settings of that day.</p>
      <div className="act"><button onClick={() => setF(sample)}>Put the sample in the boxes</button></div>
      {BOXES.map(([key, title, help]) => (
        <div className="own" key={key}>
          <label htmlFor={key}>{title}</label>
          <p className="hint">{help}</p>
          <textarea id={key} rows={6} spellCheck={false} value={f[key]} onChange={(e) => setF({ ...f, [key]: e.target.value })} />
          <input type="file" aria-label={`Choose a file: ${title}`} onChange={(e) => { void read(key, e.target.files?.[0]); e.target.value = ""; }} />
        </div>
      ))}
      {tried && error && <p className="error" role="alert">{error}</p>}
      <div className="act"><button className="main" disabled={busy || !f.feed.trim() || !f.recordings.trim()} onClick={async () => setTried(!(await check(f)))}>Check these files</button>
        {(!f.feed.trim() || !f.recordings.trim()) && <span className="hint">Needs a feed and recordings.</span>}</div>
    </section>
  );
}
