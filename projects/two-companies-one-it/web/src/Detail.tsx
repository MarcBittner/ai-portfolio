import { useEffect, useRef, useState } from "react";
import type { Commit } from "./App";
import { call } from "./api";
import type { Overview, Patch, System, Workspace } from "./types";
import { addSystem, applyPatch, fmt, plural, removeSystem, usd } from "./view";

type Props = {
  ws: Workspace; view: Overview; target: string | System; commit: Commit; error: string; close: () => void;
};
type NumberKey = { [K in keyof System]: System[K] extends number ? K : never }[keyof System];

const NUMBERS: [NumberKey, string][] = [
  ["annual_cost", "Cost a year ($)"], ["notice_days", "Notice (days)"], ["term_months", "Renews for (months)"],
  ["seats", "Paid seats"], ["clinics", "Clinics"], ["move_hours", "Hours to move off it"],
  ["wait_days", "Days both must run"], ["repoint_hours", "Hours to repoint it"], ["bridge_months", "Agreed extra months"],
  ["records", "Patient records in it"], ["records_archived", "Records in the archive"],
];
const FLAGS: [("mfa" | "patient_data" | "baa" | "repoint_early"), string][] = [
  ["mfa", "Enforces multi-factor sign-in"], ["patient_data", "Holds patient data"], ["baa", "BAA is signed"],
  ["repoint_early", "Repoint it before it is retired"],
];

export function Detail({ ws, view, target, commit, error, close }: Props) {
  const isNew = typeof target !== "string";
  const current = isNew ? target : ws.systems.find((s) => s.id === target);
  const [form, setForm] = useState<System | undefined>(current);
  const [refused, setRefused] = useState<string[]>([]);
  const box = useRef<HTMLDialogElement>(null);
  useEffect(() => { box.current?.showModal(); }, []);
  if (!form || !current) return null;

  const item = isNew ? undefined : view.items[current.id];
  const usage = ws.sign_ins?.systems[current.id];
  const put = (change: Partial<System>) => setForm({ ...form, ...change });

  const store = async (e: React.FormEvent) => {
    e.preventDefault();
    const s = { ...form, name: form.name.trim(), function: form.function.trim() };
    if (await commit(isNew ? addSystem(ws, s) : applyPatch(ws, { systems: { [s.id]: s } }))) close();
  };
  const switchOff = async () => {
    setRefused([]);
    try {
      const out = await call<{ patch: Patch }>("/api/switch-off", { workspace: ws, system: current.id });
      if (await commit(out.patch)) close();
    } catch (e) {
      setRefused([(e as Error).message]);
    }
  };

  return (
    <dialog ref={box} onClose={close} aria-label={form.name || "New tool"}>
      <div className="top">
        <h2>{isNew ? "Add a tool" : current.name}</h2>
        <button onClick={() => box.current?.close()}>Close</button>
      </div>

      {item && current.status !== "off" && (
        <>
          <p>{item.why}</p>
          {item.work.length > 1 && <p className="small">{Math.round(item.hours * 10) / 10} h is {item.work.join(" + ")}.</p>}
          <h3>Can it go off today?</h3>
          <ul className="checks">
            {item.checks.map((c) => (
              <li key={c.text} className={c.ok ? "ok" : c.blocking ? "no" : "info"}>
                <b>{c.ok ? "Clear" : c.blocking ? "Stops it" : "Note"}</b>{c.text}
              </li>
            ))}
          </ul>
          {refused.map((r) => <p className="error" role="alert" key={r}>Refused. {r}</p>)}
          <button className="main" onClick={switchOff}>Switch it off</button>
        </>
      )}
      {usage && usage.recent.length > 0 && (
        <>
          <h3>Latest sign-ins</h3>
          <div className="scroll">
            <table>
              <tbody>
                {usage.recent.map((r) => (
                  <tr key={r.person + r.at}><td>{fmt(r.at.slice(0, 10))}, {r.at.slice(11)}</td><td>{r.person}</td><td>{r.clinic}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="small">
            {plural(usage.people, "person", "people")} at {plural(Object.keys(usage.clinics).length, "site")} in 30 days.
          </p>
        </>
      )}
      {!isNew && <Costs view={view} ws={ws} id={current.id} />}

      <form onSubmit={store}>
        <h3>{isNew ? "What is known about it" : "Facts the plan uses"}</h3>
        <div className="fields">
          <label>Name<input required maxLength={60} value={form.name} onChange={(e) => put({ name: e.target.value })} /></label>
          <label>
            Job
            <input required maxLength={40} list="jobs" value={form.function} onChange={(e) => put({ function: e.target.value })} />
          </label>
          <datalist id="jobs">{view.choices.map((c) => <option key={c.function} value={c.function} />)}</datalist>
          <label>
            Came from
            <select value={form.side} onChange={(e) => put({ side: e.target.value as "A" | "B" })}>
              <option value="A">{ws.name_a}</option><option value="B">{ws.name_b}</option>
            </select>
          </label>
          <label>
            Contract ends
            <input type="date" required value={form.contract_end} onChange={(e) => put({ contract_end: e.target.value })} />
          </label>
          <label>
            Notice
            <select value={form.notice} onChange={(e) => put({ notice: e.target.value as System["notice"] })}>
              <option value="none">Not sent</option><option value="sent">Sent</option>
            </select>
          </label>
          <label>
            Move
            <select value={form.status} onChange={(e) => put({ status: e.target.value as System["status"] })}>
              <option value="live">Not done</option><option value="moved">Everyone has moved</option>
              {form.status === "off" && <option value="off">Switched off</option>}
            </select>
          </label>
          {NUMBERS.map(([key, label]) => (
            <label key={key}>
              {label}
              <input type="number" min={key === "term_months" ? 1 : 0} step={1} required
                value={Number.isNaN(form[key]) ? "" : form[key]} onChange={(e) => put({ [key]: e.target.valueAsNumber })} />
            </label>
          ))}
        </div>
        <fieldset>
          <legend>Needs these to run</legend>
          <div className="needs">
            {ws.systems.filter((s) => s.id !== form.id).map((s) => (
              <label className="flag" key={s.id}>
                <input type="checkbox" checked={form.needs.includes(s.id)}
                  onChange={(e) => put({ needs: e.target.checked ? [...form.needs, s.id] : form.needs.filter((n) => n !== s.id) })} />
                {s.name}
              </label>
            ))}
          </div>
        </fieldset>
        {FLAGS.map(([key, label]) => (
          <label className="flag" key={key}>
            <input type="checkbox" checked={form[key]} onChange={(e) => put({ [key]: e.target.checked })} />{label}
          </label>
        ))}
        {error && <p className="error" role="alert">{error}</p>}
        <div className="actions">
          <button className="main">{isNew ? "Add it" : "Save and plan again"}</button>
          {!isNew && ws.systems.length > 1 && (
            <button type="button" onClick={async () => { if (await commit(removeSystem(ws, current.id))) close(); }}>
              Remove from the list
            </button>
          )}
        </div>
      </form>
    </dialog>
  );
}

function Costs({ view, ws, id }: { view: Overview; ws: Workspace; id: string }) {
  const choice = view.choices.find((c) => c.systems.includes(id));
  if (!choice || choice.candidates.length < 2) return null;
  return (
    <>
      <h3>{choice.function}: what keeping each one costs over three years</h3>
      <div className="scroll">
        <table className="costs">
          <thead>
            <tr>
              <th>Keep</th><th className="num">Run it for everyone</th><th className="num">Left on the other contract</th>
              <th className="num">Staff time to move</th><th className="num">Total</th>
            </tr>
          </thead>
          <tbody>
            {choice.candidates.map((c) => (
              <tr key={c.id}>
                <td>
                  {ws.systems.find((s) => s.id === c.id)!.name}
                  {c.unfit.map((u) => <p className="effect" key={u}>{u}</p>)}
                </td>
                <td className="num">{usd(c.run_cost)}</td><td className="num">{usd(c.left_on_others)}</td>
                <td className="num">{usd(c.move_cost)}</td><td className="num"><strong>{usd(c.total)}</strong></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
