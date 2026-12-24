import { useState } from "react";
import type { Desk } from "./App";
import { ApiError, call } from "./api";
import type { Check, FileName, Finding, Lead, Study, Workspace } from "./types";
import { advice, barWidth, plural, shown, steps, type Tone } from "./view";

type Doing = { terraform(): void; sign(id: string): void; resend(): void; release(): void; decide(note: string, how: string): void;
  retry(): void };

const PLACE: Record<string, string> = { study: "Correct it under Who the study can count.",
  "lead times": "Correct it under Working days an answer takes." };

export function Verdict({ desk, title, need, busy, doing }: { desk: Desk; title: { tone: Tone; text: string }; need: number;
  busy: boolean; doing: Doing }) {
  const { check, release, problem } = desk;
  const todo = steps(check?.findings ?? []);
  const undecided = release?.status === "stopped" ? release.survivors.filter((s) => !desk.decisions[s.note]).length : 0;
  return <section className={`verdict ${title.tone}`} aria-live="polite">
    <h2>{title.text}</h2>
    {problem ? <p role="alert"><b>{problem.where}</b> {problem.message}. {problem.retry
      ? <button onClick={doing.retry}>Try again</button> : PLACE[problem.where] ?? "Correct it under Source files."}</p>
      : check && release?.status === "stopped" ? <>
        <p>Exact removal went over {release.checked} notes. A second look, made for scanning errors, found what it missed.
          Nothing has left the landing zone. Read each note and decide, then run the check again.</p>
        <ul className="survivors">{release.survivors.map((s) => <li key={s.note}>
          <div><b>{s.note}</b> {s.found.map((f, i) => <span key={i}><code>{f.seen}</code> {f.why}. </span>)}<p className="note">{s.text}</p></div>
          <div className="row">{[["mask", "Mask the words"], ["quarantine", "Keep the note back"]].map(([id, label]) =>
            <button key={id} className="quiet" aria-pressed={desk.decisions[s.note] === id} onClick={() => doing.decide(s.note, id)}>
              {label}</button>)}</div></li>)}</ul>
        <button disabled={busy || undecided > 0} onClick={doing.release}>
          {undecided ? `${plural(undecided, "note")} to decide` : "Run the release check again"}</button></>
      : check && release?.status === "released" ? <>
        <p>{Object.entries(release.record.rows).map(([n, r]) => `${r.cleared} of ${r.received} ${n}`).join(", ")} rows cleared.
          Eligible patients in them: <b>{shown(release.count.eligible)}</b>. This demo moves no files. The hashes and decisions are
          under Release record.</p>
        {release.sample.length > 0 && <details><summary>Compare {plural(release.sample.length, "note")} before and after cleaning</summary>
          <ul className="samples">{release.sample.map((s) => <li key={s.note}><b>{s.note}</b>
            <div><small>As the hospital sent it</small><p className="note">{s.sent}</p></div>
            <div><small>As researchers will read it</small><p className="note">{s.cleaned}</p></div></li>)}</ul></details>}</>
      : check && <>
        <p>{advice(check, need)}</p>
        {todo.terraform.length > 0 && <div className="step">
          <button disabled={busy} onClick={doing.terraform}>Write the edit into main.tf</button>
          <span>{todo.terraform.map((f) => f.found).join(" ")}</span>
          <details><summary>See the edit to main.tf</summary><Diff text={check.terraform_diff} /></details></div>}
        {todo.paper.map((f) => <div className="step" key={f.id}>
          <button disabled={busy} onClick={() => doing.sign(f.id)}>Record signed wording</button>
          <span>{f.found} Press this once both sides have signed: <q>{check.drafts[f.id]}</q></span></div>)}
        {todo.resend.length > 0 && <div className="step">
          {desk.resent && <button disabled={busy} onClick={doing.resend}>Load the corrected delivery</button>}
          <span>{todo.resend.map((f) => f.found).join(" ")} {!desk.resent && "Put the new file in under Source files."}</span></div>}
        {todo.edit.map((f) => <div className="step" key={f.id}><span><b>{f.title}.</b> {f.found} {f.action}</span></div>)}
        {check.state === "ready" && <button disabled={busy} onClick={doing.release}>{busy ? "Running" : "Run the release check"}</button>}
        {check.state === "ready" && <p className="hint">The desk reads main.tf, not the live account. Run terraform apply before real files
          move.</p>}
      </>}
  </section>;
}

function Diff({ text }: { text: string }) {
  return <pre className="diff">{text.split("\n").map((line, i) =>
    <span key={i} className={line[0] === "+" ? "add" : line[0] === "-" ? "cut" : ""}>{line}{"\n"}</span>)}</pre>;
}

/** Long Terraform names may wrap at an underscore, not in the middle of a word. */
const breakable = (name: string) => name.split(/(?<=[_.])/).flatMap((part, i) => [<wbr key={i} />, part]);

const LABEL: Record<Finding["state"], string> = { open: "Open", treated: "Handled at release", met: "Met" };

export function Findings({ check }: { check: Check }) {
  const row = (f: Finding) => <li key={f.id} className={f.state}>
    <div className="point"><span className="state">{LABEL[f.state]}</span><h3>{f.title}</h3></div>
    <div><small>{f.clause ? `Signed, clause ${f.clause}` : "Not in the term sheet"}</small>
      <p>{f.signed ?? "No signed term covers this point, so our own rule applies."}</p></div>
    <div><small>{breakable(f.where)}</small><p>{f.found}</p>{f.action && <p className="action">{f.action}</p>}</div>
  </li>;
  const met = check.findings.filter((f) => f.state === "met");
  const rest = check.findings.filter((f) => f.state !== "met");
  return <>{rest.length > 0 && <ul className="findings">{rest.map(row)}</ul>}
    <details className="met" key={String(!rest.length)} open={!rest.length}><summary>{plural(met.length, "point")} met</summary><ul className="findings">{met.map(row)}</ul></details></>;
}

const DIMS: Record<string, string> = { dates: "How dates leave", notes: "Physician notes", units: "Mislabelled lab units" };

export function Plan({ check, picked, pick, best }: { check: Check; picked: Record<string, string>; pick(dim: string, id: string): void; best(): void }) {
  return <section aria-labelledby="plan"><h2 id="plan">What each way costs the study</h2>
    {Object.entries(check.options).map(([dim, options]) => <fieldset key={dim}><legend>{DIMS[dim]}</legend>
      {options.map((o) => ({ ...o, on: picked[dim] ? picked[dim] === o.id : o.active })).map((o) =>
        <label key={o.id} className={o.on ? "option on" : "option"}>
        <input type="radio" name={dim} checked={o.on} onChange={() => pick(dim, o.id)} />
        <span><b>{o.label}</b>{o.best && <em>Recommended</em>}
          <span>{plural(o.days, "working day")}, {shown(o.eligible)} eligible, {shown(o.unknown)} cannot tell</span>
          {o.why && <small>{o.why}</small>}</span></label>)}</fieldset>)}
    {!check.is_best && <button className="quiet" onClick={best}>Go back to the recommended plan</button>}
  </section>;
}

function NumberField({ label, value, set, step = 1, min = 0, optional }: { label: string; value: number | null;
  set(n: number | null): void; step?: number; min?: number; optional?: number }) {
  const [text, setText] = useState(String(value ?? optional ?? ""));
  const ok = text.trim() !== "" && Number.isFinite(Number(text)) && Number(text) >= min && (step < 1 || Number.isInteger(Number(text)));
  return <div className="field">
    {optional !== undefined && <input type="checkbox" aria-label={`Use ${label}`} checked={value !== null}
      onChange={(e) => set(e.target.checked ? (ok ? Number(text) : optional) : null)} />}
    <label>{label}<input type="number" step={step} min={min} value={text} disabled={value === null} aria-invalid={!ok}
      onChange={(e) => { setText(e.target.value); const n = Number(e.target.value);
        if (e.target.value.trim() !== "" && n >= min && (step < 1 || Number.isInteger(n))) set(n); }} />
      {!ok && <small role="alert">Not used. Enter a {step < 1 ? "number" : "whole number"} from {min}.</small>}</label></div>;
}

const ICD = /^[A-Z]\d[0-9A-Z]?(\.?[0-9A-Z]{1,4})?$/;

export function StudyForm({ study, setStudy, lead, setLead, desk }: { study: Study; setStudy(s: Study): void; lead: Lead;
  setLead(l: Lead): void; desk: Desk }) {
  const count = desk.release?.status === "released" ? desk.release.count : desk.check?.count;
  const [code, setCode] = useState(study.icd_prefix);
  const known = ICD.test(code);
  const put = (key: keyof Study) => (n: number | null) => setStudy({ ...study, [key]: n });
  return <section aria-labelledby="study"><h2 id="study">Who the study can count</h2>
    {count && <ol className="funnel">{count.steps.map((s) => <li key={s.name}><span>{s.name}</span><b>{shown(s.left)}</b>
      <i style={{ width: `${barWidth(s.left, count)}%` }} /></li>)}
      <li className="unknown"><span>Cannot tell from this data</span><b>{shown(count.unknown)}</b>
        <i style={{ width: `${barWidth(count.unknown, count)}%` }} /></li></ol>}
    {desk.check && count && [count.unknown, ...count.steps.map((s) => s.left)].includes(null) && <p className="hint">Withheld: a group under {desk.check.smallest} could be read or worked out from this list. Two plans side by side
      can still show a small difference.</p>}
    <div className="fields">
      <div className="field"><label>Diagnosis starts with<input value={code} maxLength={8} onChange={(e) => {
        const v = e.target.value.toUpperCase(); setCode(v); if (ICD.test(v)) setStudy({ ...study, icd_prefix: v }); }} aria-invalid={!known} />
        {!known && <small role="alert">Not used. Enter a code such as C34 or C34.1.</small>}</label></div>
      <NumberField label="Youngest age" value={study.age_min} set={put("age_min")} />
      <NumberField label="Oldest age" value={study.age_max} set={put("age_max")} />
      <NumberField label="Treated within days" value={study.treatment_days} set={put("treatment_days")} optional={42} />
      <NumberField label="Hemoglobin at least (g/dL)" value={study.lab_min} set={put("lab_min")} step={0.1} optional={9} />
      <NumberField label="ECOG at most" value={study.ecog_max} set={put("ecog_max")} optional={1} />
      <NumberField label="Patients the study needs" value={study.min_patients} set={put("min_patients")} min={1} />
    </div>
    <h3>Working days an answer takes</h3>
    <p className="hint">Our own work counts as half a day for each edit and one day for the release. It runs while we wait, so the longest
      one sets the date.</p>
    <div className="fields">{([["legal_days", "Legal amendment"], ["privacy_days", "Privacy officer"], ["hospital_days", "Hospital IT"]] as const)
      .map(([key, label]) => <NumberField key={key} label={label} value={lead[key]} set={(n) => setLead({ ...lead, [key]: n ?? 0 })} />)}</div>
  </section>;
}

const TEXTS = { agreement: "agreement.md", terms: "terms.yaml", terraform: "main.tf", manifest: "manifest.yaml" } as const;
const CSVS: FileName[] = ["patients", "diagnoses", "treatments", "labs", "notes"];

export function Tabs({ desk, save }: { desk: Desk; save(ws: Workspace): void }) {
  const [tab, setTab] = useState("messages");
  const record = desk.release?.status === "released" ? desk.release.record : null;
  const names = { messages: "Messages to send", sql: "Feasibility SQL", sources: "Source files", record: "Release record" };
  return <section className="tabs"><div className="row" role="tablist">{Object.entries(names).map(([id, label]) =>
    <button key={id} role="tab" aria-selected={tab === id} className="quiet" onClick={() => setTab(id)}>{label}</button>)}</div>
    <div role="tabpanel">
      {tab === "messages" && (desk.check?.messages.length ? desk.check.messages.map((m) => <article key={m.to}>
        <h3>To {m.to}</h3><p><b>{m.subject}</b></p><pre>{m.body}</pre><Copy text={`${m.subject}\n\n${m.body}`} /></article>)
        : <p>No message is needed for this plan.</p>)}
      {tab === "sql" && desk.check && <><p>Written from the criteria above and run in DuckDB on the treated tables. NULL means the data
        cannot tell.</p><pre>{desk.check.count.sql}</pre><Copy text={desk.check.count.sql} /></>}
      {tab === "sources" && <Sources desk={desk} save={save} />}
      {tab === "record" && (record ? <><p>Hashes, counts and decisions. This demo offers no cleaned file for download.</p>
        <pre>{JSON.stringify(record, null, 2)}</pre><Copy text={JSON.stringify(record, null, 2)} /></>
        : <p>There is no record yet. It is written when the release check passes.</p>)}
    </div></section>;
}

function Copy({ text }: { text: string }) {
  const [state, setState] = useState("Copy");
  return <button className="quiet" onClick={() => navigator.clipboard.writeText(text).then(() => setState("Copied"),
    () => setState("Select the text to copy it"))} onBlur={() => setState("Copy")}>{state}</button>;
}

function Sources({ desk, save }: { desk: Desk; save(ws: Workspace): void }) {
  const [file, setFile] = useState<string>("terms");
  const isText = file in TEXTS;
  const saved = isText ? desk.ws[file as keyof typeof TEXTS] : desk.ws.files[file as FileName] ?? "";
  const [draft, setDraft] = useState<{ file: string; from: string; text: string } | null>(null);
  const [trouble, setTrouble] = useState("");
  // A draft belongs to the text it started from. If that text changed since, the draft is dropped.
  const text = draft?.file === file && draft.from === saved ? draft.text : saved;
  const edit = (t: string) => setDraft({ file, from: saved, text: t });
  const keep = (t: string) => save(isText ? { ...desk.ws, [file]: t } : { ...desk.ws, files: { ...desk.ws.files, [file]: t } });
  const manifest = async () => {
    setTrouble("");
    try { save({ ...desk.ws, ...await call<{ manifest: string }>("manifest", { files: desk.ws.files }) }); }
    catch (e) { setTrouble(e instanceof ApiError ? e.problem.message : "That did not work."); }
  };
  return <><p>Paste or load your own text here. The server keeps none of it. Do not use real patient data in this demo.</p>
    <div className="row"><label>File <select value={file} onChange={(e) => setFile(e.target.value)}>
      {Object.entries(TEXTS).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
      {CSVS.map((n) => <option key={n} value={n}>{n}.csv</option>)}</select></label>
      <label className="load">Load from disk <input type="file" onChange={async (e) => {
        const picked = e.target.files?.[0]; e.target.value = "";
        if (!picked) return;
        if (picked.size > 1_000_000) setTrouble("That file is over 1 MB."); else { setTrouble(""); edit(await picked.text()); } }} /></label></div>
    <textarea aria-label="File content" value={text} spellCheck={false} rows={18} onChange={(e) => edit(e.target.value)} />
    <div className="row"><button disabled={text === saved} onClick={() => keep(text)}>Check this text</button>
      {!isText && <button className="quiet" disabled={text !== saved} onClick={() => void manifest()}>Write a matching manifest</button>}
      {trouble && <span role="alert">{trouble}</span>}</div>
    {!isText && <p className="hint">An edited file no longer matches the hospital's checksum. That is reported, as it should be. Write a
      matching manifest to act as the sender.</p>}</>;
}
