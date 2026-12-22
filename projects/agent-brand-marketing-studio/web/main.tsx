import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  CHANNELS, IDEA_STATUSES, REJECT_REASONS, VERSIONS,
  type Agent, type Channel, type Draft, type Idea, type Listing, type Stat, type Version,
} from "../src/shared";
import "./styles.css";

interface State {
  agents: Agent[]; listings: Listing[]; drafts: Draft[]; versions: Stat[];
  reasons: { version: Version; reason: string; count: number }[]; ideas: Idea[];
}

async function api<T>(path: string, data?: unknown): Promise<T> {
  const res = await fetch(path, data === undefined ? {} : { method: "POST", body: JSON.stringify(data) });
  const out = await res.json();
  if (!res.ok) throw new Error(out.error);
  return out as T;
}

const pct = (n: number, of: number) => (of ? `${Math.round((100 * n) / of)}%` : "-");

function App() {
  const [state, setState] = useState<State>();
  const [tab, setTab] = useState<"create" | "results">("create");
  const [listingId, setListing] = useState("alder");
  const [channel, setChannel] = useState<Channel>("social");
  const [version, setVersion] = useState<Version>("v2");
  const [draft, setDraft] = useState<Draft>();
  const [copy, setCopy] = useState<Record<string, string>>({});
  const [reason, setReason] = useState<string>(REJECT_REASONS[0]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = () => api<State>("/api/state").then(setState);
  const run = async (work: () => Promise<void>) => {
    setBusy(true); setError("");
    try { await work(); await load(); } catch (e) { setError((e as Error).message); }
    setBusy(false);
  };
  useEffect(() => { void run(async () => {}); }, []);
  const show = (d: Draft) => { setDraft(d); setCopy(d.copy); };

  if (!state) return <p className="pad">{error || "Loading…"}</p>;
  const listing = state.listings.find((l) => l.id === listingId)!;
  const agent = state.agents.find((a) => a.id === listing.agentId)!;
  const open = draft?.status === "review";

  return (
    <>
      <header>
        <h1>Listing marketing in the agent's own voice</h1>
        <p>Draft it from the agent's brand, check it, let the agent decide, then measure which prompt earns approval. Agents and homes are invented.</p>
        <nav>
          <button className={tab === "create" ? "on" : ""} onClick={() => setTab("create")}>Create</button>
          <button className={tab === "results" ? "on" : ""} onClick={() => setTab("results")}>Results and decisions</button>
          <button onClick={() => run(async () => { await api("/api/reset", {}); setDraft(undefined); })}>Reset sample data</button>
        </nav>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      {tab === "create" ? (
        <main className="cols">
          <section>
            <h2>Brief</h2>
            <label>Listing
              <select value={listingId} onChange={(e) => { setListing(e.target.value); setDraft(undefined); }}>
                {state.listings.map((l) => <option key={l.id} value={l.id}>{l.address}</option>)}
              </select>
            </label>
            <label>Channel
              <select value={channel} onChange={(e) => setChannel(e.target.value as Channel)}>
                {Object.entries(CHANNELS).map(([k, c]) => <option key={k} value={k}>{c.label}</option>)}
              </select>
            </label>
            <label>Prompt version
              <select value={version} onChange={(e) => setVersion(e.target.value as Version)}>
                {Object.entries(VERSIONS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select>
            </label>
            <button className="primary" disabled={busy} onClick={() => { setDraft(undefined); void run(async () => show(await api<Draft>("/api/drafts", { listingId, channel, version }))); }}>
              {busy ? "Working…" : "Generate draft"}
            </button>
            <p className="muted">A model draft can take up to a minute.</p>
            <h3>{agent.name}, {listing.neighborhood}</h3>
            <p>{agent.voice}</p>
            <p className="muted">{agent.story}</p>
            <p>Says: {agent.phrases.join(", ")}<br />Never says: {agent.never.join(", ")}</p>
            <p className="muted">${listing.price.toLocaleString("en-US")} · {listing.beds} bed · {listing.baths} bath · {listing.sqft} sq ft · {listing.features.join(", ")} · Open house {listing.openHouse}</p>
          </section>
          <section>
            <h2>Draft</h2>
            {!draft ? <p className="muted">Press Generate draft.</p> : (
              <>
                <p><span className={`pill ${draft.status}`}>{draft.status === "review" ? "Waiting for the agent" : draft.status}</span> {draft.address} · {CHANNELS[draft.channel].label} · {draft.version}</p>
                <p className="muted">Written by: {draft.writer}</p>
                {Object.entries(CHANNELS[draft.channel].fields).map(([f, label]) => (
                  <label key={f}>{label} <span className="muted">{(copy[f] ?? "").length}/{(CHANNELS[draft.channel].limits as Record<string, number>)[f]}</span>
                    <textarea rows={f === "body" ? 10 : f === "caption" ? 6 : 2} value={copy[f] ?? ""} disabled={!open} onChange={(e) => setCopy({ ...copy, [f]: e.target.value })} />
                  </label>
                ))}
                {open && (
                  <div className="row">
                    <button className="primary" disabled={busy} onClick={() => run(async () => show(await api<Draft>(`/api/drafts/${draft.id}/review`, { action: "approve", copy })))}>Approve</button>
                    <select aria-label="Reject reason" value={reason} onChange={(e) => setReason(e.target.value)}>
                      {REJECT_REASONS.map((r) => <option key={r}>{r}</option>)}
                    </select>
                    <button disabled={busy} onClick={() => run(async () => show(await api<Draft>(`/api/drafts/${draft.id}/review`, { action: "reject", reason })))}>Reject</button>
                  </div>
                )}
              </>
            )}
          </section>
          <section>
            <h2>Quality checks</h2>
            {!draft ? <p className="muted">Every draft is checked before the agent sees it.</p> : (
              <>
                <ul className="checks">
                  {draft.checks.map((c) => <li key={c.id} className={c.ok ? "ok" : "bad"}><b>{c.ok ? "Pass" : "Fail"}: {c.label}</b><span>{c.detail}</span></li>)}
                </ul>
                <h3>What the workflow did</h3>
                <ol>{draft.steps.map((s, i) => <li key={i}><b>{s.name}.</b> {s.detail}</li>)}</ol>
              </>
            )}
          </section>
        </main>
      ) : (
        <main>
          <section>
            <h2>Is the new prompt earning its place?</h2>
            <p className="muted">Starts with an invented review history. Your own drafts and decisions are added to it.</p>
            <div className="scroll">
              <table>
                <thead><tr><th>Prompt version</th><th>Drafted</th><th>Passed checks first time</th><th>Approved as written</th><th>Approved after edit</th><th>Rejected</th><th>Waiting</th></tr></thead>
                <tbody>
                  {state.versions.map((v) => {
                    const done = v.drafted - v.waiting;
                    return (
                      <tr key={v.version}>
                        <th>{VERSIONS[v.version]}</th><td>{v.drafted}</td><td>{pct(v.firstPass, v.drafted)}</td>
                        <td>{pct(v.asWritten, done)}</td><td>{pct(v.edited, done)}</td><td>{pct(v.rejected, done)}</td><td>{v.waiting}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <h3>Why agents reject drafts</h3>
            <div className="scroll">
              <table>
                <thead><tr><th>Reason</th><th>v1</th><th>v2</th></tr></thead>
                <tbody>
                  {REJECT_REASONS.filter((r) => state.reasons.some((x) => x.reason === r)).map((r) => (
                    <tr key={r}><th>{r}</th>{(["v1", "v2"] as const).map((v) => <td key={v}>{state.reasons.find((x) => x.reason === r && x.version === v)?.count ?? 0}</td>)}</tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <section>
            <h2>What to build next</h2>
            <p className="muted">Decide with Product and Design before writing code. Each idea carries its evidence.</p>
            {state.ideas.map((i) => <IdeaRow key={i.id} idea={i} save={(status, note) => run(async () => { await api(`/api/ideas/${i.id}`, { status, note }); })} />)}
          </section>
        </main>
      )}
    </>
  );
}

function IdeaRow({ idea, save }: { idea: Idea; save: (status: string, note: string) => void }) {
  const [status, setStatus] = useState<string>(idea.status);
  const [note, setNote] = useState(idea.note);
  return (
    <div className="idea">
      <b>{idea.title}</b>
      <span className="muted">{idea.evidence}</span>
      <div className="row">
        <select aria-label="Decision" value={status} onChange={(e) => setStatus(e.target.value)}>{IDEA_STATUSES.map((s) => <option key={s}>{s}</option>)}</select>
        <input aria-label="Question or reason" placeholder="Question to answer, or reason" maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} />
        <button onClick={() => save(status, note)}>Save decision</button>
      </div>
      {idea.status !== "Undecided" && <span>Saved: <b>{idea.status}</b>{idea.note && `. ${idea.note}`}</span>}
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
