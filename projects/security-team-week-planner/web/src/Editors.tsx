import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { importTable } from "./api";
import type { Imported, Item, Kind, Person, Policy, Setup, Skill } from "./types";
import { DATA, KINDS, SKILLS, addItems, day, freshId, plural } from "./view";

export function Dialog({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { ref.current?.showModal(); }, []);
  return (
    <dialog ref={ref} onClose={onClose} aria-label={title}>
      <div className="dialog-head"><h2>{title}</h2><button type="button" onClick={() => ref.current?.close()}>Close</button></div>
      {children}
    </dialog>
  );
}

function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return <label className="field"><span>{label}</span>{children}{hint && <small>{hint}</small>}</label>;
}

function Num({ value, onChange, ...rest }: { value: number; onChange: (n: number) => void; min: number; max: number; step?: number }) {
  const [text, setText] = useState(String(value));
  return <input type="number" required value={text} {...rest}
    onChange={(e) => { setText(e.target.value); if (e.target.value !== "") onChange(Number(e.target.value)); }} />;
}

function Skills({ value, onChange }: { value: Skill[]; onChange: (s: Skill[]) => void }) {
  return (
    <div className="checks">
      {(Object.keys(SKILLS) as Skill[]).map((s) => (
        <label key={s}><input type="checkbox" checked={value.includes(s)}
          onChange={(e) => onChange(e.target.checked ? [...value, s] : value.filter((x) => x !== s))} />{SKILLS[s]}</label>
      ))}
    </div>
  );
}

const blank = (kind: Kind, start: string): Item => ({
  id: "", kind, title: "", owner: "", needs: ["appsec"], days: 2, data: "none", arrived: start,
  ...(kind === "finding" ? { severity: "high", exposure: "internal", eng_days: 2 } : {}),
  ...(kind === "review" ? { launch: start, buffer_days: 3 } : {}),
});

export function ItemEditor({ setup, item, kind, facts, onSave, onClose }: {
  setup: Setup; item: Item | null; kind: Kind; facts?: ReactNode; onSave: (s: Setup) => void; onClose: () => void;
}) {
  const [d, setD] = useState<Item>(item ?? blank(kind, setup.start));
  const set = (part: Partial<Item>) => setD({ ...d, ...part });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const items = item ? setup.items.map((i) => (i.id === item.id ? d : i)) : [...setup.items, { ...d, id: freshId(setup.items, kind) }];
    onSave({ ...setup, items });
  };
  return (
    <Dialog title={item ? item.title : `Add to ${KINDS[kind].toLowerCase()}`} onClose={onClose}>
      {facts}
      <form onSubmit={submit}>
        <Field label="Title"><input required maxLength={120} value={d.title} onChange={(e) => set({ title: e.target.value })} /></Field>
        <Field label="Engineering leader who decides"><input required maxLength={120} value={d.owner} onChange={(e) => set({ owner: e.target.value })} /></Field>
        <div className="pair">
          <Field label="Days for the security team"><Num value={d.days} min={0.5} max={40} step={0.5} onChange={(days) => set({ days })} /></Field>
          <Field label="Data behind it">
            <select value={d.data ?? "none"} onChange={(e) => set({ data: e.target.value as Item["data"] })}>
              {Object.entries(DATA).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </Field>
          <Field label={kind === "finding" ? "Found on" : "Arrived on"}><input type="date" required value={d.arrived} onChange={(e) => set({ arrived: e.target.value })} /></Field>
          {kind === "review" && <>
            <Field label="Launch date"><input type="date" required value={d.launch ?? ""} onChange={(e) => set({ launch: e.target.value })} /></Field>
            <Field label="Working days to act on the review"><Num value={d.buffer_days ?? 3} min={0} max={30} onChange={(buffer_days) => set({ buffer_days })} /></Field>
          </>}
          {kind === "finding" && <>
            <Field label="Scanner severity">
              <select value={d.severity ?? "high"} onChange={(e) => set({ severity: e.target.value as Item["severity"] })}>
                {["critical", "high", "medium", "low"].map((s) => <option key={s}>{s}</option>)}
              </select>
            </Field>
            <Field label="Reachable from">
              <select value={d.exposure ?? "internal"} onChange={(e) => set({ exposure: e.target.value as Item["exposure"] })}>
                <option value="internet">the internet</option><option value="partner">a partner API</option><option value="internal">inside only</option>
              </select>
            </Field>
            <Field label="Working days Engineering needs for the fix"><Num value={d.eng_days ?? 0} min={0} max={60} onChange={(eng_days) => set({ eng_days })} /></Field>
          </>}
          {kind === "project" && <Field label="Due" hint="Empty means the end of the plan"><input type="date" value={d.due ?? ""} onChange={(e) => set({ due: e.target.value || null })} /></Field>}
        </div>
        {kind === "project" && <Field label="Audit commitment" hint="If filled in, the project may not be paused and needs a due date"><input maxLength={120} value={d.audit ?? ""} onChange={(e) => set({ audit: e.target.value })} /></Field>}
        <fieldset><legend>Skills one person must have</legend><Skills value={d.needs} onChange={(needs) => set({ needs })} /></fieldset>
        <div className="checks">
          {kind === "review" && <>
            <label><input type="checkbox" checked={d.launch_fixed ?? false} onChange={(e) => set({ launch_fixed: e.target.checked })} />Launch date fixed by contract</label>
            <label><input type="checkbox" checked={d.ai_acts ?? false} onChange={(e) => set({ ai_acts: e.target.checked })} />AI feature that can act on a booking</label>
          </>}
          {kind === "finding" && <label><input type="checkbox" checked={d.exploited ?? false} onChange={(e) => set({ exploited: e.target.checked })} />Attackers are using it now</label>}
        </div>
        <div className="row">
          <button className="primary" disabled={!d.needs.length}>Save and plan again</button>
          {item && <button type="button" onClick={() => onSave({ ...setup, items: setup.items.filter((i) => i.id !== item.id) })}>Remove from the work</button>}
        </div>
      </form>
    </Dialog>
  );
}

export function PersonEditor({ setup, person, onSave, onClose }: {
  setup: Setup; person: Person | null; onSave: (s: Setup) => void; onClose: () => void;
}) {
  const [d, setD] = useState<Person>(person ?? { name: "", skills: ["appsec"], days_per_week: 4, off: [] });
  const [from, setFrom] = useState(""), [to, setTo] = useState("");
  const off = d.off ?? [];
  const addOff = () => {
    const days = new Set(off);
    const end = Date.parse(to || from);
    for (let t = Date.parse(from), n = 0; t <= end && n < 60; t += 86_400_000, n++) {
      if (![0, 6].includes(new Date(t).getUTCDay())) days.add(new Date(t).toISOString().slice(0, 10));
    }
    setD({ ...d, off: [...days].sort().slice(0, 60) });
    setFrom(""); setTo("");
  };
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const people = person ? setup.people.map((p) => (p.name === person.name ? d : p)) : [...setup.people, d];
    onSave({ ...setup, people });
  };
  return (
    <Dialog title={person ? person.name : "Add a person"} onClose={onClose}>
      <form onSubmit={submit}>
        <div className="pair">
          <Field label="Name or role"><input required maxLength={120} value={d.name} onChange={(e) => setD({ ...d, name: e.target.value })} /></Field>
          <Field label="Days a week for planned work" hint="After on-call, meetings and interruptions"><Num value={d.days_per_week} min={0} max={5} step={0.5} onChange={(days_per_week) => setD({ ...d, days_per_week })} /></Field>
        </div>
        <fieldset><legend>Skills</legend><Skills value={d.skills} onChange={(skills) => setD({ ...d, skills })} /></fieldset>
        <fieldset><legend>Days away</legend>
          <div className="row">
            <Field label="From"><input type="date" value={from} onChange={(e) => setFrom(e.target.value)} /></Field>
            <Field label="To"><input type="date" value={to} min={from} onChange={(e) => setTo(e.target.value)} /></Field>
            <button type="button" disabled={!from} onClick={addOff}>Add days away</button>
          </div>
          <p className="off">{off.length ? off.map((o) => (
            <button type="button" key={o} aria-label={`Remove ${day(o)}`} onClick={() => setD({ ...d, off: off.filter((x) => x !== o) })}>{day(o)} ×</button>
          )) : "None"}</p>
        </fieldset>
        <div className="row">
          <button className="primary" disabled={!d.skills.length}>Save and plan again</button>
          {person && setup.people.length > 1 && <button type="button" onClick={() => onSave({ ...setup, people: setup.people.filter((p) => p.name !== person.name) })}>Remove from the team</button>}
        </div>
      </form>
    </Dialog>
  );
}

const DEFAULTS: Policy = {
  review_sla: 10, light_days: 1, fix_days: [7, 30, 90, 180], vendor_days: 6, vendor_start: null, vendor_rate: 1900,
  rates: { late_answer: 2, light: 4, vendor_day: 3, launch_week: 12, fix_week: 8 },
};

export function RulesEditor({ setup, onSave, onClose }: { setup: Setup; onSave: (s: Setup) => void; onClose: () => void }) {
  const [p, setP] = useState<Policy>({ ...DEFAULTS, ...setup.policy, rates: { ...DEFAULTS.rates, ...setup.policy.rates } });
  const [start, setStart] = useState(setup.start), [weeks, setWeeks] = useState(setup.weeks);
  const [holidays, setHolidays] = useState(setup.holidays.join(", "));
  const rate = (key: keyof Policy["rates"], label: string) => (
    <Field label={label}><Num value={p.rates[key]} min={1} max={100} onChange={(n) => setP({ ...p, rates: { ...p.rates, [key]: n } })} /></Field>
  );
  const submit = (e: FormEvent) => {
    e.preventDefault();
    onSave({ ...setup, start, weeks, holidays: holidays.split(/[\s,;]+/).filter(Boolean), policy: p });
  };
  return (
    <Dialog title="Rules and prices" onClose={onClose}>
      <form onSubmit={submit}>
        <h3>What giving way costs</h3>
        <p>One point is one paused project day. The plan takes the way out with the fewest points. A vendor answer after the promised day pays for the late answer too. A missed date is worse than any number of points, and a red line has no price.</p>
        <div className="pair">
          {rate("late_answer", "Review answered after the promised day, before launch")}
          {rate("light", "Light review in place of a full one")}
          {rate("vendor_day", "One vendor day")}
          {rate("launch_week", "Launch moved by one week")}
          {rate("fix_week", "Fix date moved by one week (P4; ×2 for P3, ×3 for P2)")}
        </div>
        <h3>Promises and limits</h3>
        <div className="pair">
          <Field label="Working days to answer a review"><Num value={p.review_sla} min={1} max={60} onChange={(review_sla) => setP({ ...p, review_sla })} /></Field>
          <Field label="Days in a light review"><Num value={p.light_days} min={0.5} max={5} step={0.5} onChange={(light_days) => setP({ ...p, light_days })} /></Field>
          {[1, 2, 3, 4].map((l) => (
            <Field key={l} label={`Calendar days to fix a P${l}`}><Num value={p.fix_days[l - 1]} min={1} max={365}
              onChange={(n) => setP({ ...p, fix_days: p.fix_days.map((x, i) => (i === l - 1 ? n : x)) })} /></Field>
          ))}
          <Field label="Vendor days in the budget"><Num value={p.vendor_days} min={0} max={200} onChange={(vendor_days) => setP({ ...p, vendor_days })} /></Field>
          <Field label="Price of a vendor day in dollars"><Num value={p.vendor_rate} min={0} max={20000} onChange={(vendor_rate) => setP({ ...p, vendor_rate })} /></Field>
          <Field label="Vendor can start on"><input type="date" value={p.vendor_start ?? ""} onChange={(e) => setP({ ...p, vendor_start: e.target.value || null })} /></Field>
        </div>
        <h3>Calendar</h3>
        <div className="pair">
          <Field label="First Monday"><input type="date" required value={start} onChange={(e) => setStart(e.target.value)} /></Field>
          <Field label="Weeks to plan"><Num value={weeks} min={1} max={8} onChange={setWeeks} /></Field>
          <Field label="Public holidays" hint="Dates like 2027-01-18, with commas between"><input value={holidays} onChange={(e) => setHolidays(e.target.value)} /></Field>
        </div>
        <div className="row"><button className="primary">Save and plan again</button></div>
      </form>
    </Dialog>
  );
}

const EXAMPLE = `kind,title,owner,needs,days,arrived,data,severity,exposure,eng_days,launch
finding,Admin panel answers without a login,Platform lead,appsec,1,2027-01-08,identity,medium,internet,2,
review,Hotel partner webhook,Partner lead,appsec,2,2027-01-11,customer,,,,2027-02-03`;

export function PasteEditor({ setup, onSave, onClose }: { setup: Setup; onSave: (s: Setup) => void; onClose: () => void }) {
  const [text, setText] = useState(""), [replace, setReplace] = useState(false);
  const [got, setGot] = useState<Imported | null>(null), [error, setError] = useState("");
  const check = async (e: FormEvent) => {
    e.preventDefault();
    setGot(null); setError("");
    try { setGot(await importTable(text)); } catch (x) { setError((x as Error).message); }
  };
  return (
    <Dialog title="Paste work from your tracker" onClose={onClose}>
      <form onSubmit={check}>
        <p>Paste rows with a header line, from a CSV file or straight from a spreadsheet. The rows are read and not stored on the server.</p>
        <Field label="Table"><textarea rows={8} required value={text} placeholder={EXAMPLE} onChange={(e) => { setText(e.target.value); setGot(null); }} /></Field>
        <div className="row"><button className="primary">Check the rows</button><button type="button" onClick={() => { setText(EXAMPLE); setGot(null); }}>Fill in an example</button></div>
      </form>
      {error && <p className="error" role="alert">{error}</p>}
      {got && <div role="status">
        <p><strong>{plural(got.items.length, "row")} ready, {got.rejected.length} rejected.</strong></p>
        {got.rejected.length > 0 && <ul>{got.rejected.map((r) => <li key={r.row}>Row {r.row}: {r.why}</li>)}</ul>}
        {got.items.length > 0 && <>
          <div className="checks"><label><input type="checkbox" checked={replace} onChange={(e) => setReplace(e.target.checked)} />Replace the work that is there now</label></div>
          <div className="row"><button type="button" className="primary" onClick={() => onSave(addItems(setup, got.items, replace))}>Add {plural(got.items.length, "row")} and plan again</button></div>
        </>}
      </div>}
    </Dialog>
  );
}
