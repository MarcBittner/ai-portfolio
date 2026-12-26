import { useEffect, useRef, useState } from "react";
import { call } from "./api";
import type { Replay, Settings, State } from "./types";
import { conclusion, PARTS, paysFrom, pct, usd } from "./view";

const START: Settings = { broken_per_100: 8, tight_pct: 25, loose_pct: 15, misread_pct: 5, no_truck_pct: 20, ask_room_pct: 10, ladder_step: 50, upkeep: 3 };
const FIELDS: [keyof Settings, string, number, number][] = [
  ["broken_per_100", "Broken days in 100", 0, 100], ["tight_pct", "Tight day: rates rise by, %", 0, 60], ["loose_pct", "Loose day: rates fall by, %", 0, 40],
  ["misread_pct", "Replies misread, %", 0, 100], ["no_truck_pct", "Carriers without a truck, %", 0, 80], ["ask_room_pct", "Room in a carrier's ask, %", 1, 60],
  ["ladder_step", "Step of the rate ladder, $", 5, 500], ["upkeep", "Upkeep of one part, $ a load", 0, 500],
];
const DAYS = ["Ordinary day", "Tight day", "Loose day"];
const MARKS: Record<string, string> = { "Keep it": "✓", "Drop it": "✕", "No proof": "?" };

export function Worth({ state }: { state: State }) {
  const [form, setForm] = useState<Record<string, string>>(Object.fromEntries(Object.entries(START).map(([k, v]) => [k, String(v)])));
  const [ran, setRan] = useState<Settings>(START);
  const [got, setGot] = useState<Replay | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const turn = useRef(0);

  const run = async (settings: Settings) => {
    const mine = ++turn.current;
    setBusy(true);
    setError(null);
    try {
      const r = await call<Replay>("/api/replay", { state: { ...state, replies: [] }, settings });
      if (mine === turn.current) { setGot(r); setRan(settings); }
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  };
  useEffect(() => { void run(START); return () => { turn.current++; }; }, []);

  return (
    <>
      <h1>Which parts of this desk earn their place, and which should go?</h1>
      <p className="lead">For whoever owns the software. 300 invented loads on each kind of day are covered with each part, then again without it. The difference is what the part is worth.</p>
      {got && <p className="verdict" role="status">{conclusion(got.parts)} This is for {ran.broken_per_100} broken days in 100, half of them tight.</p>}
      {error && <p className="error" role="alert">{error}</p>}
      <section>
        <h2>Change the market</h2>
        <form onSubmit={(e) => { e.preventDefault(); void run(Object.fromEntries(FIELDS.map(([k]) => [k, Number(form[k])])) as unknown as Settings); }}>
          <div className="row">{FIELDS.map(([k, n, min, max]) => <label key={k}>{n}<input type="number" required step="1" min={min} max={max} value={form[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })} /></label>)}</div>
          <button className="main" disabled={busy}>{busy ? "Replaying the loads…" : "Replay the loads"}</button>
        </form>
      </section>
      {!got && busy && <p className="wait">Replaying the loads. This takes some seconds.</p>}
      {got && <div className={busy ? "old" : ""}>
        <section>
          <h2>Dollars saved per load by each part</h2>
          <div className="scroll"><table className="parts">
            <thead><tr><th>Part</th><th>Without it</th>{DAYS.map((d) => <th key={d}>{d}</th>)}<th>Your mix</th><th>Pays for its upkeep</th><th>Verdict</th></tr></thead>
            <tbody>{got.parts.map((p) => <tr key={p.key}>
              <td><strong>{PARTS[p.key].name}</strong><br /><span className="small">{PARTS[p.key].by}</span></td>
              <td><span className="cardonly">Without it: </span>{PARTS[p.key].without}</td>
              {[...p.by_day, p.blend].map((g, i) => <td key={i} className="num"><span className="cardonly">{[...DAYS, "Your mix"][i]}</span>{usd(g.gain)}<br /><span className="small">± {usd(1.96 * g.error)}</span></td>)}
              <td><span className="cardonly">Pays for its upkeep: </span>{paysFrom(p.pays_from)}</td>
              <td><span className={`tag ${p.verdict === "Keep it" ? "good" : p.verdict === "Drop it" ? "bad" : "warn"}`}>{MARKS[p.verdict]} {p.verdict}</span></td>
            </tr>)}</tbody></table></div>
          <p className="small">± is the 95% range for the average. “Keep it” means the whole range is above the upkeep, {usd(ran.upkeep)} a load for one part and {usd(ran.upkeep * 3)} for the whole desk. “Drop it” means the whole range is below. Otherwise there is no proof.</p>
        </section>
        <section>
          <h2>Average cost of a load, and loads covered in time</h2>
          <div className="scroll"><table><thead><tr><th>How the load was covered</th>{DAYS.map((d) => <th key={d}>{d}</th>)}</tr></thead>
            <tbody>{got.results[0].map((r, i) => <tr key={r.name}><td>{r.name}</td>{got.results.map((day, d) => <td key={d} className="num">{usd(day[i].cost)}<br /><span className="small">{pct(day[i].covered)} covered</span></td>)}</tr>)}</tbody></table></div>
          <p className="small">A load that nobody takes costs {usd(state.load.miss_cost)}. Each load gets up to {got.calls} calls.</p>
        </section>
        <section>
          <h2>When the desk gave a chance, how often did it come true?</h2>
          <div className="scroll"><table><thead><tr><th>Chance the desk gave for a yes</th>{DAYS.map((d) => <th key={d}>{d}</th>)}</tr></thead>
            <tbody>{got.honesty[0].map((b, i) => <tr key={b.said}><td>{b.said}</td>{got.honesty.map((day, d) => <td key={d} className="num">{day[i].came_true === null ? "not said" : pct(day[i].came_true!)}<br /><span className="small">{day[i].calls} offers</span></td>)}</tr>)}</tbody></table></div>
          <p className="small">A share inside its band means the number can be believed. The desk starts from the lane's history. So when rates have risen its chances are too hopeful at first, and when they have fallen too gloomy.</p>
        </section>
        <section>
          <h2>What this replay cannot tell you</h2>
          <p>The carriers here follow the same kind of curve the desk assumes, so the desk has it easy. To break that, raise <em>Room in a carrier's ask</em>: the desk keeps assuming 10%. Real worth needs a replay on your own past offers.</p>
        </section>
      </div>}
    </>
  );
}
