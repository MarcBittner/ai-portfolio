import { useState } from "react";
import { day, toIso } from "./dates";
import { KIND_NAME, KINDS } from "./types";
import type { Program, Rules, Venue } from "./types";
import { COLUMNS, fromCsv, toCsv } from "./tables";
import type { Table } from "./tables";

type Edit = (change: (p: Program) => void) => void;

const MAX_MONEY = 999_999_999;

function DateBox({ value, label, set }: { value: number; label: string; set: (d: number) => void }) {
  return <input type="date" aria-label={label} value={toIso(value)} min="2020-01-01" max="2040-12-31" onChange={(e) => {
    const d = day(e.target.value);
    if (d >= day("2020-01-01") && d <= day("2040-12-31")) set(d);
  }} />;
}

export function NumberBox({ value, label, max, min = 0, set }: { value: number; label: string; max: number; min?: number; set: (n: number) => void }) {
  const [text, setText] = useState<string | null>(null);
  return <input inputMode="numeric" className="num" aria-label={label} value={text ?? value.toLocaleString("en-US")}
    onBlur={() => setText(null)}
    onChange={(e) => {
      // The commas stay while typing: rewriting the text on focus would lose a selection made with Tab.
      const t = e.target.value.replace(/\D/g, "").slice(0, 9);
      setText(t.length < 9 ? e.target.value.replace(/[^\d,]/g, "") : t);
      if (t !== "") set(Math.max(min, Math.min(max, +t)));
    }} />;
}

const RULE_NAMES: [keyof Rules, string, number][] = [
  ["commissionDays", "Integration and commissioning, days", 60], ["shiftSaves", "Days saved by night commissioning", 60],
  ["shiftCost", "Night commissioning, $", MAX_MONEY], ["seaDays", "Sea freight, days", 120], ["airDays", "Air freight, days", 120],
  ["moveDays", "Moving a kit to another room, days", 60], ["moveCost", "Moving a kit, $", MAX_MONEY],
  ["travelDays", "Crew travel between rooms, days", 30], ["rebookCost", "Changing a room's crew, $", MAX_MONEY],
  ["impactLead", "Building work after the Facility Impact drawing, days", 200],
  ["singleLineLead", "Electrical work after the single line, days", 200], ["networkLead", "Cabling after the network topology, days", 200],
];

export function Facts({ p, edit }: { p: Program; edit: Edit }) {
  const dates: [keyof Venue & ("target" | "room" | "impact" | "singleLine" | "network" | "manuals"), string][] = [
    ["target", "Opens for"], ["room", "Room handed over"], ["impact", "Facility Impact issued"], ["singleLine", "Single line issued"],
    ["network", "Network topology issued"], ["manuals", "O&M manuals issued"]];
  return (
    <>
      <h3>Rooms</h3>
      <div className="scroll"><table>
        <thead><tr><th>Room</th>{dates.map(([, t]) => <th key={t}>{t}</th>)}<th>Cost of missing it, $</th><th>Each day late, $</th></tr></thead>
        <tbody>{p.venues.map((v, i) => (
          <tr key={v.id}><th>{v.name}</th>
            {dates.map(([k, t]) => <td key={k}><DateBox label={`${v.name}: ${t}`} value={v[k]} set={(d) => edit((q) => { q.venues[i][k] = d; })} /></td>)}
            <td><NumberBox label={`${v.name}: cost of missing`} value={v.missLoss} max={MAX_MONEY} set={(n) => edit((q) => { q.venues[i].missLoss = n; })} /></td>
            <td><NumberBox label={`${v.name}: cost per day`} value={v.dayLoss} max={MAX_MONEY} set={(n) => edit((q) => { q.venues[i].dayLoss = n; })} /></td>
          </tr>))}</tbody>
      </table></div>
      <h3>Kits</h3>
      <div className="scroll"><table>
        <thead><tr><th>Kit</th><th>Type</th><th>Built for</th><th>Goes to</th><th>Where it is</th><th>Date</th></tr></thead>
        <tbody>{p.kits.map((k, i) => (
          <tr key={k.id}><th>{k.id}</th><td>{KIND_NAME[k.kind]}</td>
            <td>{k.power}{k.size ? `, ${k.size}${k.kind === "projection" ? " m screen" : " seats"}` : ""}</td><td>{k.venue || "spare"}</td>
            <td>{k.state === "factory" ? `At the factory, then by ${k.air ? "air" : "sea"}` : k.state === "moving" ? "On its way" : "In stock"}</td>
            <td><DateBox label={`${k.id}: date`} value={k.date} set={(d) => edit((q) => { q.kits[i].date = d; })} />
              <small> {k.state === "factory" ? "passes its test" : "can be on site"}</small></td>
          </tr>))}</tbody>
      </table></div>
      <h3>Crews</h3>
      <div className="scroll"><table>
        <thead><tr><th>Crew</th><th>Free from</th><th>Cost to bring in, $</th></tr></thead>
        <tbody>{p.crews.map((c, i) => (
          <tr key={c.id}><th>{c.id}</th>
            <td><DateBox label={`${c.id}: free from`} value={c.free} set={(d) => edit((q) => { q.crews[i].free = d; })} /></td>
            <td><NumberBox label={`${c.id}: cost`} value={c.fee} max={MAX_MONEY} set={(n) => edit((q) => { q.crews[i].fee = n; })} /></td></tr>))}</tbody>
      </table></div>
      <h3>Working times and prices</h3>
      <div className="grid">
        <label>Planning date<DateBox label="Planning date" value={p.today} set={(d) => edit((q) => { q.today = d; })} /></label>
        {KINDS.map((k) => <label key={k}>{KIND_NAME[k]} install, days<NumberBox label={`${KIND_NAME[k]} install days`} max={60} value={p.rules.stepDays[k]} set={(n) => edit((q) => { q.rules.stepDays[k] = n; })} /></label>)}
        {KINDS.map((k) => <label key={k}>{KIND_NAME[k]} by air, $<NumberBox label={`${KIND_NAME[k]} air price`} max={MAX_MONEY} value={p.rules.airCost[k]} set={(n) => edit((q) => { q.rules.airCost[k] = n; })} /></label>)}
        {RULE_NAMES.map(([k, t, max]) => (
          <label key={k}>{t}<NumberBox label={t} max={k === "shiftSaves" ? p.rules.commissionDays : max} min={k === "commissionDays" ? p.rules.shiftSaves : 0}
            value={p.rules[k] as number} set={(n) => edit((q) => { (q.rules[k] as number) = n; })} /></label>))}
      </div>
    </>
  );
}

const TABLES: Table[] = ["rooms", "kits", "crews"];

export function OwnTables({ p, load }: { p: Program; load: (p: Program) => void }) {
  const [text, setText] = useState(() => ({ rooms: toCsv(p, "rooms"), kits: toCsv(p, "kits"), crews: toCsv(p, "crews") }));
  const [tab, setTab] = useState<Table>("rooms");
  const [faults, setFaults] = useState<string[] | null>(null);
  const read = async (f: File | undefined) => {
    if (!f) return;
    if (f.size > 200_000) { setFaults([`${f.name} is larger than 200 KB`]); return; }
    const t = await f.text();
    setText((old) => ({ ...old, [tab]: t }));
    setFaults(null);
  };
  return (
    <>
      <p>Three tables, commas or tabs. Change them here, paste from a spreadsheet, or choose a file. They stay in this browser.</p>
      <div className="tabs" role="group" aria-label="Table">{TABLES.map((t) => (
        <button key={t} className={t === tab ? "on" : ""} aria-pressed={t === tab} onClick={() => setTab(t)}>{t === "rooms" ? "Rooms table" : t === "kits" ? "Kits table" : "Crews table"}</button>))}</div>
      <textarea aria-label={`${tab} as text`} spellCheck={false} rows={10} value={text[tab]} onChange={(e) => { setText({ ...text, [tab]: e.target.value }); setFaults(null); }} />
      <small>Columns: {COLUMNS[tab].join(", ")}</small>
      <div className="buttons">
        <label className="file">Choose a file for this table<input type="file" accept=".csv,.tsv,.txt" onChange={(e) => { void read(e.target.files?.[0]); e.target.value = ""; }} /></label>
        <button className="primary" onClick={() => {
          const r = fromCsv(p, text);
          setFaults(r.faults);
          if (r.program) load(r.program);
        }}>Check and load</button>
      </div>
      {faults && <div role="status" className={faults.length ? "bad" : "good"}>
        {faults.length ? <><b>Not loaded. {faults.length === 1 ? "One thing" : `${faults.length} things`} to correct:</b><ul>{faults.slice(0, 12).map((f) => <li key={f}>{f}</li>)}</ul></> : "Loaded. The timeline above shows your rooms."}
      </div>}
    </>
  );
}
