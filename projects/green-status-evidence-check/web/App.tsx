import { useCallback, useEffect, useRef, useState } from "react";
import { longDate } from "../src/format.js";
import type { Forecast } from "../src/forecast.js";
import type { Note } from "../src/note.js";
import type { Claim, metrics } from "../src/review.js";
import type { Item, Milestone, Status, Verdict } from "../src/types.js";

type Row = Forecast & Pick<Milestone, "id" | "team" | "name" | "date" | "reported"> & {
  metrics: ReturnType<typeof metrics>;
  changes: string[];
};
type Detail = Row & {
  platformSlipped: boolean;
  platform?: Milestone["platform"];
  items: Item[];
  claims: Claim[];
  valueLost: number;
  value: number;
  tried?: number;
};

const VERDICT: Record<Verdict, string> = { on_track: "On track", at_risk: "At risk", miss: "Will miss" };
const TONE: Record<Status | Verdict, string> = { green: "good", yellow: "warn", red: "bad", on_track: "good", at_risk: "warn", miss: "bad" };
const Tag = ({ tone, children }: { tone: Status | Verdict; children: string }) => <span className={`tag ${TONE[tone]}`}>{children}</span>;

async function call<T>(path: string, body?: unknown, method = body === undefined ? "GET" : "POST"): Promise<T> {
  const res = await fetch(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error);
  return data;
}

function headline(rows: Row[]): string {
  const wrong = rows.filter((r) => r.reported.status === "green" && r.verdict !== "on_track");
  if (!wrong.length) return "Every green report is backed by the records.";
  const r = wrong[0];
  return `${r.team} reports green. The records give it ${r.chance} chances in 100 of making "${r.name}".`;
}

export function App() {
  const [rows, setRows] = useState<Row[]>([]);
  const [open, setOpen] = useState<Detail>();
  const [note, setNote] = useState<Note>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const detail = useRef<HTMLElement>(null);

  const load = useCallback(async () => setRows((await call<{ rows: Row[] }>("/api/review")).rows), []);
  useEffect(() => { load().catch((e) => setError(e.message)); }, [load]);
  useEffect(() => { detail.current?.scrollIntoView({ behavior: "smooth" }); }, [open?.id]);

  async function run(work: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const show = (d: Detail) => { setOpen(d); setNote(undefined); return load(); };
  const act = (action: string, body: unknown = {}) =>
    run(async () => show(await call<Detail>(`/api/milestones/${open!.id}/${action}`, body)));

  return (
    <main>
      <header>
        <p className="eyebrow">Monday delivery review · 11 January 2027 · invented data</p>
        <button className="quiet" disabled={busy} onClick={() => run(async () => {
          await call("/api/reset", {});
          setOpen(undefined);
          setNote(undefined);
          await load();
        })}>Reset sample data</button>
      </header>
      <h1>{rows.length ? headline(rows) : "Loading the review…"}</h1>
      <p>Each status is recalculated from tickets, releases and defects. "On track" means 85 of 100 simulated runs make the date.</p>

      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Team and date</th><th>Team says</th><th>Records say</th><th></th>
              <th>Cycle time</th><th>Predictability</th><th>Change failure rate</th><th>Escaped defects</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id} className={open?.id === r.id ? "current" : ""}>
                <td><strong>{r.team}</strong><br />{r.name}<br /><span className="muted">{longDate(r.date)}</span></td>
                <td><Tag tone={r.reported.status}>{r.reported.status}</Tag></td>
                <td><Tag tone={r.verdict}>{VERDICT[r.verdict]}</Tag><br /><span className="muted">{r.chance} in 100</span></td>
                <td>
                  <button disabled={busy} onClick={() => run(async () => show(await call<Detail>(`/api/milestones/${r.id}`)))}>
                    Check {r.team}
                  </button>
                </td>
                <td>{r.metrics.cycleDays} days</td>
                <td>{r.metrics.predictability}%</td>
                <td>{Math.round((100 * r.metrics.failedDeploys) / r.metrics.deploys)}% <span className="muted">({r.metrics.failedDeploys}/{r.metrics.deploys})</span></td>
                <td>{r.metrics.escaped}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!open && error && <p className="error" role="alert">{error}</p>}

      {open && (
        <section ref={detail}>
          <h2>{open.team}: {open.name}, {longDate(open.date)}</h2>
          <p className="quote">The team says: "{open.reported.said}"</p>

          <div className="scroll">
            <table>
              <thead><tr><th>Claim</th><th>Report</th><th>What the records show</th></tr></thead>
              <tbody>
                {open.claims.map((c) => (
                  <tr key={c.claim}>
                    <td><Tag tone={c.holds ? "green" : "red"}>{c.holds ? "Holds" : "Does not hold"}</Tag><br />{c.claim}</td>
                    <td>{c.said}</td>
                    <td className="wide">{c.records}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className={`verdict ${TONE[open.verdict]}`} aria-live="polite">
            <strong>{VERDICT[open.verdict]}.</strong> {open.chance} of 100 runs make {longDate(open.date)}; 85 of 100 finish by {longDate(open.p85)}.
            {open.changes.length > 0 && ` This plan gives up ${open.valueLost} of ${open.value} value points for schools.`}
            {open.tried !== undefined && ` Smallest of ${open.tried} allowed cuts.`}
          </div>

          <div className="actions">
            <button disabled={busy} onClick={() => act("cut")}>Apply the smallest cut</button>
            {open.platform && (
              <button className="quiet" disabled={busy || open.platformSlipped} onClick={() => act("platform-slip")}>
                {open.platformSlipped ? `Platform date is now ${longDate(open.platform.slipped)}` : `Platform moves its date to ${longDate(open.platform.slipped)}`}
              </button>
            )}
            <button className="quiet" disabled={busy} onClick={() => run(async () => setNote(await call<Note>(`/api/milestones/${open.id}/note`, {})))}>
              Write escalation note
            </button>
          </div>
          {error && <p className="error" role="alert">{error}</p>}

          {note && (
            <article>
              <p className="eyebrow">{note.source === "model" ? "Written by a language model, then checked" : "Rule-based note, no model text"}</p>
              <pre>{note.text}</pre>
              <p className="muted">{note.checked}</p>
            </article>
          )}

          <h3>Remaining scope</h3>
          <div className="scroll">
            <table>
              <thead><tr><th>Item</th><th>Points</th><th>Type</th><th>In this release</th><th></th></tr></thead>
              <tbody>
                {open.items.map((i) => {
                  const changed = open.changes.includes(i.id);
                  const needs = i.needs.map((n) => open.items.find((x) => x.id === n)?.name).join(", ");
                  return (
                    <tr key={i.id}>
                      <td className="wide">
                        {changed && i.lean ? <><s>{i.name}</s><br />{i.lean.name}</> : i.name}
                        <span className="muted">
                          {needs && <><br />Needs: {needs}</>}
                          {i.platform && !(changed && i.lean) && <><br />Waits on Platform</>}
                          {i.addedAfterCommit && <><br />Added after commitment</>}
                        </span>
                      </td>
                      <td>{changed ? i.lean?.points ?? 0 : i.points}</td>
                      <td>{i.kind === "compliance" ? "Legal requirement" : i.kind === "core" ? "Core" : "Optional"}</td>
                      <td>{!changed ? "Yes" : i.lean ? "Smaller version" : "Deferred"}</td>
                      <td>
                        <button className="quiet" disabled={busy} onClick={() =>
                          act("plan", { changes: changed ? open.changes.filter((c) => c !== i.id) : [...open.changes, i.id] })}>
                          {changed ? "Put back" : i.lean ? "Use smaller version" : "Defer"}
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </main>
  );
}
