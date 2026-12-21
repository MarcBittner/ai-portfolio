import { useEffect, useState } from "react";
import { api, Field, NewSample, Sample, Summary } from "./api";

function colour(c: number): string {
  const t = Math.max(0, Math.min(1, (c - 0.5) / 4));
  return `hsl(30 ${40 + 30 * t}% ${75 - 45 * t}%)`;
}

const BLANK = { x: "0.5", y: "0.5", depth_cm: "30", organic_carbon_pct: "2.5", ph: "6.5", bulk_density: "1.3" };

export function FieldsView() {
  const [fields, setFields] = useState<Field[]>([]);
  const [fid, setFid] = useState(1);
  const [samples, setSamples] = useState<Sample[]>([]);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [form, setForm] = useState(BLANK);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  const load = (id: number) => {
    api.samples(id).then(setSamples);
    api.summary(id).then(setSummary);
    api.fields().then(setFields);
  };
  useEffect(() => load(fid), [fid]);

  const submit = async () => {
    const body: NewSample = {
      x: Number(form.x), y: Number(form.y), depth_cm: Number(form.depth_cm),
      organic_carbon_pct: Number(form.organic_carbon_pct), ph: Number(form.ph), bulk_density: Number(form.bulk_density),
    };
    try {
      const s = await api.addSample(fid, body);
      setMsg({ ok: true, text: `Saved sample #${s.id}. The map and the summary below were recomputed in SQL.` });
      load(fid);
    } catch (e) {
      setMsg({ ok: false, text: `Rejected by the API: ${(e as Error).message}` });
    }
  };

  const field = fields.find((f) => f.id === fid);
  return (
    <section>
      <p className="hint">
        Try this: pick a field, read the organic carbon map, then save a sample with pH <b>14</b> to see the API reject it, and a
        valid one to see the map and the carbon stock change.
      </p>
      <div className="row">
        {fields.map((f) => (
          <button key={f.id} className={f.id === fid ? "chip on" : "chip"} onClick={() => { setFid(f.id); setMsg(null); }}>
            {f.name} · {f.crop} · {f.samples} samples
          </button>
        ))}
      </div>
      <div className="grid">
        <figure>
          <svg viewBox="0 0 100 100" role="img" aria-label="Sample map">
            <rect x="0" y="0" width="100" height="100" fill="#f4efe6" stroke="#8a7f6a" />
            {samples.map((s) => (
              <circle key={s.id} cx={s.x * 96 + 2} cy={s.y * 96 + 2} r={s.source === "api" ? 3.4 : 2.6}
                fill={colour(s.organic_carbon_pct)} stroke={s.source === "api" ? "#1b5e20" : "#5d4037"} strokeWidth="0.6">
                <title>{`#${s.id}: ${s.organic_carbon_pct}% organic carbon at ${s.depth_cm} cm, pH ${s.ph}`}</title>
              </circle>
            ))}
          </svg>
          <figcaption>{field?.name}: each dot is a sample, darker is more organic carbon, green ring is a sample added here.</figcaption>
        </figure>
        <div>
          {summary && summary.samples > 0 && (
            <table className="kv"><tbody>
              <tr><th>Samples</th><td>{summary.samples} ({summary.samples_per_100_acres} per 100 acres)</td></tr>
              <tr><th>Organic carbon</th><td>{summary.carbon_mean}% mean, {summary.carbon_min} to {summary.carbon_max}</td></tr>
              <tr><th>Soil carbon stock</th><td>{summary.carbon_stock_t_per_acre} t per acre (top 30 cm)</td></tr>
              <tr><th>pH / bulk density</th><td>{summary.ph_mean} / {summary.bulk_density_mean} g/cm³</td></tr>
            </tbody></table>
          )}
          <h3>Add a sample</h3>
          <div className="form">
            {(Object.keys(BLANK) as (keyof typeof BLANK)[]).map((k) => (
              <label key={k}>{k}
                <input aria-label={k} value={form[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })} />
              </label>
            ))}
          </div>
          <div className="row">
            <button onClick={submit}>Save sample</button>
            <button className="ghost" onClick={() => setForm({ ...form, ph: "14" })}>Set pH to 14</button>
          </div>
          {msg && <p className={msg.ok ? "ok" : "bad"} role="status">{msg.text}</p>}
        </div>
      </div>
    </section>
  );
}
