import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import type { Slice, VisitRow } from "../src/rules.ts";

type View = Slice & { value: number; met: boolean };
type State = {
  sites: { id: string; name: string; pilot: boolean }[];
  slices: View[];
  totals: { events: number; repeats: number; missing: number; wrong: number; unflagged: number };
  problems: VisitRow[];
  decisions: string[];
  update: string;
};

const PROBLEM: Record<string, string> = {
  missing: "Not in study record",
  wrong_day: "Wrong day",
  cancelled_still_listed: "Cancelled, still listed",
  unflagged: "Outside window, no warning",
};

function status(s: View) {
  if (s.decision === "stop") return "Stopped";
  if (s.decision === "keep") return "Kept";
  if (s.stage === "discovery") return "Discovery";
  return s.scope === "all" ? "All sites" : s.scope === "pilot" ? "Pilot" : "Building";
}

const day = (d: number | null | undefined) => (d === undefined ? "none" : d === null ? "cancelled" : `day ${d}`);

function SliceCard({ s, send }: { s: View; send: (body: object) => void }) {
  const [reason, setReason] = useState("");
  const [target, setTarget] = useState(String(s.target));
  useEffect(() => setTarget(String(s.target)), [s.target]);
  const open = s.decision !== "stop";
  const unit = s.id === "writeback" ? "" : "%";
  return (
    <section className="detail">
      <h2>{s.title}</h2>
      <p>{s.question}</p>
      <h3>Done means</h3>
      {s.done.map((d, i) => (
        <label key={d.text} className="check">
          <input type="checkbox" checked={d.checked} disabled={s.scope !== "none" || !open || s.stage === "discovery"}
            onChange={(e) => send({ type: "check", index: i, checked: e.target.checked })} />
          {d.text}
        </label>
      ))}
      <h3>How we know it worked</h3>
      <p>{s.metric}</p>
      <div className="measure">
        <div className={s.met ? "good" : "bad"}>
          <b>{s.id === "writeback" ? "1 of 4" : `${s.value}%`}</b>
          <span>{s.scope === "none" && s.id !== "writeback" ? "today, before release" : s.scope === "pilot" ? "at the pilot site" : "measured"}</span>
        </div>
        <div>
          <b>{s.atLeast ? "≥" : "≤"} {s.target}{unit}</b>
          <span>{s.scope === "none" ? "target, set before release" : "target, locked at release"}</span>
        </div>
      </div>
      {s.stage === "delivery" && s.scope === "none" && open && (
        <div className="row">
          <input aria-label="Success target" type="number" value={target} onChange={(e) => setTarget(e.target.value)} />
          <button onClick={() => send({ type: "target", target: Number(target) })}>Set target</button>
        </div>
      )}
      {s.stage === "delivery" && (
        <div className="row">
          <button className="primary" disabled={s.scope !== "none"} onClick={() => send({ type: "release", scope: "pilot" })}>Release to pilot site</button>
          <button className="primary" disabled={s.scope !== "pilot"} onClick={() => send({ type: "release", scope: "all" })}>Roll out to all sites</button>
          {s.id === "changes" && s.scope !== "none" && s.ordering === "arrival" && (
            <button className="warn" onClick={() => send({ type: "order_by_version" })}>Change: order by site version number</button>
          )}
        </div>
      )}
      {!s.decision && (
        <div className="row">
          <input className="grow" aria-label="Reason" placeholder="Why, in one line" value={reason} onChange={(e) => setReason(e.target.value)} />
          <button onClick={() => send({ type: "decide", decision: "keep", reason })}>Keep</button>
          <button onClick={() => send({ type: "decide", decision: "stop", reason })}>Stop</button>
        </div>
      )}
    </section>
  );
}

function App() {
  const [state, setState] = useState<State | null>(null);
  const [selected, setSelected] = useState("changes");
  const [tab, setTab] = useState("visits");
  const [error, setError] = useState("");

  async function call(path: string, body?: object, method = "POST") {
    setError("");
    try {
      const res = await fetch(path, { method, body: body ? JSON.stringify(body) : undefined });
      const data = await res.json();
      if (res.ok) setState(data);
      else setError(data.message ?? data.error);
    } catch {
      setError("The server did not answer. Try again in a moment.");
    }
  }
  useEffect(() => void call("/api/state", undefined, "GET"), []);
  if (!state) return <main>{error || "Loading…"}</main>;
  const slice = state.slices.find((s) => s.id === selected)!;
  const name = (id: string) => state.sites.find((s) => s.id === id)!.name;

  return (
    <main>
      <header>
        <div>
          <h1>Visit scheduling sync for research sites</h1>
          <p>Ship it in thin slices. Set what success means first, then check the site's own bookings.</p>
        </div>
        <button onClick={() => call("/api/reset")}>Reset sample data</button>
      </header>
      <div className="totals">
        <div><b>{state.totals.missing}</b><span>visits missing from the study record</span></div>
        <div><b>{state.totals.wrong}</b><span>visits on the wrong day or cancelled</span></div>
        <div><b>{state.totals.unflagged}</b><span>out-of-window visits with no warning</span></div>
        <div><b>{state.totals.events}</b><span>site messages, {state.totals.repeats} of them repeats</span></div>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="board">
        <nav>
          {state.slices.map((s) => (
            <button key={s.id} className={s.id === selected ? "card on" : "card"} onClick={() => { setSelected(s.id); setError(""); }}>
              <strong>{s.title}</strong>
              <span className={`pill ${status(s).replace(" ", "")}`}>{status(s)}</span>
              <small>{s.stage === "discovery" ? "No date until we know more" : `Promised ${s.promised}${s.forecast !== s.promised ? `, now ${s.forecast}` : ""}`}</small>
            </button>
          ))}
        </nav>
        <SliceCard key={slice.id} s={slice} send={(body) => call(`/api/slices/${slice.id}`, body)} />
      </div>
      <div className="tabs">
        {[["visits", "Site calendar vs study record"], ["log", "Decision log"], ["update", "Update for leadership"]].map(([id, label]) => (
          <button key={id} className={tab === id ? "on" : ""} onClick={() => setTab(id)}>{label}</button>
        ))}
      </div>
      {tab === "visits" && (
        <div className="scroll">
          <table>
            <thead><tr><th>Visit</th><th>Participant</th><th>Site</th><th>Site calendar</th><th>Study record</th><th>Allowed days</th><th>Problem</th></tr></thead>
            <tbody>
              {state.problems.map((r) => (
                <tr key={r.visit}>
                  <td>{r.visit}</td><td>{r.participant}</td><td>{name(r.site)}</td><td>{day(r.siteDay)}</td><td>{day(r.studyDay)}</td>
                  <td>{r.windowFrom} to {r.windowTo}</td>
                  <td className={r.problem ? "bad" : "good"}>{r.problem ? PROBLEM[r.problem] : "Warning shown"}</td>
                </tr>
              ))}
              {state.problems.length === 0 && <tr><td colSpan={7}>The study record matches every site calendar.</td></tr>}
            </tbody>
          </table>
        </div>
      )}
      {tab === "log" && <ol className="log">{state.decisions.map((d, i) => <li key={i}>{d}</li>)}</ol>}
      {tab === "update" && <pre>{state.update}</pre>}
      <footer>Sites, participants and discovery notes are invented.</footer>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
