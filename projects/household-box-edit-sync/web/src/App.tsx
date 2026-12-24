import { useEffect, useRef, useState } from "react";
import { MAX_QTY, quote, unitPrice, type Question } from "./core/sync";
import type { BoxState, DeviceId, Naive, Receipt } from "./core/types";
import { Runtime } from "./runtime";

const usd = (c: number) => `$${(c / 100).toFixed(2)}`;
const NAME: Record<DeviceId, string> = { phone: "Phone", laptop: "Laptop" };

function Ask({ q, id, s, rt }: { q: Question; id: DeviceId; s: BoxState; rt: Runtime }) {
  const other = NAME[id === "phone" ? "laptop" : "phone"].toLowerCase();
  const now = q.field === "qty" ? s.lines[q.sku]?.qty ?? 0 : s.lines[q.sku]?.swap ?? false;
  const say = (v: number | boolean) => (typeof v === "boolean" ? (v ? "swap if it runs out" : "leave it out if it runs out") : v === 0 ? "none" : String(v));
  const [text, yes, no] = q.kind === "conflict"
    ? [`You chose ${say(q.mine)} here. On your ${other} it was changed to ${say(q.theirs)} in the meantime.`, `Keep ${say(q.mine)}`, `Leave it at ${say(now)}`]
    : q.kind === "price"
      ? [`This went from ${usd(q.was)} to ${usd(q.now!)} before your change arrived. All ${q.mine} would cost ${usd(q.now!)} each.`, `Take ${q.mine} at ${usd(q.now!)}`, `Leave it at ${say(now)}`]
      : [`Box ${s.box - 1} had already left when this change arrived. You wanted ${say(q.mine)}.`, `Change box ${s.box} instead`, "Drop the change"];
  return <div className="ask" role="group" aria-label={`Question about ${s.catalog[q.sku].name}`}><p><b>{s.catalog[q.sku].name}.</b> {text}</p>
    <button className="primary" onClick={() => rt.answer(id, q.op_id, true)}>{yes}</button><button onClick={() => rt.answer(id, q.op_id, false)}>{no}</button></div>;
}

function Pane({ id, rt }: { id: DeviceId; rt: Runtime }) {
  const s = rt.state(id), d = rt.devices[id], waiting = d.queue.length, online = rt.online[id];
  if (!s) return <section className="device"><h2>{NAME[id]}</h2><p className="soft">Loading the box.</p></section>;
  const q = quote(s), pending = new Set(d.queue.map((o) => o.sku));
  const rest = Object.entries(s.catalog).filter(([sku]) => !s.lines[sku]);
  const status = !online ? (waiting ? `No signal. ${waiting} ${waiting === 1 ? "change waits" : "changes wait"} on this device.` : "No signal. You can still edit.") : rt.trouble[id] || (waiting ? "Saving." : d.questions.length ? "One change needs your answer." : "All changes saved.");
  return <section className={`device ${online ? "" : "off"}`} aria-label={NAME[id]}>
    <header><h2>{NAME[id]}</h2><button aria-pressed={!online} onClick={() => rt.signal(id, !online)}>{online ? "Cut the signal" : "Give it signal"}</button></header>
    <p className="status" role="status">{status}</p>
    <p className="boxno">Box {s.box}, packs tonight</p>
    {d.questions.map((x) => <Ask key={x.op_id} q={x} id={id} s={s} rt={rt} />)}
    <ul className="lines">{Object.entries(s.lines).map(([sku, l]) => {
      const before = s.receipts.at(-1)?.lines.find((x) => x.sku === sku)?.unit;
      const p = s.catalog[sku], short = l.qty - p.stock, other = p.swap ? s.catalog[p.swap] : null, set = (v: number) => rt.edit(id, sku, "qty", v);
      return <li key={sku} className={pending.has(sku) ? "pending" : ""}>
        <div className="top"><b>{p.name}</b><span>{usd(l.qty * unitPrice(s, sku))}</span></div>
        <div className="top"><span className="soft">{usd(unitPrice(s, sku))} each</span>
          <span className="step"><button aria-label={l.qty === 1 ? `Remove ${p.name}` : `One less ${p.name}`} onClick={() => set(l.qty - 1)}>{l.qty === 1 ? "Remove" : "-"}</button><output aria-label={`Quantity of ${p.name}`}>{l.qty}</output>
            <button aria-label={`One more ${p.name}`} disabled={l.qty >= MAX_QTY} onClick={() => set(l.qty + 1)}>+</button></span></div>
        {p.price > l.price && <p className="hint">Costs {usd(p.price)} now. This box keeps {usd(l.price)}, unless you add more.</p>}
        {before !== undefined && before < l.price && p.price >= l.price && <p className="hint">Was {usd(before)} in box {s.box - 1}. A new box starts at today's price.</p>}
        {p.price < l.price && <p className="hint good">Down from {usd(l.price)}. You pay the lower price.</p>}
        {short > 0 && <p className="hint">{p.stock === 0 ? "Sold out." : `Only ${p.stock} left.`} {l.swap && other && other.stock > 0 ? `${other.name} goes instead, for ${usd(Math.min(unitPrice(s, sku), other.price))}.` : "What is missing is not charged."}</p>}
        {other && <label className="swap"><input type="checkbox" checked={l.swap} onChange={(e) => rt.edit(id, sku, "swap", e.target.checked)} />If it runs out, send {other.name.split(", ")[1] ?? other.name} instead</label>}
      </li>;
    })}</ul>
    {Object.keys(s.lines).length === 0 && <p className="soft">The box is empty. Nothing will be sent or charged.</p>}
    {rest.length > 0 && <Add options={rest.map(([sku, p]) => [sku, `${p.name}, ${usd(p.price)}`])} onAdd={(sku) => rt.edit(id, sku, "qty", 1)} />}
    <dl><div><dt>Items</dt><dd>{usd(q.goods)}</dd></div><div><dt>Shipping</dt><dd>{q.goods === 0 ? "none" : q.fee ? usd(q.fee) : "free"}</dd></div>
      <div className="total"><dt>{waiting ? "At most, once saved" : online ? "You pay at most" : "Last known total"}</dt><dd>{usd(q.total)}</dd></div></dl>
    {q.goods > 0 && q.toFree > 0 && <p className="hint">Add {usd(q.toFree)} more for free shipping.</p>}
  </section>;
}

function Add({ options, onAdd }: { options: [string, string][]; onAdd: (sku: string) => void }) {
  const [sku, setSku] = useState("");
  const value = options.some(([o]) => o === sku) ? sku : options[0][0];
  return <div className="add"><select aria-label="Item to add" value={value} onChange={(e) => setSku(e.target.value)}>{options.map(([o, l]) => <option key={o} value={o}>{l}</option>)}</select><button onClick={() => onAdd(value)}>Add</button></div>;
}

function Cell({ label, value, money, onSave }: { label: string; value: number; money?: boolean; onSave: (v: number) => void }) {
  const text = money ? (value / 100).toFixed(2) : String(value);
  const [draft, setDraft] = useState<string | null>(null);
  const parsed = draft === null || draft.trim() === "" ? NaN : Math.round(Number(draft) * (money ? 100 : 1));
  const bad = draft !== null && !(parsed >= (money ? 1 : 0) && parsed <= (money ? 100_000 : 9_999));
  const save = () => { if (draft !== null && !bad && parsed !== value) onSave(parsed); setDraft(null); };
  return <input aria-label={label} aria-invalid={bad} title={bad ? (money ? "From 0.01 to 1000.00" : "From 0 to 9999") : undefined} inputMode="decimal" value={draft ?? text} onChange={(e) => setDraft(e.target.value.slice(0, 10))} onBlur={save} onKeyDown={(e) => { if (e.key === "Enter") save(); if (e.key === "Escape") setDraft(null); }} />;
}

function Bill({ r, naive, rt }: { r: Receipt; naive?: Naive; rt: Runtime }) {
  const n = (sku: string) => rt.name(sku);
  const faults = naive ? [
    ...naive.overwritten.map((o) => `${n(o.sku)}: the ${o.was === 0 ? "removal" : `change to ${o.was}`} was overwritten with ${o.value} from the ${o.by}. Nobody was asked.`),
    ...naive.dearer.map((o) => `${n(o.sku)}: charged at ${usd(o.charged)}, the customer had seen ${usd(o.agreed)}.`),
    ...naive.missing.map((o) => `${n(o.sku)}: ${o.units} missing from the box without a word.`)] : [];
  return <section className="bill" id="bill"><h2>Box {r.box} is packed</h2><div className="two">
    <div><h3>Charged {usd(r.total)}</h3><p className="good">{r.total === r.shown ? "Exactly the total the server held at the cutoff." : r.total === 0 ? `Nothing could be sent, so nothing is charged. The total before was ${usd(r.shown)}.` : `Less than the ${usd(r.shown)} before the cutoff, because something could not be sent.`}</p>
      <div className="scroll"><table><thead><tr><th>Item</th><th>Ordered</th><th>Sent</th><th>Each</th></tr></thead><tbody>
        {r.lines.flatMap((l) => [<tr key={l.sku}><td>{n(l.sku)}</td><td>{l.ordered}</td><td>{l.sent}</td><td>{usd(l.unit)}</td></tr>,
          ...(l.swap ? [<tr key={`${l.sku}-swap`}><td>Instead: {n(l.swap.sku)}</td><td /><td>{l.swap.sent}</td><td>{usd(l.swap.unit)}</td></tr>] : [])])}
        <tr><td>Shipping</td><td /><td /><td>{r.fee ? usd(r.fee) : "free"}</td></tr></tbody></table></div></div>
    {naive && <div className="naive"><h3>The same evening with "last write wins": {usd(naive.total)}</h3><p>The same operations, computed with the usual shortcut: the last save replaces the line, today's price is charged, shortages are dropped.</p>
      {faults.length ? <ul>{faults.map((f) => <li key={f}>{f}</li>)}</ul> : <p>No difference this time. Try it with an offline edit, a price rise or a sold-out item.</p>}</div>}
  </div></section>;
}

const STEPS = ["Phone loses signal, both devices edit", "Phone is back, first reply gets lost", "Price goes up, lemon soap sells out", "Cutoff: pack and charge"];
const AFTER = ["The two devices show different boxes. The phone's changes wait on the phone.", "The sponges went through. The detergent was changed on both, so the phone asks. Press an answer there.",
  "Both devices say what changed. The total does not go up.", "Compare the charge with what a simple save would have done."];

export function App() {
  const [, draw] = useState(0);
  const ref = useRef<Runtime | null>(null);
  ref.current ??= new Runtime(() => draw((n) => n + 1));
  const rt = ref.current;
  useEffect(() => rt.begin(), [rt]);
  const state = rt.latest?.state, asks = rt.devices.phone.questions.length + rt.devices.laptop.questions.length;
  const receipt = state?.receipts.at(-1), done = rt.step >= STEPS.length;
  const settling = (["phone", "laptop"] as const).some((id) => rt.online[id] && rt.waiting(id) > 0);
  useEffect(() => { if (rt.step === STEPS.length && receipt) document.getElementById("bill")?.scrollIntoView({ behavior: "smooth", block: "nearest" }); }, [receipt?.box, rt.step]);

  return <main>
    <header className="page"><div><p className="app">Household box edit sync</p><h1>The box they agreed to is the box they pay for</h1>
      <p>A working "next box" page for a recurring order of household refills, open on two devices of one customer. Bad signal, a lost reply, a price rise and the packing cutoff all happen here, and no change gets lost without a word.</p></div>
      <button onClick={() => rt.reset()}>Reset sample data</button></header>
    {rt.problem && <p className="problem" role="alert">{rt.problem}</p>}
    <section className="evening"><h2>Play one evening</h2><ol>{STEPS.map((s, i) => <li key={s} className={i < rt.step ? "past" : ""}><button className={i === rt.step ? "primary" : ""} disabled={!rt.ready || i !== rt.step || (i > 1 && asks > 0) || settling} onClick={() => rt.play(i)}><i>{i + 1}</i>{s}</button></li>)}</ol>
      <p role="status">{rt.step === 0 ? "Press the first step, or edit the box on either device yourself." : done && !asks ? <>{AFTER[3]} <a href="#bill">Go to the bill</a></> : AFTER[rt.step - 1]}{rt.step === 2 && !asks && !settling && " Answered. The devices agree again."}</p></section>
    <div className="work"><Pane id="phone" rt={rt} /><Pane id="laptop" rt={rt} />
      <aside><section><h2>The store</h2>{state && <div className="scroll"><table className="store"><thead><tr><th>Item</th><th>Price $</th><th>Stock</th></tr></thead><tbody>{Object.entries(state.catalog).map(([sku, p]) => <tr key={sku}><td>{p.name}</td>
        <td><Cell money label={`Price of ${p.name}`} value={p.price} onSave={(v) => void rt.store("price", sku, v)} /></td><td><Cell label={`Stock of ${p.name}`} value={p.stock} onSave={(v) => void rt.store("stock", sku, v)} /></td></tr>)}</tbody></table></div>}
        <p className="row"><button disabled={!rt.ready} onClick={() => void rt.store("cutoff")}>Pack the box now</button><button disabled={!rt.ready} aria-pressed={rt.loseReply.phone} onClick={() => rt.dropReply("phone")}>Lose the phone's next reply</button><button disabled={!rt.ready} onClick={() => void rt.forget()}>Restart the server</button></p></section>
        <section><h2>What happened</h2>{rt.log.length ? <ol className="log">{rt.log.map((e) => <li key={e.id} className={e.tone ?? ""}><b>{e.who === "store" ? "Store" : e.who === "server" ? "Server" : NAME[e.who]}</b> {e.text}</li>)}</ol> : <p className="soft">Every change that reaches the server is listed here, with its answer.</p>}</section></aside></div>
    {receipt && <Bill r={receipt} naive={rt.latest!.last_write_wins.find((x) => x.box === receipt.box)} rt={rt} />}
    <section className="rules"><h2>The rules behind it</h2><ul>
      <li>An edit carries the value it was made on. If the line has another value by then, the customer decides.</li>
      <li>An edit keeps its id until it is answered. Sent twice, it counts once.</li>
      <li>A price rise after the customer agreed is not charged in this box. A price cut is passed on.</li>
      <li>Free shipping depends on what was ordered, not on what the warehouse still had.</li></ul>
      <p className="soft">Free shipping from $35.00, otherwise $4.99. The shop, its items, prices and stock are invented. No payment is made.</p></section>
  </main>;
}
