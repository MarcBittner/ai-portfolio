import { useState } from "react";
import { api } from "./api";
import type { Own, Service } from "./types";

const EMPTY = { name: "", tier: "1", hours: "5", terraform: "", metrics: "", incidents: "" };

export function OwnData({ onUse, model, start }: { model: boolean; start: (Service & Own) | null; onUse: (services: Service[], own: Own) => Promise<void> }) {
  const [form, setForm] = useState(start ? { ...start, tier: String(start.tier), hours: String(start.hours) } : EMPTY);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const set = (part: Partial<typeof EMPTY>) => setForm((f) => ({ ...f, ...part }));
  const example = async () => {
    try {
      const e = await api.example();
      setForm({ ...e, tier: String(e.tier), hours: String(e.hours) });
      setProblem("");
    } catch (e) {
      setProblem((e as Error).message);
    }
  };
  const run = async () => {
    const hours = Number(form.hours);
    if (!/^[\w.-]{1,60}$/.test(form.name)) return setProblem("Service name: letters, digits, dot and hyphen, as in the service tag.");
    if (form.hours.trim() === "" || !(hours >= 0 && hours <= 500)) return setProblem("First-line hours: a number from 0 to 500.");
    setProblem("");
    setBusy(true);
    await onUse([{ name: form.name, about: "", team: "", tier: Number(form.tier) as 1 | 2 | 3, hours, terraform: form.terraform }],
      { metrics: form.metrics, incidents: form.incidents });
    setBusy(false);
  };
  const file = (key: "terraform" | "metrics" | "incidents", title: string, help: string, rows: number) => (
    <div className="own-file">
      <label><b>{title}</b><small>{help}</small>
        <textarea rows={rows} wrap="off" spellCheck={false} value={form[key]} onChange={(e) => set({ [key]: e.target.value })} /></label>
      <label className="upload">or choose a file <input type="file" onChange={async (e) => {
        const f = e.target.files?.[0];
        if (f && f.size > 2_000_000) setProblem(`${f.name} is larger than 2 MB.`);
        else if (f) { set({ [key]: await f.text() }); setProblem(""); }
        e.target.value = "";
      }} /></label>
    </div>
  );
  return (
    <section className="own">
      <h1>Replay your own service</h1>
      <p className="sub">One service, its monitors, its metrics and its incidents. The server replays them and keeps nothing. Leave out resident data.
        {model && " Suggest a monitor sends metric names, tags, figures and the incident text to a language model."}</p>
      <p><button className="quiet" onClick={example}>Fill in a small example</button></p>
      <div className="row">
        <label>Service name <input value={form.name} onChange={(e) => set({ name: e.target.value })} /></label>
        <label>Tier <select value={form.tier} onChange={(e) => set({ tier: e.target.value })}>
          <option value="1">1: page within 10 min</option><option value="2">2: page within 20 min</option><option value="3">3: working hours, 60 min</option></select></label>
        <label>First-line hours a week <input type="number" min={0} max={500} value={form.hours} onChange={(e) => set({ hours: e.target.value })} /></label>
      </div>
      {file("terraform", "Terraform with datadog_monitor resources", "Metric monitors. Anything the replay cannot read is reported, never skipped.", 10)}
      {file("metrics", "Metrics, CSV", "time,metric,tags,value,kind. One row a minute, local time, tags as service:x|site:a, kind gauge or count. Up to 2 MB.", 8)}
      {file("incidents", "Incidents, CSV", "id,service,start,end,reported_by,reported_at,summary", 4)}
      {problem && <p className="error" role="alert">{problem}</p>}
      <button className="main" onClick={run} disabled={busy}>{busy ? "Replaying…" : "Replay my service"}</button>
    </section>
  );
}
