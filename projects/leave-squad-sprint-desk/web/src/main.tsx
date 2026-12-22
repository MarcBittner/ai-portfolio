import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { Board, headline } from "./headline";
import "./style.css";

type Replay = { design: string; changed: number; rows: { id: string; leaveStart: string; hoursWorked: number; weeksRequested: number; recorded: string; replayed: string; ruleUsed: string }[] };
type Draft = { source: string; text: string; rejected: string | null };

async function call<T>(url: string, method = "GET"): Promise<T> {
  const res = await fetch(url, { method });
  if (!res.ok) throw new Error(`${res.status} from ${url}`);
  return res.json() as Promise<T>;
}

function App() {
  const [board, setBoard] = useState<Board>();
  const [replay, setReplay] = useState<Replay>();
  const [draft, setDraft] = useState<Draft>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const fail = (e: Error) => setError(e.message);
  useEffect(() => { call<Board>("/api/sprint").then(setBoard, fail); }, []);
  const act = (url: string) => call<Board>(url, "POST").then((b) => { setBoard(b); setDraft(undefined); setError(""); }, fail);

  if (!board) return <main>{error || "Loading the sprint..."}</main>;
  const crossing = board.stories.filter((l) => l.crosses.length > 0);

  return (
    <main>
      <header>
        <div>
          <h1>Leave and accommodations squad, sprint {board.sprint}</h1>
          <p>Day {board.day} of {board.length}. {board.pointsDone} points done. All data is invented.</p>
        </div>
        <button onClick={() => { setReplay(undefined); act("/api/reset"); }}>Reset sample data</button>
      </header>
      <p className={board.pointsAtRisk ? "headline bad" : "headline ok"} data-testid="headline">{headline(board)}</p>
      {error && <p className="bad">{error}</p>}

      <section>
        <h2>Delivery: what ships and what is in the way</h2>
        <table>
          <thead><tr><th>Story</th><th>Domain</th><th>Owner</th><th>Pts</th><th>Status</th><th>Action</th></tr></thead>
          <tbody>
            {board.stories.map(({ story: s, atRisk, why }) => (
              <tr key={s.id} data-id={s.id} className={atRisk ? "risk" : ""}>
                <td><b>{s.id}</b> {s.title}{atRisk && <small>At risk: {s.blocker ?? why}</small>}</td>
                <td>{s.domain}</td>
                <td>
                  <select aria-label={`Owner of ${s.id}`} value={s.owner} onChange={(e) => act(`/api/stories/${s.id}/assign/${e.target.value}`)}>
                    {board.team.map((t) => <option key={t.name}>{t.name}</option>)}
                  </select>
                </td>
                <td>{s.points}</td>
                <td>{s.status}</td>
                <td>
                  {s.unblock && <button onClick={() => act(`/api/stories/${s.id}/unblock`)}>{s.unblock}</button>}
                  {atRisk && <button className="quiet" onClick={() => act(`/api/stories/${s.id}/defer`)}>Move to next sprint</button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section>
        <h2>Architecture: domain boundaries</h2>
        <p>Each domain writes only its own tables. Domains: {board.domains.join(", ")}.</p>
        {crossing.length === 0 ? <p className="ok">No story writes into another domain.</p> : crossing.map(({ story: s, crosses }) => (
          <p key={s.id} className="bad">
            <b>{s.id}</b> ({s.domain}) writes <code>{crosses.join(", ")}</code>, which it does not own.{" "}
            {s.event && <button onClick={() => act(`/api/stories/${s.id}/event`)}>Publish {s.event} instead</button>}
          </p>
        ))}
        <h2>Architecture: prove the data pattern for LV-201</h2>
        <p>A state changes its paid-leave rule on 2027-01-01. Replay recorded cases against each design.</p>
        <button onClick={() => call<Replay>("/api/replay/overwrite").then(setReplay, fail)}>Replay: overwrite the rule</button>
        <button onClick={() => call<Replay>("/api/replay/versioned").then(setReplay, fail)}>Replay: effective-dated versions</button>
        {replay && (
          <>
            <p className={replay.changed ? "bad" : "ok"} data-testid="replay-result">
              {replay.changed ? `${replay.changed} past decisions would change. Do not ship this design.` : "Every past decision is reproduced. Safe to ship."}
            </p>
            <table>
              <thead><tr><th>Case</th><th>Leave starts</th><th>Hours worked</th><th>Weeks asked</th><th>Recorded</th><th>Replayed</th><th>Rule used</th></tr></thead>
              <tbody>
                {replay.rows.map((r) => (
                  <tr key={r.id} className={r.recorded === r.replayed ? "" : "risk"}>
                    <td>{r.id}</td><td>{r.leaveStart}</td><td>{r.hoursWorked}</td><td>{r.weeksRequested}</td><td>{r.recorded}</td><td>{r.replayed}</td><td>{r.ruleUsed}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}
      </section>

      <section>
        <h2>Team: is each person growing this sprint?</h2>
        <table>
          <thead><tr><th>Engineer</th><th>Growth goal</th><th>Load / time left</th><th>This sprint</th></tr></thead>
          <tbody>
            {board.team.map((t) => (
              <tr key={t.name} data-engineer={t.name}>
                <td>{t.name}</td>
                <td>{t.goal}</td>
                <td className={t.assigned > t.capacity ? "bad" : ""}>{t.assigned} / {t.capacity} pts</td>
                <td>
                  {t.goalCovered ? <span className="ok">Has a story that stretches it</span> : <span className="bad">Nothing for this goal</span>}
                  {t.suggestStory && <button onClick={() => act(`/api/stories/${t.suggestStory}/assign/${t.name}`)}>Give {t.suggestStory} to {t.name}</button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section>
        <h2>Update for Product</h2>
        <button disabled={busy} onClick={() => { setBusy(true); call<Draft>("/api/update", "POST").then(setDraft, fail).finally(() => setBusy(false)); }}>
          {busy ? "Writing..." : "Draft the update with AI"}
        </button>
        {draft && (
          <div data-testid="draft">
            <p className="note">
              {draft.source === "model"
                ? "Written by a language model. Checked: every at-risk story is named and no unknown story appears. Read it before sending."
                : `Plain template from the board, because ${draft.rejected}.`}
            </p>
            <blockquote>{draft.text}</blockquote>
          </div>
        )}
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
