import { useEffect, useState } from "react";
import { isOpen, rows, TITLES, type Remark, type Row, type Sentence, type View } from "./view";

type Report = { id: string; title: string; findings: string[]; summary: string[] };
type Trial = { caught: number; faulty: number; false_alarms: number; clean: number };
type Send = (path: string, body?: object) => Promise<boolean>;

const READ_BY = {
  recorded: "recorded answers of a Claude model",
  live: "a live model",
  rules: "plain rules, no model",
};

const MEANINGS: [RegExp, string][] = [
  [/pleural effusion/i, "pleural effusion: fluid around a lung"],
  [/pneumothorax/i, "pneumothorax: air that lets a lung collapse"],
  [/atelectasis/i, "atelectasis: part of a lung not filled with air"],
  [/nodule/i, "nodule: a small round spot or lump"],
  [/lymph node/i, "lymph nodes: small glands that fight infection"],
  [/lobe/i, "lobe: one part of an organ"],
  [/ureter/i, "ureter: the tube from kidney to bladder"],
  [/appendix/i, "appendix: a small pouch off the gut"],
  [/pulmonary artery/i, "pulmonary artery: carries blood to the lungs"],
  [/thyroid/i, "thyroid: a gland in the neck"],
  [/bilateral/i, "bilateral: on both sides"],
  [/degenerative/i, "degenerative: wear over time"],
  [/cyst/i, "cyst: a fluid-filled sac"],
];

const TOUR = [
  "Each box is one sentence of the summary, beside the sentence in the findings it rests on. A red box does not match.",
  "Decide each remark. Accept changes the wording where a fix is clear. Refuse keeps the wording. The log records both.",
  "Sign report, below the boxes, works only when no remark is open.",
  "After signing, press Edit and change one letter. The signature is dropped and the report is checked again.",
];

async function call<T>(path: string, body?: object): Promise<T> {
  const response = await fetch(path, body && {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    throw new Error(typeof detail === "string" ? detail : "That was not accepted. Check what you typed.");
  }
  return data as T;
}

export default function App() {
  const [reports, setReports] = useState<Report[]>([]);
  const [chosen, setChosen] = useState("");
  const [view, setView] = useState<View | null>(null);
  const [who, setWho] = useState("RAD");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [tour, setTour] = useState<number | null>(0);
  const [trial, setTrial] = useState<{ recorded: Trial; rules: Trial } | null>(null);

  useEffect(() => {
    call<Report[]>("/api/reports").then((list) => {
      setReports(list);
      setChosen(list[0].id);
    }).catch(() => setError("The page could not load the reports. Reload it."));
    call<{ recorded: Trial; rules: Trial }>("/api/trial").then(setTrial).catch(() => {});
  }, []);

  const report = reports.find((r) => r.id === chosen);
  const initials = who.trim() || "RAD";

  const send: Send = async (path, body = {}) => {
    setBusy(true);
    setError("");
    try {
      setView(await call<View>(path, { report: chosen, who: initials, ...body }));
      return true;
    } catch (e) {
      setError((e as Error).message);
      return false;
    } finally {
      setBusy(false);
    }
  };

  async function reset() {
    await call("/api/reset", {}).catch(() => setError("Could not reset. Try again."));
    setView(null);
    setTour(0);
    setWho("RAD");
    setError("");
    setChosen(reports[0]?.id ?? "");
  }

  return (
    <main>
      <header>
        <h1>Does the summary say what the findings say?</h1>
        <p>
          For the doctor who reads X-rays and scans, before signing a report. <b>In:</b> the report's findings (what was
          seen) and summary (what the patient's own doctor acts on). <b>Out:</b> each summary sentence beside what the
          findings say, with mistakes marked, such as a wrong side or a blood clot left out. An AI model (Claude) noted
          what each sentence says when this page was built; code does the comparing. You can edit a sentence and check
          again, and the page then says what read your wording.
        </p>
        <p className="made-up">Every report here is made up. Words only: no scan images, no diagnosis, no medical advice.</p>
        <div className="pick">
          <label>
            Report
            <select value={chosen} onChange={(e) => { setChosen(e.target.value); setView(null); setError(""); }}>
              {reports.map((r) => <option key={r.id} value={r.id}>{r.title}</option>)}
            </select>
          </label>
          <button className="primary" disabled={!report || busy} onClick={() => send("/api/check")}>
            {busy ? "Checking…" : "Check this summary"}
          </button>
        </div>
        {error && <p className="error" role="alert">{error}</p>}
      </header>

      {!view && report && (
        <section className="preview">
          <p className="words">
            {MEANINGS.filter(([word]) => word.test([...report.findings, ...report.summary].join(" ")))
              .map(([, meaning]) => meaning).join(" · ")}
          </p>
          <div><h2>Findings</h2>{report.findings.map((s) => <p key={s}>{s}</p>)}</div>
          <div><h2>Summary</h2>{report.summary.map((s) => <p key={s}>{s}</p>)}</div>
        </section>
      )}

      {view && (
        <>
          {tour !== null && (
            <aside className="tour">
              <b>Step {tour + 1} of {TOUR.length}.</b> {TOUR[tour]}{" "}
              <button onClick={() => setTour(tour + 1 < TOUR.length ? tour + 1 : null)}>
                {tour + 1 < TOUR.length ? "Next step" : "Close tour"}
              </button>
            </aside>
          )}
          <Result view={view} send={send} busy={busy} />
          <Signing view={view} send={send} busy={busy} who={who} setWho={setWho} />
          <Log view={view} />
          <Fhir view={view} />
        </>
      )}

      <footer>
        {trial && (
          <p>
            <b>How well it works.</b> Tried on {trial.recorded.faulty + trial.recorded.clean} made-up reports,{" "}
            {trial.recorded.faulty} with one mistake put in on purpose and {trial.recorded.clean} without. It caught{" "}
            {trial.recorded.caught} of {trial.recorded.faulty} mistakes and wrongly flagged{" "}
            {trial.recorded.false_alarms} of {trial.recorded.clean} good reports. With hand-written word rules instead of the AI
            model it caught {trial.rules.caught} of {trial.rules.faulty} mistakes but wrongly flagged{" "}
            {trial.rules.false_alarms} of {trial.rules.clean} good reports. The same author wrote the test reports and
            the comparing code, so expect worse on real ones.
          </p>
        )}
        {view && <button onClick={reset}>Reset sample data</button>}
      </footer>
    </main>
  );
}

function Result({ view, send, busy }: { view: View; send: Send; busy: boolean }) {
  const open = view.remarks.filter(isOpen).length;
  const used = new Set(rows(view).flatMap((r) => r.findings));
  const sources = [...new Set([...view.findings, ...view.summary].map((s) => s.source))];
  return (
    <section>
      <h2 className={open ? "verdict bad" : "verdict good"}>
        {open === 0 ? "No open remarks." : open === 1 ? "Stopped: 1 remark is open." : `Stopped: ${open} remarks are open.`}
      </h2>
      <p className="small">Sentences were read by {sources.map((s) => READ_BY[s]).join(" and by ")}. Code compared them.</p>
      {rows(view).map((row, n) => <Box key={`${view.report.id}-${n}`} row={row} view={view} send={send} busy={busy} />)}
      {view.findings.some((_, i) => !used.has(i)) && (
        <div className="box">
          <h3>Findings the summary does not repeat</h3>
          {view.findings.map((s, i) => !used.has(i) && (
            <Line key={`${i}-${s.text}`} sentence={s} section="findings" index={i} send={send} busy={busy} />
          ))}
        </div>
      )}
    </section>
  );
}

function Box({ row, view, send, busy }: { row: Row; view: View; send: Send; busy: boolean }) {
  const bad = row.remarks.some(isOpen);
  const sentence = row.summary === null ? null : view.summary[row.summary];
  return (
    <div className={bad ? "box bad" : "box"}>
      <div className="sides">
        <div>
          <h3>Summary says</h3>
          {sentence
            ? <Line key={sentence.text} sentence={sentence} section="summary" index={row.summary!} send={send} busy={busy} />
            : <p className="none">Nothing about this.</p>}
        </div>
        <div>
          <h3>Findings say</h3>
          {row.findings.map((i) => (
            <Line key={`${i}-${view.findings[i].text}`} sentence={view.findings[i]} section="findings" index={i}
              send={send} busy={busy} />
          ))}
          {row.findings.length === 0 && (
            <p className="none">{sentence?.claims ? "No sentence about this." : "Advice only: nothing to compare."}</p>
          )}
        </div>
      </div>
      {row.remarks.map((r) => <Decision key={r.id} remark={r} send={send} busy={busy} signed={!!view.signed} />)}
    </div>
  );
}

function Decision({ remark, send, busy, signed }: { remark: Remark; send: Send; busy: boolean; signed: boolean }) {
  const { fix } = remark;
  const decide = (action: string) => send("/api/decide", { remark: remark.id, action });
  return (
    <div className="remark">
      <p><b>{TITLES[remark.type]}.</b> {remark.message}</p>
      {remark.status === "refused" && <p className="small">Refused: the wording stays.</p>}
      {remark.status !== "refused" && !signed && (
        <>
          {fix && (
            <p className="small">
              {fix.after === "" ? "The fix removes this sentence."
                : fix.before === "" ? <>The fix adds to the summary: <q>{fix.after}</q></>
                : <>The fix writes: <q>{fix.after}</q></>}
            </p>
          )}
          {remark.status === "accepted" && <p className="small">Accepted. Press Edit and correct the sentence.</p>}
          <div className="actions">
            {remark.status === "open" && (
              <button disabled={busy} onClick={() => decide("accept")}>{fix ? "Accept the fix" : "Accept"}</button>
            )}
            <button disabled={busy} onClick={() => decide("refuse")}>Refuse</button>
          </div>
        </>
      )}
    </div>
  );
}

function Line({ sentence, section, index, send, busy }:
  { sentence: Sentence; section: "findings" | "summary"; index: number; send: Send; busy: boolean }) {
  const [draft, setDraft] = useState<string | null>(null);
  if (draft === null) {
    return (
      <p className="line">
        {sentence.text}{" "}
        {sentence.source !== "recorded" && <span className="tag">read by {READ_BY[sentence.source]}</span>}{" "}
        <button className="link" onClick={() => setDraft(sentence.text)}>Edit</button>
      </p>
    );
  }
  return (
    <form className="edit" onSubmit={async (e) => {
      e.preventDefault();
      if (await send("/api/edit", { section, index, text: draft })) setDraft(null);
    }}>
      <textarea aria-label="Sentence" value={draft} maxLength={300} rows={3} onChange={(e) => setDraft(e.target.value)} />
      <div className="actions">
        <button disabled={busy}>Check again</button>
        <button type="button" onClick={() => setDraft(null)}>Cancel</button>
        <span className="small">{draft ? `${draft.length} of 300` : "Empty removes the sentence."}</span>
      </div>
    </form>
  );
}

function Signing({ view, send, busy, who, setWho }:
  { view: View; send: Send; busy: boolean; who: string; setWho: (w: string) => void }) {
  return (
    <section className="box sign">
      <h2>Sign</h2>
      {view.reopened && <p className="remark">Opened again: the wording changed after it was signed.</p>}
      <label>
        Your initials
        <input value={who} maxLength={12} onChange={(e) => setWho(e.target.value.replace(/[^A-Za-z0-9 .-]/g, ""))} />
      </label>
      {view.signed
        ? <p className="verdict good">Signed by {view.signed.who} at {view.signed.at.slice(11, 16)} UTC.</p>
        : (
          <>
            <button className="primary" disabled={!view.can_sign || busy} onClick={() => send("/api/sign")}>
              Sign report
            </button>
            {view.blocked && <p className="small">Cannot be signed yet: {view.blocked}</p>}
          </>
        )}
    </section>
  );
}

function Log({ view }: { view: View }) {
  return (
    <section>
      <h2>Log: who decided what, on which wording</h2>
      {view.log.length === 0 && <p className="small">Nothing decided yet.</p>}
      <ol className="log">
        {view.log.map((e, i) => (
          <li key={i}>
            <b>{e.who}</b>, {e.at.slice(11, 19)} UTC. {e.what}
            {e.before && <div>Wording: <q>{e.before}</q></div>}
            {e.after !== null && e.before !== null && (
              <div>{e.after ? <>Changed to: <q>{e.after}</q></> : "Sentence removed."}</div>
            )}
            {e.before === null && e.after && <div>Wording: <q>{e.after}</q></div>}
          </li>
        ))}
      </ol>
    </section>
  );
}

type Checked = { resource: object; missing: string[] };

function Fhir({ view }: { view: View }) {
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<Record<string, Checked> | null>(null);
  useEffect(() => {
    if (open) call<Record<string, Checked>>(`/api/fhir?report=${view.report.id}`).then(setData).catch(() => setData(null));
  }, [open, view]);
  const names: Record<string, string> = {
    input: "In: DiagnosticReport as received",
    output: "Out: DiagnosticReport as it stands",
    provenance: "Out: Provenance (who signed, on which wording)",
  };
  return (
    <details onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>Show as FHIR R4 (the health data exchange standard)</summary>
      {data && Object.entries(data).map(([key, value]) => (
        <div key={key}>
          <h3>{names[key]}</h3>
          <p className="small">
            Our own required-field check, not a FHIR validator:{" "}
            {value.missing.length ? `missing ${value.missing.join(", ")}` : "all required fields present"}.
          </p>
          <pre>{JSON.stringify(value.resource, null, 2)}</pre>
        </div>
      ))}
      {data && !data.provenance && <p className="small">Provenance appears once the report is signed.</p>}
    </details>
  );
}
