import { useEffect, useRef, useState } from "react";
import { MAX_PEOPLE, MAX_WORK, readPlan, type Texts } from "./model/intake";

const BOXES: [keyof Texts, string, string][] = [
  ["people", "People", `One row each, at most ${MAX_PEOPLE} rows. "writes" and "approves" are areas with ; between them. On-call weeks are Mondays.`],
  ["work", "Work", `In priority order, at most ${MAX_WORK} rows. Leave "promised for" empty when nobody was promised anything.`],
  ["rules", "Rules", "Release dates, holidays, targets and past outages."],
];

export function OwnPlan({ texts, onUse }: { texts: Texts; onUse: (t: Texts) => void }) {
  const [draft, setDraft] = useState(texts);
  const [errors, setErrors] = useState<string[]>([]);
  const box = useRef<HTMLDivElement>(null);
  // The button is at the bottom of a long page and the list of faults at its top.
  useEffect(() => { if (errors.length) box.current?.scrollIntoView({ behavior: "smooth", block: "center" }); }, [errors]);
  const use = () => {
    const r = readPlan(draft);
    if ("errors" in r) setErrors(r.errors);
    else onUse(draft);
  };
  const load = async (box: keyof Texts, file: File | undefined) => {
    if (!file) return;
    if (file.size > 500_000) return setErrors([`${file.name} is larger than 500 kB.`]);
    const text = await file.text();
    setErrors([]);
    setDraft((d) => ({ ...d, [box]: text }));
  };
  return (
    <section>
      <h2>Use my own plan</h2>
      <p>Edit the rows, paste them from a spreadsheet, or open a CSV file. The changes you made to the old plan are cleared.</p>
      {errors.length > 0 && (
        <div ref={box} className="broke" role="alert">
          <b>{errors.length === 1 ? "One thing" : `${errors.length} things`} to fix. The plan in use has not changed.</b>
          <ul>{errors.slice(0, 12).map((e) => <li key={e}>{e}</li>)}</ul>
          {errors.length > 12 && <p>And {errors.length - 12} more.</p>}
        </div>
      )}
      {BOXES.map(([key, name, help]) => (
        <div key={key} className="box">
          <label htmlFor={key}><b>{name}</b> {help}</label>
          <textarea id={key} rows={key === "people" ? 13 : 16} spellCheck={false} wrap="off" value={draft[key]} onChange={(e) => setDraft({ ...draft, [key]: e.target.value })} />
          <div className="fields">
            <label>Open a file<input type="file" accept=".csv,.tsv,.txt,text/csv" onChange={(e) => { void load(key, e.target.files?.[0]); e.target.value = ""; }} /></label>
            <a download={`${key}.csv`} href={`data:text/csv;charset=utf-8,${encodeURIComponent(draft[key])}`}>Download {name.toLowerCase()}.csv</a>
          </div>
        </div>
      ))}
      <button className="main" onClick={use}>Check and use this plan</button>
    </section>
  );
}
