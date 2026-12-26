import { useState } from "react";
import { save } from "./App";
import { CLOSE, DAYS, OPEN, at, span, when } from "./engine";
import type { Door, Visit, World } from "./engine";
import { HOURS, LIMITS, parseWorld } from "./io";

const DAY = Array.from({ length: DAYS }, (_, d) => d), START = Array.from({ length: CLOSE - OPEN }, (_, h) => OPEN + h);
const words = (t: string) => t.split(",").map((x) => x.trim()).filter(Boolean).slice(0, 8);

export default function Editors({ w, change }: { w: World; change: (w: World, what: string, choose?: string) => void }) {
  const [error, setError] = useState(""), [file, setFile] = useState(""), [fileNote, setFileNote] = useState("");
  const [name, setName] = useState(""), [who, setWho] = useState<string[]>([]), [fresh, setFresh] = useState(""), [from, setFrom] = useState(String(at(3, 10))), [length, setLength] = useState("2");
  const [entrance, setEntrance] = useState((w.rooms.find((r) => r.zone === "public") ?? w.rooms[0]).id), [dest, setDest] = useState(w.rooms[w.rooms.length - 1].id), [escort, setEscort] = useState("");
  const place = (id: string) => (w.rooms.some((r) => r.id === id) ? id : (w.rooms.find((r) => r.zone === "public") ?? w.rooms[0]).id);
  const person = (id: string, more: object, what: string) => change({ ...w, people: w.people.map((p) => (p.id === id ? { ...p, ...more } : p)) }, what);
  const door = (d: Door, value: string) => {
    const [before, live] = value.split("|"), liveFrom = live === "never" ? null : Number(live);
    change({ ...w, doors: w.doors.map((x) => (x.id === d.id ? { ...x, before: before as Door["before"], liveFrom } : x)) }, `Door ${d.id}: ${doorText(before, liveFrom)}.`);
  };
  const doorText = (before: string, live: number | null) => (live === 0 ? "reader works all week" : `${before === "open" ? "unlocked, no reader" : "shut by the builders"} ${live === null ? "all week" : `until ${when(live)}`}`);
  const options = [["open", 0], ...["open", "shut"].flatMap((b) => [...DAY.slice(1).map((d) => [b, at(d, OPEN)]), [b, null]])] as [string, number | null][];
  const addPerson = () => {
    const n = fresh.trim();
    if (!n) return setError("Enter the visitor's name first.");
    if (w.people.length >= LIMITS.people) return setError(`The page takes up to ${LIMITS.people} people.`);
    const id = `p${Date.now()}`;
    change({ ...w, people: [...w.people, { id, name: n, us: false, checked: false, countries: [] }] }, `${n} is on the list, status not checked.`);
    setWho([...who, id]); setFresh(""); setError("");
  };
  const add = () => {
    const f = Number(from), t = f + Number(length), here = who.filter((id) => w.people.some((p) => p.id === id));
    if (!name.trim()) return setError("Give the visit a name.");
    if (!here.length) return setError("Tick at least one visitor.");
    if (f % 24 + Number(length) > CLOSE) return setError(`The visit must end by ${CLOSE}:00 on the same day.`);
    if (w.visits.length >= LIMITS.visits) return setError(`The page takes up to ${LIMITS.visits} visits.`);
    const v: Visit = { id: `v${Date.now()}`, name: name.trim(), who: here, entrance: place(entrance), dest: place(dest), from: f, to: t, escort: w.people.some((p) => p.id === escort) ? escort : null, avoid: [] };
    change({ ...w, visits: [...w.visits, v] }, `${v.name} is in the plan, ${span(f, t)}.`, v.id);
    setName(""); setWho([]); setError("");
    window.scrollTo({ top: 0, behavior: "smooth" });
  };
  const load = (text: string) => { try { const next = parseWorld(text); change(next, "Your plan is loaded.", next.visits[0]?.id ?? next.items[0]?.id); setFileNote(""); setFile(""); window.scrollTo({ top: 0, behavior: "smooth" }); } catch (e) { setFileNote((e as Error).message); } };
  return (
    <section>
      <h2>Change the plan</h2>
      <details><summary>Add a visit</summary>
        <div className="fields"><label>Name of the visit<input maxLength={80} value={name} onChange={(e) => setName(e.target.value)} /></label>
          <label>Starts<select value={from} onChange={(e) => setFrom(e.target.value)}>{HOURS.filter((h) => h % 24 < CLOSE).map((h) => <option key={h} value={h}>{when(h)}</option>)}</select></label>
          <label>Hours<select value={length} onChange={(e) => setLength(e.target.value)}>{START.map((_, n) => <option key={n} value={n + 1}>{n + 1}</option>)}</select></label>
          <label>Comes in by<select value={place(entrance)} onChange={(e) => setEntrance(e.target.value)}>{w.rooms.filter((r) => r.zone === "public" || r.id === place(entrance)).map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}</select></label>
          <label>Goes to<select value={place(dest)} onChange={(e) => setDest(e.target.value)}>{w.rooms.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}</select></label>
          <label>Escort<select value={escort} onChange={(e) => setEscort(e.target.value)}><option value="">No escort</option>{w.people.filter((p) => p.us && p.checked).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label></div>
        <p>Visitors</p><div className="ticks">{w.people.map((p) => <label key={p.id} className="check"><input type="checkbox" checked={who.includes(p.id)} onChange={(e) => setWho(e.target.checked ? [...who, p.id] : who.filter((x) => x !== p.id))} />{p.name}</label>)}</div>
        <div className="btns"><input className="short" aria-label="Name of a new visitor" placeholder="New visitor" maxLength={60} value={fresh} onChange={(e) => setFresh(e.target.value)} /><button onClick={addPerson}>Add this person</button></div>
        <button className="main" onClick={add}>Check this visit</button>{error && <p className="error" role="alert">{error}</p>}
      </details>
      <details><summary>People and citizenships</summary>
        <p className="small">Ask each visitor the same questions. For permanent residents and protected persons tick "U.S. person". Give each citizenship ever held, oldest first, and permanent residence held now.</p>
        <div className="scroll"><table><thead><tr><th>Name</th><th>Status checked</th><th>U.S. person</th><th>Countries, with commas</th></tr></thead><tbody>{w.people.map((p) => <tr key={p.id}><td data-l="Name">{p.name}</td>
          <td data-l="Status checked"><input type="checkbox" aria-label={`${p.name}, status checked`} checked={p.checked} onChange={(e) => person(p.id, { checked: e.target.checked }, `${p.name}: status ${e.target.checked ? "checked" : "not checked"}.`)} /></td>
          <td data-l="U.S. person"><input type="checkbox" aria-label={`${p.name}, U.S. person`} checked={p.us} onChange={(e) => person(p.id, { us: e.target.checked }, `${p.name}: ${e.target.checked ? "U.S. person" : "foreign person"}.`)} /></td>
          <td data-l="Countries, with commas"><input aria-label={`${p.name}, countries`} key={p.countries.join()} defaultValue={p.countries.join(", ")} maxLength={200} onBlur={(e) => { const c = words(e.target.value).map((x) => x.slice(0, 60)); if (c.join() !== p.countries.join()) person(p.id, { countries: c }, `${p.name}: ${c.join(", ") || "no country"}.`); }} /></td></tr>)}</tbody></table></div>
      </details>
      <details><summary>Doors and readers</summary>
        <div className="scroll"><table><thead><tr><th>Door</th><th>Between</th><th>State</th></tr></thead><tbody>{w.doors.map((d) => { const key = `${d.before}|${d.liveFrom ?? "never"}`, known = options.some(([b, l]) => (l === 0 ? d.liveFrom === 0 : `${b}|${l ?? "never"}` === key)); return <tr key={d.id}><td data-l="Door">{d.id}</td><td data-l="Between">{[d.a, d.b].map((id) => w.rooms.find((r) => r.id === id)!.name).join(" and ")}</td>
          <td data-l="State"><select aria-label={`State of door ${d.id}`} value={d.liveFrom === 0 ? "open|0" : key} onChange={(e) => door(d, e.target.value)}>{!known && <option value={key}>{doorText(d.before, d.liveFrom)}</option>}{options.map(([b, l]) => <option key={`${b}${l}`} value={`${b}|${l ?? "never"}`}>{doorText(b, l)}</option>)}</select></td></tr>; })}</tbody></table></div>
      </details>
      <details><summary>Licences and hardware</summary>
        <div className="scroll"><table><thead><tr><th>Licence</th><th>Covers</th><th>Countries, with commas</th></tr></thead><tbody>{w.licences.map((l) => <tr key={l.id}><td data-l="Licence">{l.id}</td><td data-l="Covers">{l.law} {l.category}</td><td data-l="Countries, with commas"><input aria-label={`${l.id}, countries`} key={l.countries.join()} defaultValue={l.countries.join(", ")} maxLength={600} onBlur={(e) => { const c = e.target.value.split(",").map((x) => x.trim().slice(0, 60)).filter(Boolean).slice(0, 60); if (c.join() !== l.countries.join()) change({ ...w, licences: w.licences.map((x) => (x.id === l.id ? { ...x, countries: c } : x)) }, `${l.id} names ${c.join(", ") || "no country"}.`); }} /></td></tr>)}</tbody></table></div>
        <div className="scroll"><table><thead><tr><th>Hardware</th><th>Law and category</th><th>In the building</th><th>Room</th></tr></thead><tbody>{w.items.map((i) => <tr key={i.id}><td data-l="Hardware">{i.name}</td><td data-l="Law and category">{i.law} {i.category}</td><td data-l="In the building">{span(i.from, i.to)}</td><td data-l="Room"><select aria-label={`Room of ${i.name}`} value={i.room} onChange={(e) => change({ ...w, items: w.items.map((x) => (x.id === i.id ? { ...x, room: e.target.value } : x)) }, `${i.name} goes to ${w.rooms.find((r) => r.id === e.target.value)!.name}.`)}>{w.rooms.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}</select></td></tr>)}</tbody></table></div>
        <p className="small">Policy of denial: {w.denied.join(", ") || "no country listed"}. Keep the list current with counsel. New licences, hardware and denied countries go in through the plan file.</p>
      </details>
      <details><summary>Use your own building</summary>
        <p>Download the plan file, change the rooms, doors, people and hardware in a text editor, and open it here. Hours count from Monday 00:00, so Thursday 10:00 is 82. An opening without a door leaf goes in as glass too, because people see through it.</p>
        <div className="btns"><button onClick={() => save("plan.json", JSON.stringify(w, null, 1))}>Download the plan file</button><label className="file">Open a plan file<input type="file" accept=".json,application/json" onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (!f) return; if (f.size > 500_000) return setFileNote("The file is larger than 500 KB."); f.text().then(load, () => setFileNote("The file could not be read.")); }} /></label></div>
        <label>Or paste it<textarea rows={5} spellCheck={false} value={file} onChange={(e) => setFile(e.target.value)} /></label><button onClick={() => load(file)}>Load this plan</button>{fileNote && <p className="error" role="alert">{fileNote}</p>}
      </details>
    </section>
  );
}
