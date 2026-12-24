import { useEffect, useState } from "react";
import { call, type Limits, type Understood } from "./api";
import { withRequest } from "./view";

function Num({ label, value, min, max, unit, optional, set }: {
  label: string; value: number | null; min: number; max: number; unit: string; optional?: boolean; set: (x: number | null) => void;
}) {
  const [text, setText] = useState(value === null ? "" : String(value));
  useEffect(() => setText(value === null ? "" : String(value)), [value]);
  const ok = (t: string) => (t.trim() === "" ? !!optional : Number(t) >= min && Number(t) <= max);
  return <label>{label}<span><input type="number" inputMode="decimal" min={min} max={max} value={text} aria-invalid={!ok(text)}
    onChange={(e) => { setText(e.target.value); if (ok(e.target.value)) set(e.target.value.trim() === "" ? null : Number(e.target.value)); }} /> {unit}</span>
    {!ok(text) && <small className="error">{min} to {max}</small>}</label>;
}

export function Request({ text, setText, limits, setLimits, busy, stale, setError, shop }: {
  text: string; setText: (t: string) => void; limits: Limits; setLimits: (l: Limits) => void; busy: boolean; stale: boolean;
  setError: (t: string) => void; shop: (l: Limits) => void;
}) {
  const set = (x: Partial<Limits>) => setLimits({ ...limits, ...x });
  const [done, setRead] = useState(false);
  const read = async () => {
    setError(""); setRead(false);
    try { const l = withRequest(limits, await call<Understood>("request", { text, today: limits.today })); setLimits(l); setRead(true); }
    catch (e) { setError((e as Error).message); }
  };
  const tick = (key: "waterproof" | "no_down" | "returns", label: string) =>
    <label className="tick"><input type="checkbox" checked={limits[key]} onChange={(e) => set({ [key]: e.target.checked })} />{label}</label>;
  return (
    <section className="panel"><h2>1. What the customer asked for</h2>
      <textarea aria-label="Request" rows={3} maxLength={1000} value={text} onChange={(e) => setText(e.target.value)} />
      <div className="row"><button onClick={read} disabled={busy}>Read the request</button><span className="note">{done ? "Fields filled. Check them, then let the agent shop." : "It fills the fields below. The fields count, not the sentence."}</span></div>
      <div className="row fields">
        <Num label="Height" value={limits.height} min={50} max={230} unit="cm" set={(x) => set({ height: x! })} />
        <Num label="Weight" value={limits.weight} min={2} max={200} unit="kg" optional set={(weight) => set({ weight })} />
        <label>Colour<select value={limits.colour ?? ""} onChange={(e) => set({ colour: e.target.value || null })}><option value="">Any</option>
          {["black", "white", "red", "blue", "navy", "green", "yellow", "pink", "grey", "purple", "orange", "beige"].map((c) => <option key={c}>{c}</option>)}</select></label>
        <Num label="Most, with everything" value={limits.most} min={1} max={10000} unit="$" set={(x) => set({ most: x! })} />
        <label>Here by<input type="date" value={limits.by ?? ""} onChange={(e) => set({ by: e.target.value || null })} /></label>
        {tick("waterproof", "Waterproof")}{tick("no_down", "No down")}{tick("returns", "Can go back")}
      </div>
      <details><summary>Numbers this check assumes</summary><div className="row fields">
        <label>Today<input type="date" required value={limits.today} onChange={(e) => e.target.value && set({ today: e.target.value })} /></label>
        <Num label="Yuan for one dollar" value={limits.rate} min={1} max={100} unit="¥" set={(x) => set({ rate: x! })} />
        <Num label="Duty when the seller does not include it" value={limits.duty} min={0} max={200} unit="%" set={(x) => set({ duty: x! })} /></div>
        <p className="note">Sample values, not today's rates. Real duty depends on the product.</p></details>
      <div className="row"><button className="main" onClick={() => shop(limits)} disabled={busy}>{busy ? "Shopping…" : "Let the agent shop"}</button>
        {stale && !busy && <span className="stale">You changed a condition. The results below are for the old ones.</span>}</div>
    </section>
  );
}
