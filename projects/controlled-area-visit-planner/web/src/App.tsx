import { useEffect, useMemo, useRef, useState } from "react";
import Detail from "./Detail";
import Editors from "./Editors";
import { when } from "./engine";
import type { World } from "./engine";
import { HOURS, VERDICT, orders, parseWorld, review } from "./io";
import type { Row, Verdict } from "./io";
import Plan from "./Plan";
import { NEWS, sample } from "./sample";

const KEY = "visit-plan-1";
function stored(): World {
  try { const s = localStorage.getItem(KEY); if (s) return parseWorld(s); } catch { /* an unreadable copy is dropped */ }
  return sample();
}
const STYLE: Record<Verdict, string> = { go: "ok", change: "warn", no: "bad" };
export const Tag = ({ r }: { r: Row }) => <span className={`tag ${STYLE[r.verdict]}`}>{VERDICT[r.what][r.verdict]}</span>;
export function save(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}
const firstHour = (r?: Row) => Math.max(0, HOURS.findIndex((h) => h >= (r?.found[0]?.from ?? r?.from ?? 0)));
const pick = (rows: Row[]) => rows.find((r) => r.what === "visit" && r.found.some((f) => f.glass)) ?? rows.find((r) => r.verdict !== "go") ?? rows[0];

export default function App() {
  const [w, setW] = useState<World>(stored);
  const [past, setPast] = useState<World[]>([]);
  const rows = useMemo(() => review(w), [w]);
  const [sel, setSel] = useState(() => pick(rows)?.id ?? "");
  const current = rows.find((r) => r.id === sel) ?? rows[0];
  const [hour, setHour] = useState(() => firstHour(pick(rows)));
  const [diff, setDiff] = useState(""), [paper, setPaper] = useState(false), [copied, setCopied] = useState("");
  const map = useRef<HTMLElement>(null), sheet = useRef<HTMLElement>(null);

  useEffect(() => { try { localStorage.setItem(KEY, JSON.stringify(w)); } catch { /* private mode */ } }, [w]);

  function change(next: World, what: string, choose?: string) {
    const after = review(next), before = new Map(rows.map((r) => [r.id, r]));
    const moved = after.flatMap((r) => { const b = before.get(r.id); return b && b.verdict !== r.verdict ? [`${r.name}: ${VERDICT[b.what][b.verdict]} → ${VERDICT[r.what][r.verdict]}`] : []; });
    setPast((p) => [...p.slice(-29), w]); setW(next); setCopied("");
    setDiff(`${what} ${moved.length ? `${moved.join(". ")}.` : "No other answer changes."}`);
    if (choose) { setSel(choose); setHour(firstHour(after.find((r) => r.id === choose))); }
  }
  const undo = () => { setW(past[past.length - 1]); setPast(past.slice(0, -1)); setDiff("The last change is undone."); };
  const reset = () => { const s = sample(), r = pick(review(s)); setW(s); setPast([]); setSel(r.id); setHour(firstHour(r)); setPaper(false); setDiff("The sample week is back."); };
  const choose = (r: Row) => { setSel(r.id); setHour(firstHour(r)); if (window.innerWidth < 900) map.current?.scrollIntoView({ behavior: "smooth" }); };

  const visits = rows.filter((r) => r.what === "visit"), go = visits.filter((r) => r.verdict === "go").length, wait = visits.length - go, open = rows.filter((r) => r.what === "item" && r.verdict !== "go").length;
  const t = HOURS[hour], text = paper ? orders(w, rows) : "";
  return (
    <main>
      <div className="bar"><strong>Controlled area visit planner</strong><div className="btns"><button onClick={undo} disabled={!past.length}>Undo</button><button onClick={reset}>Reset sample data</button></div></div>
      <h1>Who comes in this week, and what would they see?</h1>
      <p className="lead">For the head of security of a plant that is still being built. A badge check asks who may enter a room. This planner walks each visitor's way in, hour by hour, past the export-controlled hardware that is out and the doors that have no reader yet.</p>
      <section className="answer">
        <div><h2>{visits.length ? `${go} of ${visits.length} visits can go ahead. ${wait ? `${wait} must change first.` : "None has to change."}` : "No visit is planned."} {open ? `${open} ${open === 1 ? "piece" : "pieces"} of hardware would stand behind an open door.` : "All hardware is behind closed doors."}</h2>
          <div className="btns"><button className="main" onClick={() => { setPaper(true); setCopied(""); setTimeout(() => sheet.current?.scrollIntoView({ behavior: "smooth" }), 40); }}>Write the week's orders</button></div></div>
        <div className="news"><p>What changed this morning?</p><div className="btns">{NEWS.map((n) => <button key={n.id} disabled={!["D16", "D4"].every((id) => w.doors.some((d) => d.id === id)) || !w.items.some((i) => i.id === "payload")} onClick={() => { const next = n.apply(w); if (JSON.stringify(next) === JSON.stringify(w)) setDiff("That is already in the plan."); else change(next, n.short); }}>{n.text}</button>)}</div></div>
      </section>
      <p className={diff ? "diff" : "diff empty"} role="status">{diff}</p>

      <div className="cols">
        <section ref={map} className="anchor">
          <div className="bar"><h2>{when(t)}</h2><div className="btns"><button aria-label="One hour earlier" disabled={hour === 0} onClick={() => setHour(hour - 1)}>Earlier</button><button aria-label="One hour later" disabled={hour === HOURS.length - 1} onClick={() => setHour(hour + 1)}>Later</button></div></div>
          <input type="range" min={0} max={HOURS.length - 1} value={hour} aria-label="Hour of the week" aria-valuetext={when(t)} onChange={(e) => setHour(Number(e.target.value))} />
          <Plan w={w} t={t} visitId={current?.what === "visit" ? current.id : undefined} itemId={current?.what === "item" ? current.id : undefined} found={current?.found ?? []} />
          <p className="key"><span><i style={{ background: "#f6e3d3" }} />controlled area</span><span><i style={{ background: "#262338" }} />hardware</span><span><i className="dot" style={{ background: "#1b7a4b" }} />reader works</span><span><i className="dot" style={{ background: "#e0661a" }} />open frame</span><span><i className="dot" style={{ background: "#77748c" }} />shut by the builders</span><span><i className="dot" style={{ background: "#2f55b8" }} />guard</span><span><i style={{ background: "#39a0c9" }} />glass</span></p>
        </section>
        <section><h2>The week</h2>
          <ul className="week">{rows.map((r) => <li key={r.id}><button className={r.id === current?.id ? "row sel" : "row"} aria-pressed={r.id === current?.id} onClick={() => choose(r)}><span className="small">{r.time}{r.what === "item" ? ", hardware" : ""}</span><b>{r.name}</b><Tag r={r} /></button></li>)}</ul>
          {!rows.length && <p>Nothing is planned. Add a visit below.</p>}
        </section>
      </div>
      {current && <Detail key={current.id} w={w} r={current} take={(next, what) => change(next, what)} remove={() => { change({ ...w, visits: w.visits.filter((v) => v.id !== current.id), items: w.items.filter((i) => i.id !== current.id) }, `${current.name} is taken out of the week.`); setSel(""); }} />}

      {paper && <section ref={sheet} className="anchor"><h2>Orders for guards and escorts</h2><p className="small">They follow the plan above as it changes. Anything not cleared is written as a stop.</p><pre>{text}</pre>
        <div className="btns"><button onClick={() => { const done = (ok: boolean) => setCopied(ok ? "Copied." : "The browser refused. Select the text instead."); navigator.clipboard ? navigator.clipboard.writeText(text).then(() => done(true), () => done(false)) : done(false); }}>Copy the orders</button><button onClick={() => save("orders-for-the-week.txt", text)}>Download the orders</button><button onClick={() => setPaper(false)}>Close the orders</button><span role="status">{copied}</span></div></section>}
      <Editors w={w} change={change} />
      <p className="small">The plant, the people and the hardware are invented. What you enter stays in this browser. The planner applies the licences you enter. It does not decide whether a licence is needed or whether an exception fits: that is for export counsel.</p>
    </main>
  );
}
