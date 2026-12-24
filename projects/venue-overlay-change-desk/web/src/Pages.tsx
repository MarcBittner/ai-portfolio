import { useState } from "react";
import { sayDay, workingDaysBetween } from "./core/dates";
import type { Result } from "./core/evaluate";
import { parsePlan, parseRequests, planTable, requestTable } from "./core/parse";
import { AREA_PER_PERSON } from "./core/rules";
import { MAX_OPEN } from "./core/search";
import { freshDesk, LIMITS, type Desk } from "./core/store";
import { RATE_KEYS, type Brief } from "./core/types";
import { DateField, NumberField } from "./Fields";
import { names } from "./Register";

export function Reviews({ desk, result }: { desk: Desk; result: Result }) {
  const { brief, reviewers } = desk.project;
  const days = workingDaysBetween(brief.statusDate, brief.freezeDate);
  const span = Math.max(days, ...result.reviews.map((r) => r.doneDay), 1);
  const quiet = reviewers.filter((r) => !result.reviews.some((v) => v.id === r.id));
  return (
    <div className="page">
      <h2>Who must sign again for this package</h2>
      <p className="lead">{desk.issued.length ? `Compared with revision ${desk.project.revision}, as if everybody had signed it. Answers that revision still waits for are in its record under Issued.` : `Compared with revision ${desk.project.revision}, which everybody signed.`} Only those whose own facts change sign again. An outside review starts when the last department behind its pack has answered.</p>
      {!result.reviews.length && <p>Nobody. Tick a request on the Decide screen first.</p>}
      {result.reviews.map((v) => (
        <section className="pack" key={v.id}>
          <header>
            <h3>{v.name}</h3><span className="quiet">{v.stage === "internal" ? "Department" : "Outside review"}, because of {names(v.from)}</span>
            <b className={v.doneDay > days ? "bad" : "good"}>{v.doneDay > days ? "Late: " : "Back "}{sayDay(v.done)}</b>
          </header>
          <div className="track" aria-hidden="true"><i style={{ left: `${(v.startDay / span) * 100}%`, width: `${((v.doneDay - v.startDay) / span) * 100}%` }} className={v.doneDay > days ? "late" : ""} /><u style={{ left: `${(days / span) * 100}%` }} /></div>
          <div className="scroll"><table><thead><tr><th>What changed</th><th>As signed</th><th>Now</th></tr></thead>
            <tbody>{v.changes.map((c) => <tr key={c.label}><td>{c.label}</td><td>{c.before}</td><td>{c.after}</td></tr>)}</tbody></table></div>
        </section>
      ))}
      {quiet.length > 0 && <p><b>Signature stands:</b> {names(quiet.map((q) => q.name))}. Nothing they signed has changed.</p>}
    </div>
  );
}

export function IssuedPage({ desk, onUndo }: { desk: Desk; onUndo: () => void }) {
  const [said, setSaid] = useState("");
  if (!desk.issued.length) return <div className="page"><h2>Issued decisions</h2><p>None yet. On the Decide screen, press Issue decision when all eight checks pass.</p></div>;
  const last = desk.issued[desk.issued.length - 1];
  const copy = async (text: string) => {
    try { await navigator.clipboard.writeText(text); setSaid("Record copied."); } catch { setSaid("The browser did not allow it. Select the text and copy it."); }
  };
  return (
    <div className="page">
      <h2>Issued decisions</h2>
      <p className="lead">The open requests and the plan have moved on to the new revision. Taking the last decision back restores the desk as it was before, without later edits.</p>
      <p role="status" className="good">{said}</p>
      {[...desk.issued].reverse().map((d) => (
        <section className="pack" key={d.revision}>
          <header><h3>Revision {d.revision}</h3>
            <button onClick={() => copy(d.text)}>Copy record</button>
            <a className="btn" download={`decision-rev-${d.revision}.txt`} href={`data:text/plain;charset=utf-8,${encodeURIComponent(d.text)}`}>Download record</a>
            {d === last && <button onClick={onUndo}>Take back this decision</button>}
          </header>
          <pre>{d.text}</pre>
        </section>
      ))}
    </div>
  );
}

const FIELDS: { title: string; fields: [keyof typeof LIMITS, string, string, string?][] }[] = [
  { title: "Venue brief", fields: [
    ["seatsOnSale", "Seats on sale, Main Games", ""], ["paraSeatsOnSale", "Seats on sale, Para Games", ""],
    ["paraWheelchairPct", "Wheelchair share, Para Games", "%"], ["contingency", "Contingency left", "$"], ["drawingDays", "Days to redraw", "working days"]] },
  { title: "Rule numbers", fields: [
    ["laneClear", "Fire lane, clear width", "ft", "Fire Code 503.2.1. Local fire departments often ask for more."],
    ["tentGap", "Tent separation", "ft", "Fire Code 3103.7.2, before that 3103.8.2. The desk also counts stands and cabins as buildings."],
    ["tentGroupMax", "Tents that may stand close, together", "sq ft", "Same section, exception. Never for a kitchen tent."],
    ["gateInchPerPerson", "Gate width per person", "inches", "Building Code 1005.3.2. Half must remain if one gate is lost: 1005.5."],
    ["approachDepth", "Free ground inside a gate", "ft", "A house rule, not a code number."]] },
  { title: "Money", fields: [["moveFee", "Redraw fee for each moved item", "$"], ["creditPct", "Credit for work taken out", "%"]] },
];
const RATE: Record<(typeof RATE_KEYS)[number], string> = {
  stand: "Stand, a seat", wheelchair: "Accessible deck, a space", camera: "Camera platform, a sq ft", tent: "Tent, a sq ft", structure: "Cabin, a sq ft",
  vehicle: "Truck ground, a sq ft", generator: "Generator set, each", gate: "Gate, a foot",
};

export function BriefPage({ desk, update }: { desk: Desk; update: (f: (d: Desk) => Desk) => void }) {
  const { brief, reviewers } = desk.project;
  const set = (change: Partial<Brief>) => update((d) => ({ ...d, project: { ...d.project, brief: { ...d.project.brief, ...change } } }));
  return (
    <div className="page">
      <h2>Brief and rules</h2>
      <p className="lead">The numbers behind the advice. Change one, press Enter, and the advice on the Decide screen is worked out again. The code sections are from the 2025 California codes. Confirm them with the authority before you rely on them.</p>
      <div className="cols">
        {FIELDS.map((g) => <section key={g.title}><h3>{g.title}</h3>
          {g.title === "Venue brief" && <><DateField label="Status date" value={brief.statusDate} onSave={(statusDate) => set({ statusDate })} /><DateField label="Design freeze" value={brief.freezeDate} onSave={(freezeDate) => set({ freezeDate })} /></>}
          {g.fields.map(([k, label, unit, note]) => <NumberField key={k} label={label} unit={unit} note={note} value={brief[k]} min={LIMITS[k][0]} max={LIMITS[k][1]} onSave={(v) => set({ [k]: v })} />)}
        </section>)}
        <section><h3>Rates</h3>{RATE_KEYS.map((k) => <NumberField key={k} label={RATE[k]} unit="$" value={brief.rates[k]} min={0} max={1e7} onSave={(v) => set({ rates: { ...brief.rates, [k]: v } })} />)}</section>
        <section><h3>Review time, working days</h3>{reviewers.map((r) => <NumberField key={r.id} label={r.name} unit={r.stage === "outside" ? "outside" : ""} value={r.days} min={0} max={90}
          onSave={(days) => update((d) => ({ ...d, project: { ...d.project, reviewers: d.project.reviewers.map((x) => (x.id === r.id ? { ...x, days } : x)) } }))} />)}</section>
        <section><h3>How the rest is worked out</h3>
          <ul className="notes">
            <li>People on site: every installed seat, two for each wheelchair space, and floor area by use. One person per {AREA_PER_PERSON.hospitality} sq ft in hospitality, {AREA_PER_PERSON.standing} standing, {AREA_PER_PERSON.office} in offices, {AREA_PER_PERSON.kitchen} in kitchens, {AREA_PER_PERSON.storage} in storage. Building Code table 1004.5.</li>
            <li>Above 1,000 people the site needs four gates, above 500 three. Table 1006.3.3.</li>
            <li>Wheelchair spaces: table 11B-221.2.1.1, which asks for more than the federal table. The larger of that and the Para Games share counts.</li>
            <li>A seat has a full view when three points along the middle of the field are clear of anything between. Rows are 2.75 ft deep and rise 1.25 ft. Seats take 1.9 ft of row, aisles included.</li>
            <li>A fire truck is 40 ft long and cannot side-step, so obstructions within 40 ft of each other count as one.</li>
          </ul></section>
      </div>
    </div>
  );
}

export function OwnPage({ desk, onLoad }: { desk: Desk; onLoad: (d: Desk) => void }) {
  const p = desk.project;
  const [plan, setPlan] = useState(() => planTable(p.plan));
  const [reqs, setReqs] = useState(() => requestTable(p.requests));
  const [venue, setVenue] = useState(p.venue);
  const [size, setSize] = useState({ siteW: p.brief.siteW, siteD: p.brief.siteD });
  const [errors, setErrors] = useState<string[]>([]);
  const load = () => {
    const a = parsePlan(plan);
    const wrong = a.errors.map((e) => `Plan. ${e}`);
    const none = reqs.trim() === "" || reqs.trim().split("\n").length === 1;
    const b = a.errors.length ? null : none ? { value: [], errors: [] } : parseRequests(reqs, a.value);
    b?.errors.forEach((e) => wrong.push(`Requests. ${e}`));
    if (b && b.value.length > MAX_OPEN) wrong.push(`Requests. There are ${b.value.length}. The desk weighs up to ${MAX_OPEN} at once.`);
    setErrors(wrong);
    if (!wrong.length && b) onLoad(freshDesk({ ...p, venue: venue.trim().slice(0, 80) || "Unnamed venue", revision: 1, plan: a.value, requests: b.value, brief: { ...p.brief, ...size } }));
  };
  return (
    <div className="page">
      <h2>Your own venue</h2>
      <p className="lead">Both boxes hold what is on the desk now. Copy them into a spreadsheet, change them, and paste them back. Sizes are in feet, X runs east and Y runs south from the north-west corner. Nothing leaves this browser.</p>
      <div className="nums wide">
        <div className="field"><label htmlFor="vn">Venue name</label><input id="vn" value={venue} maxLength={80} onChange={(e) => setVenue(e.target.value)} /></div>
        <NumberField label="Site width" unit="ft" value={size.siteW} min={50} max={5000} onSave={(siteW) => setSize({ ...size, siteW })} />
        <NumberField label="Site depth" unit="ft" value={size.siteD} min={50} max={5000} onSave={(siteD) => setSize({ ...size, siteD })} />
      </div>
      <label className="area" htmlFor="tp">Overlay plan</label>
      <textarea id="tp" value={plan} spellCheck={false} rows={12} wrap="off" onChange={(e) => setPlan(e.target.value)} />
      <p className="quiet">Kinds: field, stand, wheelchair, camera, tent, structure, vehicle, generator, building, lane, gate. Uses: hospitality, standing, office, kitchen, storage.</p>
      <label className="area" htmlFor="tr">Change requests</label>
      <textarea id="tr" value={reqs} spellCheck={false} rows={11} wrap="off" onChange={(e) => setReqs(e.target.value)} />
      <p className="quiet">Actions: add, change, remove. For a change, leave a cell empty when it stays the same. Several rows with one request number belong together.</p>
      <button className="primary" onClick={load}>Check and load</button>
      {errors.length > 0 && <div className="errors" role="alert"><b>Not loaded. {errors.length} to fix:</b><ul>{errors.slice(0, 20).map((e) => <li key={e}>{e}</li>)}</ul></div>}
    </div>
  );
}
