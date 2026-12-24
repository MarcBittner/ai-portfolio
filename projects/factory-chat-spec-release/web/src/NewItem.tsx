import { useEffect, useState } from "react";
import { api, told, type Pasted } from "./api";
import type { Both, FieldInfo, Item, Side } from "./types";
import { usable } from "./view";
import { type Key, useWords, words } from "./words";

const EXAMPLE = `2026-12-01 Client: Ring box, brass, 14K gold plated, plating 0.5 micron. 300 pcs.
2026-12-05 工厂：V1样品已寄出：黄铜，镀14K金，镀层0.5微米。单价12.8元/件，起订量300件，大货交期30天。
2026-12-08 Client: V1 is approved.
2026-12-11 工厂：黄铜没货，这批改用锌合金，单价减0.8元。`;
const EMPTY = { sku: "MY-001", name: "My item", unit: "piece" as Item["unit"], qty: "500", max_price: "", max_lead: "", talk: "", erp: "" };
function kept(): typeof EMPTY {
  try { return { ...EMPTY, ...JSON.parse(sessionStorage.getItem("own") || "{}") }; } catch { return EMPTY; }
}
const DEFAULT = ["material", "finish", "thickness", "price", "moq", "lead"];

export function NewItem({ fields, taken, onAdd }: { fields: FieldInfo[]; taken: string[]; onAdd: (i: Item) => void }) {
  const { w, b } = useWords();
  const [f, setF] = useState(kept);
  useEffect(() => { try { sessionStorage.setItem("own", JSON.stringify(f)); } catch { /* then a reload starts empty */ } }, [f]);
  const [required, setRequired] = useState(DEFAULT);
  const [pasted, setPasted] = useState<Pasted | null>(null);
  const [who, setWho] = useState<Record<string, Side | "">>({});
  const [error, setError] = useState<Both | null>(null);
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => { setF({ ...f, [k]: e.target.value }); setPasted(null); };

  const both = (k: Key) => ({ en: words[k][0], zh: words[k][1] });
  async function read() {
    setError(null);
    if (taken.includes(f.sku.trim())) return setError(both("same_sku"));
    if (taken.length >= 12) return setError(both("too_many"));
    if (!(["qty", "max_price", "max_lead"] as const).every((k) => usable(k, f[k]))) return setError(both("bad_form"));
    try {
      const p = await api.paste(f.talk, f.erp);
      setPasted(p);
      setWho(Object.fromEntries(p.speakers.map((s) => [s.name, s.side])));
    } catch (e) {
      setError(told(e));
    }
  }

  async function add() {
    if (!pasted) return;
    const num = (s: string) => (s.trim() === "" ? null : Number(s));
    const item: Item = {
      sku: f.sku.trim(), name: { en: f.name.trim() || f.sku.trim(), zh: f.name.trim() || f.sku.trim() }, unit: f.unit, qty: Number(f.qty),
      max_price: num(f.max_price), max_lead: num(f.max_lead), required, decisions: [], erp: { version: 1, record: pasted.record },
      messages: pasted.messages.map((m, n) => ({ id: `m${n + 1}`, side: who[m.who] as Side, date: m.date, text: m.text, who: m.who })),
    };
    try {
      await api.evaluate([item]);
      onAdd(item);
      sessionStorage.removeItem("own");
    } catch (e) {
      setError(told(e));
    }
  }

  return (
    <section className="box new">
      <h2>{w("own")}</h2>
      <p>{w("own_help")}</p>
      <button onClick={() => { setF({ ...f, talk: EXAMPLE, erp: "MATERIAL, brass\nPLATE_UM, 0.5\nCOST_CNY, 12.8", max_price: "13", max_lead: "35", qty: "300" }); setPasted(null); }}>{w("example")}</button>
      <div className="form">
        <label>{w("sku")}<input maxLength={40} value={f.sku} onChange={set("sku")} /></label>
        <label>{w("name")}<input maxLength={100} value={f.name} onChange={set("name")} /></label>
        <label>{w("unit")}<select value={f.unit} onChange={(e) => { setF({ ...f, unit: e.target.value === "pair" ? "pair" : "piece" }); }}>
          <option value="piece">{w("piece")}</option><option value="pair">{w("pair")}</option></select></label>
        <label>{w("qty")}<input type="number" min="1" value={f.qty} onChange={set("qty")} /></label>
        <label>{w("max_price")}<input type="number" min="0" step="0.01" value={f.max_price} onChange={set("max_price")} /></label>
        <label>{w("max_lead")}<input type="number" min="1" value={f.max_lead} onChange={set("max_lead")} /></label>
      </div>
      <label>{w("conv")}<textarea rows={8} maxLength={120000} value={f.talk} onChange={set("talk")} /></label>
      <label>{w("record")}<textarea rows={4} maxLength={4000} value={f.erp} onChange={set("erp")} placeholder="PLATE_UM, 0.5" /></label>
      <fieldset><legend>{w("required")}</legend>
        {fields.map((x) => (
          <label key={x.id} className="tick"><input type="checkbox" checked={required.includes(x.id)}
            onChange={(e) => setRequired(e.target.checked ? [...required, x.id] : required.filter((r) => r !== x.id))} /> {b(x.label)} <code>{x.code}</code></label>
        ))}
      </fieldset>
      {error && <p className="error" role="alert">{b(error)}</p>}
      {!pasted ? <button className="main" disabled={!f.talk.trim() || !f.sku.trim()} onClick={read}>{w("next")}</button> : (
        <fieldset className="who"><legend>{w("who")}</legend>
          {pasted.speakers.map((s) => (
            <label key={s.name}>{s.name}{" "}
              <select value={who[s.name]} onChange={(e) => setWho({ ...who, [s.name]: e.target.value as Side | "" })}>
                <option value="">{w("pick")}</option><option value="client">{w("client")}</option><option value="factory">{w("fac")}</option><option value="us">{w("us")}</option>
              </select></label>
          ))}
          <button className="main" disabled={pasted.speakers.some((s) => !who[s.name])} onClick={add}>{w("check")}</button>
        </fieldset>
      )}
    </section>
  );
}
