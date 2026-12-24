import { type ReactNode, useEffect, useRef, useState } from "react";
import { post } from "./api";
import type { DateType, Engagement, Engineer, Intake, Kind, Package, Plan, Rules } from "./types";
import { hours, KIND, newId, skillsOf } from "./view";

type Save = (p: Plan) => Promise<string>;

export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { ref.current?.showModal(); }, []);
  return (
    <dialog ref={ref} onClose={onClose} aria-label={title}>
      <header><h2>{title}</h2><button onClick={() => ref.current?.close()}>Close</button></header>{children}
    </dialog>
  );
}

function useSave(save: Save, onClose: () => void) {
  const [error, setError] = useState("");
  return { error, setError, run: async (p: Plan) => { const e = await save(p); if (e) setError(e); else onClose(); return !e; } };
}
const Num = ({ label, value, set, step = 1 }: { label: string; value: number; set: (n: number) => void; step?: number }) => (
  <label>{label}<input type="number" step={step} value={Number.isNaN(value) ? "" : value} onChange={(e) => set(e.target.valueAsNumber)} /></label>);
const words = (s: string) => s.split(/[;,]/).map((x) => x.trim()).filter(Boolean);
const Err = ({ text }: { text: string }) => (text ? <p className="error" role="alert">{text}</p> : null);

export function EngineerDialog({ plan, name, save, onClose }: { plan: Plan; name: string; save: Save; onClose: () => void }) {
  const [e, setE] = useState<Engineer>(plan.engineers.find((x) => x.name === name)!);
  const [lead, setLead] = useState(e.lead.join(", "));
  const [learning, setLearning] = useState(e.learning.join(", "));
  const s = useSave(save, onClose);
  const flip = (w: number) => setE({ ...e, out_weeks: e.out_weeks.includes(w) ? e.out_weeks.filter((x) => x !== w) : [...e.out_weeks, w].sort((a, b) => a - b) });
  return (
    <Modal title={`${e.name}, ${e.city || "bench"}`} onClose={onClose}>
      <div className="fields">
        <Num label="Delivery hours a week" value={e.hours} set={(hours) => setE({ ...e, hours })} />
        <Num label="Hours from UTC" step={0.5} value={e.utc_offset} set={(utc_offset) => setE({ ...e, utc_offset })} />
        <label>Can lead<input value={lead} onChange={(x) => setLead(x.target.value)} /></label>
        <label>Is learning<input value={learning} onChange={(x) => setLearning(x.target.value)} /></label>
      </div>
      <p>Weeks out</p>
      <div className="row weeks">{Array.from({ length: 13 }, (_, i) => i + 1).map((w) => (
        <button key={w} aria-pressed={e.out_weeks.includes(w)} onClick={() => flip(w)}>W{w}</button>))}</div>
      <Err text={s.error} />
      <button className="primary" onClick={() => s.run({ ...plan, engineers: plan.engineers.map((x) => (x.name === name ? { ...e, lead: words(lead), learning: words(learning) } : x)) })}>Save</button>
    </Modal>
  );
}

export function WorkDialog({ plan, id, save, onClose }: { plan: Plan; id: string; save: Save; onClose: () => void }) {
  const isAsk = plan.asks.some((g) => g.id === id);
  const [g, setG] = useState<Engagement>([...plan.committed, ...plan.asks].find((x) => x.id === id)!);
  const s = useSave(save, onClose);
  const swap = (next: Engagement[]) => (list: Engagement[]) => list.flatMap((x) => (x.id === id ? next : [x]));
  const put = (next: Engagement[]) => ({ ...plan, committed: swap(next)(plan.committed), asks: swap(next)(plan.asks) });
  const pack = (i: number, p: Partial<Package>) => setG({ ...g, packages: g.packages.map((x, j) => (j === i ? { ...x, ...p } : x)) });
  return (
    <Modal title={`${g.customer}: ${g.title}`} onClose={onClose}>
      <div className="fields">
        <label>What the date is<select value={g.date_type} onChange={(e) => setG({ ...g, date_type: e.target.value as DateType })}>
          <option value="renewal">First renewals on the new system</option><option value="fixed">Fixed date</option><option value="target">Internal target</option></select></label>
        <label>Date<input type="date" value={g.due} onChange={(e) => setG({ ...g, due: e.target.value, queue_date: null })} /></label>
        {g.date_type === "renewal" && <Num label="Renewal notice, days" value={g.notice_days} set={(notice_days) => setG({ ...g, notice_days })} />}
        <Num label={g.date_type === "renewal" ? "Cost of each month missed, $" : g.date_type === "target" ? "Cost of each week late, $" : "Cost of missing it, $"} value={g.miss_cost} set={(miss_cost) => setG({ ...g, miss_cost })} />
        <Num label="Worth, $" value={g.value} set={(value) => setG({ ...g, value })} />
        <Num label="Customer hours from UTC" step={0.5} value={g.utc_offset} set={(utc_offset) => setG({ ...g, utc_offset })} />
        {isAsk && <label>Engineer they asked for<select value={g.requested_owner} onChange={(e) => setG({ ...g, requested_owner: e.target.value })}>
          <option value="">Nobody in particular</option>{plan.engineers.map((e) => <option key={e.name}>{e.name}</option>)}</select></label>}
      </div>
      <div className="scroll"><table><thead><tr><th>Package</th><th>Skill</th><th>Hours left</th>{!isAsk && <th>Engineer</th>}<th>With the customer</th></tr></thead><tbody>
        {g.packages.map((p, i) => (
          <tr key={p.name}><td>{p.name}{!!p.after?.length && <small>after {p.after.join(", ")}</small>}</td>
            <td><select aria-label={`Skill for ${p.name}`} value={p.skill} onChange={(e) => pack(i, { skill: e.target.value })}>{skillsOf(plan).map((k) => <option key={k}>{k}</option>)}</select></td>
            <td><input aria-label={`Hours for ${p.name}`} type="number" value={Number.isNaN(p.hours) ? "" : p.hours} onChange={(e) => pack(i, { hours: e.target.valueAsNumber })} /></td>
            {!isAsk && <td><select aria-label={`Engineer for ${p.name}`} value={p.owner ?? ""} onChange={(e) => pack(i, { owner: e.target.value })}>{plan.engineers.map((e) => <option key={e.name}>{e.name}</option>)}</select></td>}
            <td><input aria-label={`${p.name} is done with the customer`} type="checkbox" checked={!!p.customer_facing} onChange={(e) => pack(i, { customer_facing: e.target.checked })} /></td></tr>))}
      </tbody></table></div>
      <Err text={s.error} />
      <div className="row"><button className="primary" onClick={() => s.run(put([g]))}>Save</button>
        <button onClick={() => s.run(put([]))}>{isAsk ? "Remove this ask" : "Remove this work"}</button></div>
    </Modal>
  );
}

const RULES: [keyof Rules, string][] = [
  ["switch_hours", "Hours lost for each extra customer in a week"], ["max_parallel", "Most customers one person serves in a week"],
  ["handover_hours", "Handover hours when started work changes hands"], ["learning_factor", "How much longer a learner takes (times)"],
  ["min_overlap", "Shared hours a day needed for work with a customer"], ["test_days", "Days of testing before renewal offers go out"]];

export function RulesDialog({ plan, save, onClose }: { plan: Plan; save: Save; onClose: () => void }) {
  const [r, setR] = useState(plan.rules);
  const s = useSave(save, onClose);
  return (
    <Modal title="House rules" onClose={onClose}>
      <p>Every answer follows these. Change one and the answers change with it.</p>
      <div className="fields">{RULES.map(([k, label]) => <Num key={k} label={label} step={k === "learning_factor" ? 0.1 : 1} value={r[k]} set={(n) => setR({ ...r, [k]: n })} />)}</div>
      <Err text={s.error} /><button className="primary" onClick={() => s.run({ ...plan, rules: r })}>Save</button>
    </Modal>
  );
}

export function SheetsDialog({ plan, save, onClose }: { plan: Plan; save: Save; onClose: () => void }) {
  const [start, setStart] = useState(plan.start);
  const [bench, setBench] = useState("");
  const [work, setWork] = useState("");
  const s = useSave(save, onClose);
  const { setError } = s;
  useEffect(() => {
    post<{ bench: string; work: string }>("sheets/export", { plan }).then((r) => { setBench(r.bench); setWork(r.work); }, (e: Error) => setError(e.message));
  }, [plan, setError]);
  const load = async () => {
    try { await s.run(await post<Plan>("sheets/import", { start, rules: plan.rules, bench, work })); } catch (e) { setError((e as Error).message); }
  };
  return (
    <Modal title="Your own plan" onClose={onClose}>
      <p>These two sheets are the plan you are looking at. Edit them, or paste your own from a spreadsheet with the same column names. The plan is kept in this browser. The server holds recent answers in memory and saves no file.</p>
      <label>First Monday<input type="date" value={start} onChange={(e) => setStart(e.target.value)} /></label>
      <label>Bench<textarea rows={7} spellCheck={false} value={bench} onChange={(e) => setBench(e.target.value)} /></label>
      <label>Work: one line for each package, status is committed or ask<textarea rows={12} spellCheck={false} value={work} onChange={(e) => setWork(e.target.value)} /></label>
      <Err text={s.error} /><button className="primary" onClick={load}>Load this plan</button>
    </Modal>
  );
}

const EXAMPLE = `Hi, Fennel Creek Mutual want to add dwelling fire in three states for renewals from June 1. We need the rating built and 12,000 policies converted. They do not need billing, that stays on their old system. Worth about $90k. Can we tell them yes this week?`;

export function IntakeDialog({ plan, save, onClose, onAdded }: { plan: Plan; save: Save; onClose: () => void; onAdded: (id: string) => void }) {
  const [text, setText] = useState(EXAMPLE);
  const [got, setGot] = useState<Intake>();
  const [due, setDue] = useState("");
  const [busy, setBusy] = useState(false);
  const s = useSave(save, onClose);
  const read = async () => {
    setBusy(true); s.setError(""); setGot(undefined);
    try { const r = await post<Intake>("intake", { plan, text }); setGot(r); setDue(r.draft.due ?? ""); } catch (e) { s.setError((e as Error).message); }
    setBusy(false);
  };
  const add = async () => {
    if (!got) return;
    if (plan.asks.length >= 6) return s.setError("The desk holds six asks. Answer or remove one first.");
    const id = newId(plan, `${got.draft.customer} ${got.draft.title}`);
    const ask: Engagement = { ...got.draft, id, due, miss_cost: 0, utc_offset: -6, place: "date", queue_date: null };
    if (await s.run({ ...plan, asks: [...plan.asks, ask] })) onAdded(id);
  };
  return (
    <Modal title="Paste an ask" onClose={onClose}>
      <label>The request as it reached you<textarea rows={6} maxLength={4000} value={text} onChange={(e) => { setText(e.target.value); setGot(undefined); }} /></label>
      <button className={got ? "" : "primary"} disabled={busy || text.trim().length < 10} onClick={read}>{busy ? "Reading…" : "Read the request"}</button>
      {got && (
        <>
          <p className={`source ${got.source}`}>{got.source === "model" ? `Read by a language model (${got.label}) and checked by code` : "Read by word rules, not by a model"}</p>
          {got.notes.map((n) => <p className="note" key={n}>{n}</p>)}
          <h3>{got.draft.customer}, {KIND[got.draft.kind as Kind].toLowerCase()}</h3>
          <div className="scroll"><table><thead><tr><th>Skill</th><th>Hours</th><th>How they were set</th><th>Words it rests on</th></tr></thead>
            <tbody>{got.basis.map((b, i) => <tr key={i}><td>{b.skill}</td><td>{hours(b.hours)}</td><td>{b.how}</td><td>{b.quote && <q>{b.quote}</q>}</td></tr>)}</tbody></table></div>
          {got.questions.length > 0 && <><h3>Settle before anyone writes a statement of work</h3><ul>{got.questions.map((q) => <li key={q}>{q}</li>)}</ul></>}
          <label>Date it must meet<input type="date" value={due} onChange={(e) => setDue(e.target.value)} /></label>
          {!got.draft.packages.length && <p className="note">No work the desk can size was found. Say which skill is needed: rating, conversion, billing, claims, portal or integrations.</p>}
        </>)}
      <Err text={s.error} />
      {got && <button className="primary" disabled={!due || !got.draft.packages.length} onClick={add}>Add to the asks</button>}
    </Modal>
  );
}
