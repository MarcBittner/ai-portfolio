import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

type Note = { id: string; lane: string; text: string; source: number; by: string };
type Board = {
  lines: string[]; notes: Note[]; rejected: { reply: string; reason: string }[]; blocked: string[]; gaps: string[]; truncated: number; ms: number;
  source: { kind: string; tier?: string; label?: string; modelNotes?: number; version?: string; failure?: string };
  cost: { inputTokens: number; outputTokens: number; measured: boolean; rows: { model: string; perBoard: number; per1000: number }[] };
};
type Config = { lanes: string[]; titles: Record<string, string>; versions: Record<string, string>; samples: { id: string; name: string; brief: string }[] };
type Score = { accuracy: number; version: string; perLane: { lane: string; total: number; recall: number; precision: number | null }[] };
type Gate = { current: Score; candidate: Score; ship: boolean; regressions: string[]; cases: number };
type Stats = Record<string, number>;

const pct = (x: number | null) => (x === null ? "-" : `${Math.round(x * 100)}%`);
const get = <T,>(url: string, body?: unknown): Promise<T> =>
  fetch(url, body === undefined ? undefined : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) }).then(async (r) => {
    const d = await r.json();
    if (!r.ok) throw new Error(d.error ?? "request failed");
    return d as T;
  });

function App() {
  const [config, setConfig] = useState<Config>();
  const [sample, setSample] = useState("onboarding");
  const [brief, setBrief] = useState("");
  const [board, setBoard] = useState<Board>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [shown, setShown] = useState<number>();
  const [candidate, setCandidate] = useState("v2");
  const [gate, setGate] = useState<Gate>();
  const [stats, setStats] = useState<Stats>();

  const build = async (text: string, live: boolean) => {
    setBusy(true); setError(""); setShown(undefined);
    try {
      setBoard(await get<Board>("/api/board", { brief: text, live }));
      setStats(await get<Stats>("/api/stats"));
    } catch (e) { setError((e as Error).message); }
    setBusy(false);
  };
  const pick = (id: string, c = config) => {
    const s = c!.samples.find((x) => x.id === id)!;
    setSample(id); setBrief(s.brief); void build(s.brief, false);
  };
  useEffect(() => { void get<Config>("/api/config").then((c) => { setConfig(c); pick("onboarding", c); }); }, []);
  useEffect(() => { void get<Gate>(`/api/scorecard?candidate=${candidate}`).then(setGate); }, [candidate]);

  const move = async (id: string, lane: string) => {
    setBoard((b) => b && { ...b, notes: b.notes.map((n) => (n.id === id ? { ...n, lane } : n)) });
    setStats(await get<Stats>("/api/correction", {}));
  };
  if (!config) return <main>Loading…</main>;
  const src = board?.source;

  return (
    <main>
      <h1>Brief to Board</h1>
      <p>Paste a product brief and get a planning board. Every note points back to the line it came from, the quality of each change is gated before it ships, and each board has a price.</p>
      <h2>1. The brief</h2>
      <div className="row">
        {config.samples.map((s) => <button key={s.id} className={sample === s.id ? "on" : ""} onClick={() => pick(s.id)}>{s.name}</button>)}
      </div>
      <textarea aria-label="Product brief" value={brief} onChange={(e) => { setBrief(e.target.value); setSample(""); }} />
      <div className="row">
        <button className="primary" disabled={busy} onClick={() => build(brief, true)}>{busy ? "Working…" : "Build with live model"}</button>
        <button disabled={busy} onClick={() => build(brief, false)}>Build instantly (rules)</button>
        <span className="muted">The live model is a small free one and can take up to a minute.</span>
      </div>
      {error && <div className="flag bad">{error}</div>}

      {board && src && <>
        <h2>2. The board</h2>
        <p className="muted" data-testid="source">
          {src.kind === "model" ? `Live model (${src.label || src.tier}) wrote ${src.modelNotes} of ${board.notes.length} notes; code wrote the rest.` : `Rules organizer ${src.version}, no model call.`}
          {src.failure ? ` Live model unavailable (${src.failure}), so the rules board is shown.` : ""} {(board.ms / 1000).toFixed(1)} s.
          {board.truncated ? ` ${board.truncated} extra lines were left off.` : ""}
        </p>
        {board.blocked.map((l) => <div className="flag bad" key={l}><b>Blocked, not sent to the model:</b> “{l}” reads as an instruction to the assistant.</div>)}
        {board.gaps.length > 0 && <div className="flag"><b>This brief is not ready to build from.</b> {board.gaps.join(" ")}</div>}
        {shown !== undefined && <div className="source"><b>Line {shown} of the brief:</b> “{board.lines[shown - 1]}”</div>}
        <div className="canvas">
          {config.lanes.map((lane) => (
            <div className="lane" key={lane}>
              <h3>{config.titles[lane]}</h3>
              {board.notes.filter((n) => n.lane === lane).map((n) => (
                <div className={`note ${n.lane}`} key={n.id}>
                  {n.text}
                  <small>
                    <button onClick={() => setShown(n.source)}>line {n.source}{n.by === "model" ? " · AI" : ""}</button>
                    <select aria-label={`Move note ${n.source}`} value={n.lane} onChange={(e) => move(n.id, e.target.value)}>
                      {config.lanes.map((l) => <option key={l} value={l}>{config.titles[l]}</option>)}
                    </select>
                  </small>
                </div>
              ))}
            </div>
          ))}
        </div>
        {board.rejected.length > 0 && <details className="flag"><summary>{board.rejected.length} model rows rejected by code</summary>{board.rejected.map((r, i) => <p key={i}><code>{r.reply}</code>: {r.reason}</p>)}</details>}

        <h2>3. Cost of this board</h2>
        <table>
          <thead><tr><th>Priced as</th><th>Per board</th><th>Per 1,000 boards</th></tr></thead>
          <tbody>{board.cost.rows.map((r) => <tr key={r.model}><td>{r.model}</td><td>${r.perBoard.toFixed(5)}</td><td>${r.per1000.toFixed(2)}</td></tr>)}</tbody>
        </table>
        <p className="muted">{board.cost.inputTokens} input and {board.cost.outputTokens} output tokens ({board.cost.measured ? "reported by the model" : "estimated"}), at assumed list prices. This demo itself runs on a free model.</p>
      </>}

      <h2>4. Should this change ship?</h2>
      <div className="row">
        {["v2", "v3"].map((v) => <button key={v} className={candidate === v ? "on" : ""} onClick={() => setCandidate(v)}>{v}: {config.versions[v].replace("candidate: ", "")}</button>)}
      </div>
      {gate && <>
        <div className={`flag ${gate.ship ? "good" : "bad"}`} data-testid="gate">
          <b>{gate.ship ? "Ship" : "Blocked"}: {gate.candidate.version} against {gate.current.version}.</b> Overall {pct(gate.current.accuracy)} → {pct(gate.candidate.accuracy)} on {gate.cases} hand-labelled lines. {gate.regressions.join("; ")}
        </div>
        <table>
          <thead><tr><th>Column</th><th>Lines</th><th>{gate.current.version} recall</th><th>{gate.candidate.version} recall</th><th>{gate.candidate.version} precision</th></tr></thead>
          <tbody>{gate.candidate.perLane.map((l, i) => <tr key={l.lane}><td>{config.titles[l.lane]}</td><td>{l.total}</td><td>{pct(gate.current.perLane[i].recall)}</td><td>{pct(l.recall)}</td><td>{pct(l.precision)}</td></tr>)}</tbody>
        </table>
        <p className="muted">This scores the rules organizer, which is repeatable and free to run on every change. The cues and test lines were written together, so read it as a regression guard, not as accuracy on unseen briefs.</p>
      </>}

      <h2>5. What the team would watch</h2>
      {stats && <table><tbody>
        <tr><td>Boards built since restart</td><td>{stats.boards}</td></tr>
        <tr><td>Built by the live model</td><td>{stats.liveBoards}</td></tr>
        <tr><td>Fell back to rules</td><td>{stats.fallbacks}</td></tr>
        <tr><td>Model rows rejected as unsupported</td><td>{stats.rejected}</td></tr>
        <tr><td>Planted instructions blocked</td><td>{stats.blocked}</td></tr>
        <tr><td>Notes moved by a person</td><td>{stats.corrections}</td></tr>
      </tbody></table>}
      <p className="muted"><a href="https://github.com/MarcBittner/ai-portfolio/tree/main/projects/brief-to-board-assistant#technical-details">How it works (technical details)</a></p>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
