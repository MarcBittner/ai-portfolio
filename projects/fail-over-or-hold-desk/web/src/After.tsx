import { useState } from "react";
import read from "./api";
import { NumberField } from "./Fields";
import type { Assessment, Reading, Scenario } from "./types";
import { clock, num } from "./view";

const VERDICT: Record<string, string> = {
  continue: "Keep going", return_waiting: "Send the waiting users back", back_out: "Back out completely", wait: "Too early to judge",
};

export default function After({ s, a, replan }: { s: Scenario; a: Assessment; replan: (next: Scenario, text: string) => void }) {
  const going = a.services.filter((x) => x.moved);
  const [id, setId] = useState(going[0]?.id ?? "");
  const [minutes, setMinutes] = useState(10);
  const [connected, setConnected] = useState(480);
  const [failing, setFailing] = useState(0);
  const [r, setR] = useState<Reading | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const x = going.find((k) => k.id === id) ?? going[0];
  if (!x) return <section><h2>Nothing is moving</h2><p>The plan holds every service at {s.east_name}, so there is no cutover to judge.</p></section>;

  const reset = <T,>(set: (v: T) => void) => (v: T) => { set(v); setR(null); setError(""); };
  async function judge() {
    setBusy(true);
    setError("");
    try {
      setR(await read<Reading>("/api/reading", { scenario: s, service: x.id, minutes, connected, failing_pct: failing }));
    } catch (e) {
      setR(null);
      setError((e as Error).message);
    }
    setBusy(false);
  }
  return (
    <section>
      <h2>The cutover is done. Go on, or back out?</h2>
      <p className="lead">Enter what the session table at {s.west_name} shows. The plan moves {num(x.moved)} users of {x.label} at {clock(s.now, x.cutover)}.</p>
      <div className="row">
        <label className="field"><span>Service</span>
          <select value={x.id} onChange={(e) => reset(setId)(e.target.value)}>{going.map((k) => <option key={k.id} value={k.id}>{k.label}</option>)}</select></label>
        <NumberField label="Minutes since the cutover" value={minutes} min={1} max={2880} onChange={(n) => reset(setMinutes)(n!)} />
        <NumberField label={`Users connected at ${s.west_name}`} value={connected} min={0} max={5000000} onChange={(n) => reset(setConnected)(n!)} />
        <NumberField label="Of those, failing" unit="%" value={failing} min={0} max={100} decimals onChange={(n) => reset(setFailing)(n!)} />
        <button className="main" disabled={busy} onClick={judge}>Judge the cutover</button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {r && (
        <div role="status" className="verdict">
          <h3>{VERDICT[r.verdict]}</h3>
          <p>{r.reason}</p>
          {r.options.length > 0 && <div className="scroll"><table className="stack">
            <thead><tr><th>Option</th><th className="n">User-minutes lost from here</th><th>What it means</th></tr></thead>
            <tbody>{r.options.map((o) => (
              <tr key={o.id} className={o.id === r.verdict ? "ours" : ""}><td>{o.label}</td><td className="n" data-label="User-minutes lost from here">{o.lost === null ? "nobody gets in" : num(o.lost)}</td><td className="why">{o.how}</td></tr>
            ))}</tbody></table></div>}
          {r.next && <>
            <button className="main" onClick={() => replan(r.next!, `Planned again from ${clock(r.next!.now, 0)} with the measured sign-in rate for ${x.label}.`)}>Do this and plan again</button>
            <p><small>Moves the clock to {clock(r.next.now, 0)}, uses the measured sign-in rate for {x.label}, and takes other steps due by then as done to plan.</small></p>
          </>}
          {!r.next && r.verdict !== "wait" && <p>The repair is due by now, so there is nothing left to plan.</p>}
        </div>
      )}
    </section>
  );
}
