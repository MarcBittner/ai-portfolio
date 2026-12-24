import { useState } from "react";
import { readRequest } from "./api";
import type { Edit } from "./App";
import type { Intake, Review } from "./types";
import { toProduct } from "./view";

const EXAMPLE = `We want to launch the branch visit planner in April. We expect 180 requests a minute at peak. A typical prompt is 1,900 tokens, the longest 5% reach 4,200 tokens, and answers run to about 240 tokens. Customers should see the first word within 2.5 seconds, with no more than 45 ms between words after that. Please reserve 12 H100s. Finance puts the benefit at $1.1m a year.`;
const LABELS: [string, string][] = [
  ["peak_rps", "Requests a second at peak"], ["prompt", "Typical prompt, tokens"], ["prompt_p95", "Long prompt (95th percentile), tokens"],
  ["output", "Answer, tokens"], ["first_word_ms", "First word within, ms"], ["gap_ms", "Gap between words, ms"],
  ["asked", "GPUs asked for"], ["value_per_week", "Value of one week, $"],
];

export function RequestView({ review, edit }: { review: Review; edit: Edit }) {
  const own = review.models.filter((m) => !m.hosted && review.load_tests.some((t) => t.model === m.id));
  const [text, setText] = useState(EXAMPLE);
  const [found, setFound] = useState<Intake | null>(null);
  const [values, setValues] = useState<Record<string, string>>({});
  const [name, setName] = useState("Branch visit planner");
  const [owner, setOwner] = useState("Branches");
  const [model, setModel] = useState(own[own.length > 1 ? 1 : 0]?.id ?? "");
  const [tier, setTier] = useState<1 | 2 | 3>(1);
  const [data, setData] = useState<"customer" | "internal">("customer");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const read = async () => {
    setBusy(true); setError("");
    try {
      const r = await readRequest(text);
      setFound(r);
      setValues(Object.fromEntries(LABELS.map(([k]) => [k, r.fields[k] ? String(r.fields[k].value) : ""])));
    } catch (e) { setError((e as Error).message); }
    setBusy(false);
  };
  const open = LABELS.filter(([k]) => !values[k]?.trim() || !Number.isFinite(Number(values[k])));
  const add = async () => {
    setBusy(true);
    let id = "";
    const wanted = { name, owner, model, tier, data, fields: Object.fromEntries(LABELS.map(([k]) => [k, Number(values[k])])) };
    const added = await edit(`${name.trim()} added`, (r) => {
      const p = toProduct(r, wanted);
      id = p.id;
      return { ...r, products: [...r.products, p] };
    });
    setBusy(false);
    if (added) location.hash = `#/product/${encodeURIComponent(id)}`;
  };

  return (
    <>
      <a href="#/">← All products</a>
      <section className="lead"><h1>Paste a team's request</h1>
        <p>The numbers are copied out with the words they came from. What the request does not say stays empty for you to ask.</p></section>
      <section>
        <label className="field wide"><span>Request</span><textarea rows={7} maxLength={6000} value={text} onChange={(e) => setText(e.target.value)} /></label>
        <p><button className="primary" disabled={busy || text.trim().length < 10} onClick={read}>{busy ? "Reading…" : "Read request"}</button></p>
        {error && <p className="note bad" role="alert">{error}</p>}
      </section>
      {found && (
        <section>
          <h2>What the request says</h2>
          <p><span className={`badge ${found.source === "model" ? "good" : "quiet"}`}>{found.source === "model" ? "Read by a model" : "Read by rules"}</span> {found.note}</p>
          {found.dropped.length > 0 && <div className="note bad"><div><p><b>Refused by the check:</b></p><ul>{found.dropped.map((d) => <li key={d}>{d}</li>)}</ul></div></div>}
          <div className="fields">
            {LABELS.map(([k, label]) => (
              <label className="field" key={k}><span>{label}</span>
                <input type="number" step="any" min={0} value={values[k] ?? ""} onChange={(e) => setValues({ ...values, [k]: e.target.value })} />
                <small>{found.fields[k] ? `“${found.fields[k].quote}”` : "Not in the request. Ask the team."}</small></label>
            ))}
          </div>
          <h2>What you decide</h2>
          <div className="fields">
            <label className="field"><span>Product name</span><input value={name} maxLength={80} onChange={(e) => setName(e.target.value)} /></label>
            <label className="field"><span>Team</span><input value={owner} maxLength={80} onChange={(e) => setOwner(e.target.value)} /></label>
            <label className="field"><span>Model</span><select value={model} onChange={(e) => setModel(e.target.value)}>{own.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}</select></label>
            <label className="field"><span>Risk tier</span><select value={tier} onChange={(e) => setTier(Number(e.target.value) as 1 | 2 | 3)}>
              <option value={1}>1, customers, decisions about them</option><option value={2}>2, staff or low impact</option><option value={3}>3, internal tools</option></select></label>
            <label className="field"><span>Data</span><select value={data} onChange={(e) => setData(e.target.value as "customer" | "internal")}>
              <option value="customer">Customer data</option><option value="internal">Internal data only</option></select></label>
          </div>
          <p><button className="primary" disabled={busy || open.length > 0 || !name.trim() || !model} onClick={add}>Add to the review</button>{" "}
            {open.length > 0 && <span className="why">Still open: {open.map(([, l]) => l.toLowerCase()).join("; ")}.</span>}</p>
        </section>
      )}
    </>
  );
}
