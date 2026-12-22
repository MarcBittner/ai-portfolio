import { useEffect, useState } from "react";
import type { Change, State } from "../../src/store.ts";

async function call(path: string, body?: unknown): Promise<State> {
  const res = await fetch(path, {
    method: body === undefined ? "GET" : "POST",
    headers: body === undefined ? {} : { "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error ?? "Request failed");
  return data as State;
}

type Run = (path: string, body?: unknown) => void;

export function App() {
  const [state, setState] = useState<State | null>(null);
  const [open, setOpen] = useState(1);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const run: Run = (path, body) => {
    setBusy(true);
    setError("");
    call(path, body)
      .then(setState)
      .catch((e: Error) => setError(e.message))
      .finally(() => setBusy(false));
  };
  useEffect(() => run("/api/state"), []);

  if (!state) return <main>{error || "Loading..."}</main>;
  const { production: p } = state;
  const change = state.changes.find((c) => c.id === open)!;

  return (
    <main>
      <header>
        <div>
          <h1>Biomarker release desk</h1>
          <p>Every change to how home blood test results are read, from spec to live. Sample data, all invented.</p>
        </div>
        <button className="ghost" disabled={busy} onClick={() => run("/api/reset", {})}>
          Reset sample data
        </button>
      </header>

      <section className="tiles">
        <Tile label="Readings received" value={p.received} />
        <Tile label="Reported to members" value={p.reported} />
        <Tile label="Rejected" value={p.rejected} bad={p.rejected > 0} />
        <Tile label="Out of range" value={p.outOfRange} />
        <Tile label="Lab billing" value={`$${p.billed}`} />
      </section>
      {state.rejectedBy.map((r) => (
        <p className="alert" key={r.marker + r.reason}>
          In production now: {r.count} {r.marker} readings rejected. {r.reason}.
        </p>
      ))}

      <section>
        <h2>Changes</h2>
        <ul className="changes">
          {state.changes.map((c) => (
            <li key={c.id}>
              <button className={c.id === open ? "card on" : "card"} onClick={() => setOpen(c.id)}>
                <span className={`stage ${c.stage.split(" ")[0]}`}>{c.stage}</span>
                <strong>{c.title}</strong>
                <span className="dim">
                  {c.author} · {c.agent}
                </span>
              </button>
            </li>
          ))}
        </ul>
      </section>

      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
      <Detail key={`${change.id}-${change.draft}`} change={change} team={state.team.map((t) => t.name)} run={run} busy={busy} />

      <section>
        <h2>Team</h2>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Engineer</th>
                <th>Open changes</th>
                <th>Reviews they could take</th>
                <th>Tests passed at first review</th>
                <th>1:1 note</th>
              </tr>
            </thead>
            <tbody>
              {state.team.map((t) => (
                <tr key={t.name}>
                  <td>{t.name}</td>
                  <td>{t.open}</td>
                  <td>{t.reviewsWaiting}</td>
                  <td>{t.firstTry}</td>
                  <td>
                    <input
                      aria-label={`1:1 note for ${t.name}`}
                      key={t.note}
                      defaultValue={t.note}
                      placeholder="What to coach next"
                      maxLength={280}
                      onBlur={(e) => e.target.value !== t.note && run("/api/notes", { engineer: t.name, note: e.target.value })}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="dim">Team rules: tests before approval, nobody approves their own change, a clinician signs off anything that moves a flag.</p>
      </section>

      <section>
        <h2>Release log</h2>
        <ul className="log">
          {state.events.map((e, i) => (
            <li key={i}>
              <span className="dim">{new Date(e.at).toLocaleTimeString()}</span> {e.text}
            </li>
          ))}
        </ul>
        <button className="ghost" disabled={busy} onClick={() => run("/api/rollback", {})}>
          Roll back last release
        </button>
      </section>
    </main>
  );
}

function Tile({ label, value, bad }: { label: string; value: number | string; bad?: boolean }) {
  return (
    <div className={bad ? "tile bad" : "tile"}>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function Detail({ change: c, team, run, busy }: { change: Change; team: string[]; run: Run; busy: boolean }) {
  const [factor, setFactor] = useState(String(c.patch.addUnit?.factor ?? ""));
  const [offset, setOffset] = useState(String(c.patch.addUnit?.offset ?? ""));
  const [high, setHigh] = useState(String(c.patch.high ?? ""));
  const [reviewer, setReviewer] = useState("");
  const live = c.stage === "Live";
  const act = (name: string, body: unknown = {}) => run(`/api/changes/${c.id}/${name}`, body);

  return (
    <section className="detail">
      <h2>{c.title}</h2>
      <p>{c.spec}</p>
      <ol className="gates">
        {c.gates.map((g) => (
          <li key={g.id} className={g.passed ? "ok" : "no"}>
            <strong>{g.label}</strong>
            <span>{g.detail}</span>
          </li>
        ))}
      </ol>

      {!live && (c.patch.addUnit || c.patch.high !== undefined) && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            act("revise", c.patch.addUnit ? { factor: Number(factor), offset: Number(offset) } : { high: Number(high) });
          }}
        >
          <h3>Draft {c.draft}</h3>
          {c.patch.addUnit ? (
            <>
              <label>
                Factor <input type="number" step="any" required value={factor} onChange={(e) => setFactor(e.target.value)} />
              </label>
              <label>
                Offset <input type="number" step="any" required value={offset} onChange={(e) => setOffset(e.target.value)} />
              </label>
            </>
          ) : (
            <label>
              High above <input type="number" step="any" required value={high} onChange={(e) => setHigh(e.target.value)} />
            </label>
          )}
          <button disabled={busy}>Save new draft</button>
        </form>
      )}

      <h3>Tests from the spec</h3>
      <ul className="tests">
        {c.tests.map((t) => (
          <li key={t.name} className={t.passed ? "ok" : "no"}>
            {t.passed ? "Pass" : "Fail"}: {t.name}
            {!t.passed && <em> (got {t.got})</em>}
          </li>
        ))}
      </ul>

      {c.replay && (
        <>
          <h3>Replay on stored readings</h3>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th></th>
                  <th>Reported</th>
                  <th>Rejected</th>
                  <th>Duplicates dropped</th>
                  <th>Out of range</th>
                  <th>Lab billing</th>
                </tr>
              </thead>
              <tbody>
                {(["before", "after"] as const).map((side) => {
                  const r = c.replay![side];
                  return (
                    <tr key={side}>
                      <th>{side === "before" ? "Live rules" : "With this change"}</th>
                      <td>{r.reported}</td>
                      <td>{r.rejected}</td>
                      <td>{r.duplicates}</td>
                      <td>{r.outOfRange}</td>
                      <td>${r.billed}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {c.replay.flagChanges.length > 0 && (
            <p>
              <strong>{c.replay.flagChanges.length} reported results change flag</strong>, for example{" "}
              {c.replay.flagChanges
                .slice(0, 3)
                .map((f) => `${f.member} (${f.value}, ${f.from} to ${f.to})`)
                .join(", ")}
              .
            </p>
          )}
        </>
      )}

      {c.review && (
        <div className="review">
          <h3>Automated review ({c.review.by})</h3>
          <ul>
            {c.review.findings.map((f) => (
              <li key={f}>{f}</li>
            ))}
          </ul>
        </div>
      )}

      {!live && (
        <div className="actions">
          <button disabled={busy} onClick={() => act("review")}>
            Run automated review
          </button>
          <label>
            Reviewer{" "}
            <select value={reviewer} onChange={(e) => setReviewer(e.target.value)}>
              <option value="">Choose</option>
              {team.map((t) => (
                <option key={t}>{t}</option>
              ))}
            </select>
          </label>
          <button disabled={busy || !reviewer} onClick={() => act("approve", { reviewer })}>
            Approve
          </button>
          {!!c.replay?.flagChanges.length && (
            <button disabled={busy || !!c.clinicalBy} onClick={() => act("signoff")}>
              Record clinical sign-off
            </button>
          )}
          <button className="primary" disabled={busy || c.stage !== "Ready to deploy"} onClick={() => act("deploy")}>
            Deploy
          </button>
        </div>
      )}
      {live && <p className="dim">Live in release {c.release}. Approved by {c.approvedBy}.</p>}
    </section>
  );
}
