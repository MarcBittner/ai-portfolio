import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { percent, standing } from "./view";
import "./style.css";

type Change = { id: string; title: string; writtenBy: string; owner: string; reviewers: string[]; reviewersNeeded: number; sensitiveArea: string | null; holds: string[] };
type Commitment = { id: string; pod: string; title: string; outcome: string; needs: string[]; deferred: boolean; chance: number | null; likelyWeek: number | null; held: number; changes: Change[] };
type Person = { name: string; pod: string; senior: boolean; reviews: number; daysSinceOneOnOne: number; nightPages: number; flags: string[] };
type Board = { releaseWeeks: number; releaseChance: number; heldChanges: number; pods: { id: string; name: string; lead: string }[]; commitments: Commitment[]; people: Person[] };

function workspace() {
  const saved = localStorage.getItem("workspace");
  if (saved) return saved;
  const made = crypto.randomUUID?.() ?? `w-${Date.now()}-${Math.floor(Math.random() * 1e9)}`;
  localStorage.setItem("workspace", made);
  return made;
}

async function call<T>(path: string, body?: unknown, method = body ? "POST" : "GET"): Promise<T> {
  const res = await fetch(path, {
    method,
    headers: { "X-Workspace": workspace(), "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => null);
  if (!res.ok || !data) throw new Error(data?.message ?? "The server did not answer. Try again in a moment.");
  return data as T;
}

function App() {
  const [board, setBoard] = useState<Board | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");

  useEffect(() => {
    call<Board>("/api/board").then(setBoard, (e) => setError(e.message));
  }, []);

  async function act(path: string, body?: unknown) {
    setError("");
    setNote("");
    try {
      setBoard(await call<Board>(path, body, "POST"));
    } catch (e) {
      setError((e as Error).message);
    }
  }

  if (!board) return <main><p>{error || "Loading the release board..."}</p></main>;

  const title = (id: string) => board.commitments.find((c) => c.id === id)?.title ?? id;
  const podName = (id: string) => board.pods.find((p) => p.id === id)?.name ?? id;
  const chosen = board.commitments.find((c) => c.id === open);

  return (
    <main>
      <h1>Release 2027.1: will three pods ship what they promised?</h1>
      <p>ERP and CRM for project-based firms. {board.releaseWeeks} weeks to release. Agents write most changes; a person answers for each one.</p>
      <section className="cards">
        <div><strong data-testid="release-chance">{percent(board.releaseChance)}</strong>chance everything in scope ships on time</div>
        <div><strong data-testid="held">{board.heldChanges}</strong>changes held at the release gate</div>
        <div><strong>{board.people.filter((p) => p.flags.length).length}</strong>people who need their manager this week</div>
      </section>
      <p className="actions">
        <button onClick={async () => setNote((await call<{ text: string }>("/api/update")).text)}>Write release update</button>
        <button className="quiet" onClick={() => { setOpen(null); void act("/api/reset"); }}>Start over</button>
      </p>
      {note && <pre aria-label="Release update">{note}</pre>}
      {error && <p className="error" role="alert">{error}</p>}

      <h2>Commitments</h2>
      <div className="scroll">
        <table>
          <thead><tr><th>Promise</th><th>Pod</th><th>Waits on</th><th>On time</th><th>Likely done</th><th>Release gate</th><th>Scope</th></tr></thead>
          <tbody>
            {board.commitments.map((c) => (
              <tr key={c.id} className={c.deferred ? "deferred" : open === c.id ? "chosen" : ""}>
                <td><button className="link" onClick={() => setOpen(c.id)}>{c.title}</button><small>{c.outcome}</small></td>
                <td>{podName(c.pod)}</td>
                <td>{c.needs.map(title).join(", ") || "Nothing"}</td>
                <td>{c.chance === null ? "Next release" : <span className={`tag ${standing(c.chance).replace(" ", "-")}`}>{standing(c.chance)} {percent(c.chance)}</span>}</td>
                <td>{c.likelyWeek === null ? "-" : `Week ${c.likelyWeek}`}</td>
                <td>{c.held ? <span className="tag Will-miss">{c.held} held</span> : <span className="tag On-track">Clear</span>}</td>
                <td>
                  <button onClick={() => act(`/api/commitments/${c.id}/${c.deferred ? "restore" : "defer"}`)}>
                    {c.deferred ? "Bring back" : "Move out of release"}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {chosen && <Changes key={chosen.id} commitment={chosen} people={board.people} signOff={(id, reviewer) => act(`/api/changes/${id}/sign-off`, { reviewer })} />}

      <h2>Team health</h2>
      <div className="scroll">
        <table>
          <thead><tr><th>Person</th><th>Pod</th><th>Reviews this week</th><th>Days since one-on-one</th><th>Night pages</th><th>Needs attention</th></tr></thead>
          <tbody>
            {board.people.map((p) => (
              <tr key={p.name}>
                <td>{p.name}<small>{p.senior ? "Senior" : "Engineer"}</small></td>
                <td>{podName(p.pod)}</td>
                <td>{p.reviews}</td>
                <td>{p.daysSinceOneOnOne}</td>
                <td>{p.nightPages}</td>
                <td>{p.flags.join(", ") || "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </main>
  );
}

function Changes({ commitment, people, signOff }: { commitment: Commitment; people: Person[]; signOff: (id: string, reviewer: string) => void }) {
  const [reviewers, setReviewers] = useState<Record<string, string>>({});
  return (
    <section aria-label="Changes" ref={(el) => el?.scrollIntoView({ block: "nearest" })}>
      <h2>Changes in "{commitment.title}"</h2>
      {commitment.changes.map((c) => (
        <article key={c.id} className={c.holds.length ? "held" : ""}>
          <h3>{c.id} {c.title}</h3>
          <p>{c.writtenBy === "agent" ? `Written by an agent run by ${c.owner}` : `Written by ${c.owner}`}. Reviewed by {c.reviewers.join(" and ") || "nobody yet"}.</p>
          {c.holds.length === 0 ? <p className="tag On-track">Ready to release</p> : (
            <>
              <ul>{c.holds.map((h) => <li key={h}>{h}</li>)}</ul>
              <div className="actions">
                <select aria-label={`Reviewer for ${c.id}`} value={reviewers[c.id] ?? ""} onChange={(e) => setReviewers({ ...reviewers, [c.id]: e.target.value })}>
                  <option value="">Reviewer</option>
                  {people.map((p) => <option key={p.name} value={p.name}>{p.name} ({p.reviews} reviews this week)</option>)}
                </select>
                <button disabled={!reviewers[c.id]} onClick={() => signOff(c.id, reviewers[c.id])}>Sign off</button>
              </div>
            </>
          )}
        </article>
      ))}
    </section>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
