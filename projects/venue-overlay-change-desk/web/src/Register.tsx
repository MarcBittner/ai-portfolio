import { useState } from "react";
import { counterOffer, sayChange, type Counter } from "./core/counter";
import { evaluate, num, usd, viewLosses, withRequest } from "./core/evaluate";
import type { Out, Search } from "./core/search";
import { KINDS, PRIORITIES, USES, type Check, type Item, type Kind, type Op, type Priority, type Request, type Use } from "./core/types";
import { NumberField } from "./Fields";
import type { Desk } from "./core/store";

export const LABELS: Record<Check["id"], string> = {
  fits: "Everything fits", lane: "Fire lanes clear", tents: "Tent separation", exits: "Gates for the crowd",
  seats: "Seats with a full view", wheelchair: "Wheelchair spaces", budget: "Contingency", reviews: "Reviews back in time",
};

export const names = (ids: string[]) => (ids.length < 2 ? ids.join("") : `${ids.slice(0, -1).join(", ")} and ${ids[ids.length - 1]}`);

function shortWhy(o: Out | undefined, pinned: boolean): string {
  if (pinned) return "Kept out by you";
  if (!o) return "";
  const f = o.fails[0];
  if (!f) return "Passes, but the package does better without it";
  return `${LABELS[f.check]}${f.check !== "budget" && f.withIds.length ? `, with ${names(f.withIds)}` : ""}${o.fails.length > 1 ? `, and ${o.fails.length - 1} more` : ""}`;
}

interface Props { desk: Desk; found: Search; openId: string | null; onOpen: (id: string | null) => void; update: (f: (d: Desk) => Desk) => void; setOps: (id: string, ops: Op[] | null, select?: string[]) => void }

export function Register({ desk, found, openId, onOpen, update, setOps }: Props) {
  const { project: p, selection, pins } = desk;
  return (
    <section className="register" aria-label="Change requests">
      <h2>Change requests <span className="quiet">{p.requests.length} open</span></h2>
      {!p.requests.length && <p className="quiet pad">Nothing is open. Add a request below, or press Reset sample data.</p>}
      <ul>
        {p.requests.map((r) => {
          const on = selection.includes(r.id), open = openId === r.id, inBest = found.best.ids.includes(r.id);
          return (
            <li key={r.id} className={open ? "open" : ""}>
              <div className="row">
                <input type="checkbox" checked={on} aria-label={`${r.id} in the package`} onChange={() => update((d) => ({ ...d, selection: on ? d.selection.filter((x) => x !== r.id) : p.requests.map((q) => q.id).filter((x) => x === r.id || d.selection.includes(x)) }))} />
                <button className="line" aria-expanded={open} onClick={() => onOpen(open ? null : r.id)}>
                  <span className="who"><b>{r.id}</b> {r.from}{r.asked && <em> counter-offer</em>}</span>
                  <span className="what">{r.title}</span>
                  <span className={inBest ? "good" : "bad"}>{inBest ? "Best package: take" : `Best package: leave out. ${shortWhy(found.out[r.id], pins[r.id] === "out")}`}</span>
                </button>
                <select value={r.priority} aria-label={`Priority of ${r.id}`} onChange={(e) => update((d) => ({ ...d, project: { ...d.project, requests: d.project.requests.map((q) => (q.id === r.id ? { ...q, priority: e.target.value as Priority } : q)) } }))}>
                  {PRIORITIES.map((x) => <option key={x}>{x}</option>)}
                </select>
              </div>
              {open && <Detail key={r.id} r={r} desk={desk} found={found} update={update} setOps={setOps} />}
            </li>
          );
        })}
      </ul>
      <NewRequest desk={desk} update={update} onOpen={onOpen} />
    </section>
  );
}

type Tried = { counter: Counter; with: string[]; said: string; losses: string[] };

function Detail({ r, desk, found, update, setOps }: Omit<Props, "openId" | "onOpen"> & { r: Request }) {
  const p = desk.project;
  const [tried, setTried] = useState<Tried | null>(null);
  const [busy, setBusy] = useState(false);
  const alone = evaluate(p, [r.id]);
  const out = found.out[r.id];
  const withBest = out ? evaluate(p, [...found.best.ids, r.id]) : null;
  const needs = found.needs.filter((n) => n.id === r.id);
  const pin = desk.pins[r.id] ?? "";

  const look = () => {
    setBusy(true);
    setTried(null);
    // A frame of its own, so that the button can say it is working.
    setTimeout(() => {
      const others = found.best.ids;
      const counter = counterOffer(p, r.id, others);
      setTried({
        counter, with: others, said: counter.found ? sayChange(p.plan, r.ops, counter.ops) : "",
        losses: counter.found ? viewLosses(evaluate(p, others).analysis, evaluate(withRequest(p, r.id, counter.ops), [...others, r.id]).analysis) : [],
      });
      setBusy(false);
    }, 30);
  };
  const editItem = (n: number, key: "x" | "y" | "w" | "d" | "h", v: number) => {
    setTried(null);
    setOps(r.id, r.ops.map((op, k) => (k !== n ? op : op.action === "add" ? { ...op, item: { ...op.item, [key]: v } } : op.action === "change" ? { ...op, to: { ...op.to, [key]: v } } : op)));
  };
  const full = (op: Op): Item => (op.action === "add" ? op.item : { ...p.plan.find((i) => i.id === op.id)!, ...(op.action === "change" ? op.to : {}) });

  return (
    <div className="detail">
      <p>Alone it costs <b>{usd(alone.cost)}</b> and sends the plan back to {alone.reviews.length ? names(alone.reviews.map((v) => v.name)) : "nobody"}.</p>
      {needs.length > 0 && <p>Alone it fails {LABELS[needs[0].check]}. {names(needs.filter((n) => n.check === needs[0].check).map((n) => n.needs)).replace(" and ", " or ")} makes room for it.</p>}
      {out && withBest && (
        <div className="why">
          <h3>Why it is left out</h3>
          {out.fails.length ? <ul>{out.fails.map((f) => withBest.checks.find((c) => c.id === f.check)!.notes.slice(0, 2).map((n) => <li key={f.check + n}>{n}</li>))}</ul>
            : <p>{pin === "out" ? "You set it to stay out." : "It passes every check, but the package without it ranks higher."}</p>}
          <h3>What a yes would cost</h3>
          <p>{!out.toSayYes ? "No package that passes can hold it as it is asked. It needs a counter-offer."
            : `${out.toSayYes.lost.length ? `${names(out.toSayYes.lost)} would have to go.` : "Nothing else has to go."}${out.toSayYes.gained.length ? ` ${names(out.toSayYes.gained)} would come in.` : ""} The package would cost ${usd(out.toSayYes.cost)}, against ${usd(found.best.cost)} now.`}</p>
          <button className="primary" disabled={busy} onClick={look}>{busy ? "Trying positions..." : "Find a counter-offer"}</button>
        </div>
      )}
      {tried && (
        <div className="offer" role="status">
          {tried.counter.found ? <>
            <p><b>{tried.said || "It already passes as it is."}</b></p>
            <p>It then passes all eight checks{tried.with.length ? ` with ${names(tried.with)}` : ""}. {num(tried.counter.tried)} {tried.counter.tried === 1 ? "version" : "versions"} tried, nearest to the request first.</p>
            {tried.losses.length > 0 && <p><b>Still lost:</b> {tried.losses.join(" ")}</p>}
            <button className="primary" onClick={() => { if (tried.counter.found) setOps(r.id, tried.counter.ops, [...tried.with, r.id]); }}>Use this counter-offer</button>
          </> : <>
            <p><b>{tried.counter.reason}</b> {tried.counter.tried > 0 && `${num(tried.counter.tried)} versions tried.`}</p>
            {tried.counter.blockers.length > 0 && <p>What stopped them first: {tried.counter.blockers.slice(0, 3).map((x) => `${LABELS[x.check]} ${num(x.count)}`).join(", ")}.</p>}
          </>}
        </div>
      )}
      {r.asked && <p className="asked">Asked for: {sayChange(p.plan, r.ops, r.asked) || "the same"} <button onClick={() => { setTried(null); setOps(r.id, null); }}>Back to what was asked</button></p>}
      {r.ops.map((op, n) => {
        const i = full(op);
        if (op.action === "remove") return <p key={n}>Takes out {i.name}.</p>;
        return (
          <fieldset key={n}>
            <legend>{op.action === "add" ? "New" : "Change"}: {i.name}</legend>
            <div className="nums">
              <NumberField label="X" value={i.x} min={0} max={5000} onSave={(v) => editItem(n, "x", v)} />
              <NumberField label="Y" value={i.y} min={0} max={5000} onSave={(v) => editItem(n, "y", v)} />
              <NumberField label="Width" value={i.w} min={1} max={5000} onSave={(v) => editItem(n, "w", v)} />
              <NumberField label="Depth" value={i.d} min={1} max={5000} onSave={(v) => editItem(n, "d", v)} />
              <NumberField label="Height" value={i.h} min={0} max={300} onSave={(v) => editItem(n, "h", v)} />
            </div>
          </fieldset>
        );
      })}
      <div className="row2">
        <label>The desk may <select value={pin} onChange={(e) => update((d) => { const pins = { ...d.pins }; if (e.target.value) pins[r.id] = e.target.value as "in" | "out"; else delete pins[r.id]; return { ...d, pins }; })}>
          <option value="">decide on it</option><option value="in">never drop it</option><option value="out">never take it</option>
        </select></label>
        <button onClick={() => update((d) => ({ ...d, selection: d.selection.filter((x) => x !== r.id), project: { ...d.project, requests: d.project.requests.filter((q) => q.id !== r.id) } }))}>Withdraw request</button>
      </div>
    </div>
  );
}

const ADDABLE = KINDS.filter((k) => k !== "field" && k !== "lane");

function NewRequest({ desk, update, onOpen }: Pick<Props, "desk" | "update" | "onOpen">) {
  const [show, setShow] = useState(false);
  const [f, setF] = useState({ from: "Event management", title: "", kind: "structure" as Kind, use: "" as Use });
  const [wrong, setWrong] = useState("");
  const add = () => {
    const p = desk.project;
    if (p.requests.length >= 10) { setWrong("Ten requests can be open at once. Decide or withdraw one first."); return; }
    if (!f.title.trim()) { setWrong("Give it a title, for example Second press cabin."); return; }
    if (f.kind === "tent" && !f.use) { setWrong("A tent needs a use, because the use sets how many people it holds."); return; }
    const taken = new Set([...p.requests.map((r) => r.id), ...p.plan.map((i) => i.id), ...p.requests.flatMap((r) => r.ops.map((o) => (o.action === "add" ? o.item.id : o.id)))]);
    let n = 1;
    while (taken.has(`NEW-${n}`)) n++;
    const id = `NEW-${n}`;
    const item: Item = { id, name: f.title.trim().slice(0, 60), kind: f.kind, use: f.use, x: Math.round(p.brief.siteW * 0.7), y: Math.round(p.brief.siteD * 0.86), w: 20, d: 20, h: 10 };
    const r: Request = { id, from: f.from.trim().slice(0, 40) || "Not named", title: item.name, priority: "Should", ops: [{ action: "add", item }] };
    update((d) => ({ ...d, selection: [...d.selection, id], project: { ...d.project, requests: [...d.project.requests, r] } }));
    setF({ ...f, title: "" });
    setWrong("");
    setShow(false);
    onOpen(id);
  };
  if (!show) return <p className="pad"><button onClick={() => setShow(true)}>Add a request</button></p>;
  return (
    <form className="detail" onSubmit={(e) => { e.preventDefault(); add(); }}>
      <h3>New request</h3>
      <div className="nums wide">
        <div className="field"><label htmlFor="nf">From</label><input id="nf" value={f.from} maxLength={40} onChange={(e) => setF({ ...f, from: e.target.value })} /></div>
        <div className="field"><label htmlFor="nt">Title</label><input id="nt" value={f.title} maxLength={60} onChange={(e) => setF({ ...f, title: e.target.value })} /></div>
        <div className="field"><label htmlFor="nk">Kind</label><select id="nk" value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value as Kind })}>{ADDABLE.map((k) => <option key={k}>{k}</option>)}</select></div>
        <div className="field"><label htmlFor="nu">Use</label><select id="nu" value={f.use} onChange={(e) => setF({ ...f, use: e.target.value as Use })}><option value="">none</option>{USES.map((k) => <option key={k}>{k}</option>)}</select></div>
      </div>
      {wrong && <p className="wrong" role="alert">{wrong}</p>}
      <div className="row2"><button className="primary" type="submit">Put it on the plan</button><button type="button" onClick={() => setShow(false)}>Cancel</button></div>
      <p className="quiet">It starts as a 20 x 20 ft box in the south of the site. Drag it, or type its place and size.</p>
    </form>
  );
}
