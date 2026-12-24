import { useState } from "react";
import { readDataset } from "./csv";
import { example } from "./example";
import type { Change, Dataset } from "./types";

const FILES = [
  ["towns", "Towns", "town, pair, arm (change or holdout), slots_filled_before (percent, may be empty)"],
  ["billing", "Billing", "id, date, town, business, product, type (charge, refund or dispute), amount"],
  ["answers", "Checkout answers, optional", "business, answer"],
] as const;
type Texts = Record<(typeof FILES)[number][0], string>;

const start = { name: "", product: "", billing: "monthly", offerPrice: "", firstMonth: "", runCost: "0", ask: "ship" };

export function Own({ onLoad, onClose }: { onLoad: (d: Dataset) => void; onClose: () => void }) {
  const [form, setForm] = useState(start);
  const [text, setText] = useState<Texts>({ towns: "", billing: "", answers: "" });
  const [errors, setErrors] = useState<string[]>([]);
  const set = (k: keyof typeof start) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });

  const fill = () => {
    const e = example(), c = e.change;
    setForm({ name: c.name, product: c.product, billing: c.billing, offerPrice: "", firstMonth: c.firstMonth, runCost: "0", ask: "ship" });
    setText({ towns: e.towns, billing: e.billing, answers: e.answers });
    setErrors([]);
  };
  const submit = () => {
    const price = (s: string) => (/^\$?\d+(\.\d{1,2})?$/.test(s.trim()) ? Number(s.replace("$", "")) : NaN);
    const bad: string[] = [], offer = form.offerPrice.trim() ? price(form.offerPrice) : null, cost = price(form.runCost || "0");
    if (!form.name.trim()) bad.push("Give the change a name.");
    if (!form.product.trim()) bad.push("Name the product as it stands in the billing file.");
    if (offer !== null && !(offer > 0)) bad.push("The offer price must be a number above zero, or empty.");
    if (!/^20\d\d-(0[1-9]|1[0-2])$/.test(form.firstMonth.trim())) bad.push("Write the first full month of the test like 2026-08.");
    if (!(cost >= 0 && cost <= 10_000)) bad.push("The running cost must be from 0 to 10,000 dollars.");
    if (bad.length) return setErrors(bad);
    const change: Change = { id: "yours", name: form.name.trim().slice(0, 80), product: form.product.trim(), billing: form.billing as Change["billing"], offerPrice: offer, firstMonth: form.firstMonth.trim(), runCost: cost, ask: form.ask as Change["ask"] };
    const r = readDataset(change, text.towns, text.billing, text.answers);
    setErrors(r.errors);
    if (r.data) onLoad(r.data);
  };

  return (
    <section className="panel" id="own">
      <div className="head"><h2>Check your own test</h2><button onClick={fill}>Fill in a small example</button><button onClick={onClose}>Close</button></div>
      <p className="hint">The three files are read in this browser and are gone when you close the page. The example has seven small pairs you can check by hand.</p>
      <div className="fields">
        <label className="field"><span>Name of the change</span><input value={form.name} onChange={set("name")} /></label>
        <label className="field"><span>Product in the billing file</span><input value={form.product} onChange={set("product")} /></label>
        <label className="field"><span>First full test month</span><input value={form.firstMonth} placeholder="2026-08" onChange={set("firstMonth")} /></label>
        <label className="field"><span>Offer price, if there is one ($)</span><input inputMode="decimal" value={form.offerPrice} onChange={set("offerPrice")} /></label>
        <label className="field"><span>Running cost per town a month ($)</span><input inputMode="decimal" value={form.runCost} onChange={set("runCost")} /></label>
        <label className="field"><span>How it is sold</span><select value={form.billing} onChange={set("billing")}><option value="monthly">Every month</option><option value="per event">One at a time</option></select></label>
        <label className="field"><span>The team wants to</span><select value={form.ask} onChange={set("ask")}><option value="ship">Ship it</option><option value="drop">Drop it</option></select></label>
      </div>
      <div className="fields three">{FILES.map(([k, name, columns]) => (
        <div key={k}>
          <label className="paste"><b>{name}</b><small>{columns}</small><textarea rows={7} spellCheck={false} value={text[k]} onChange={(e) => setText({ ...text, [k]: e.target.value })} /></label>
          <label className="file">Choose a CSV file<input type="file" accept=".csv,text/csv" aria-label={`CSV file for ${name}`} onChange={async (e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) { const t = await f.text(); setText((old) => ({ ...old, [k]: t })); } }} /></label>
        </div>))}
      </div>
      {errors.length > 0 && <div role="alert" className="problem"><b>Nothing was loaded.</b>{errors.map((e) => <p key={e}>{e}</p>)}</div>}
      <button className="primary" onClick={submit}>Check this test</button>
    </section>
  );
}
