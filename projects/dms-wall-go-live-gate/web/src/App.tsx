import { useCallback, useEffect, useRef, useState } from "react";
import { call } from "./api";
import { Exports } from "./Exports";
import { Findings, Matrix } from "./Matrix";
import { Repairs } from "./Repairs";
import { TicketPanel } from "./TicketPanel";
import { TracePanel } from "./TracePanel";
import type { Change, Files, Limits, Report, Sample } from "./types";
import { limit } from "./view";

export interface Tried { title: string; changes: Change[]; before: Files }
interface Firm { id: string; name: string; stage: string; files: Files; report?: Report; tried: Tried[]; error?: string }
export interface Picked { person: string; doc: string; docs: string[] }

const toRepairs = () => document.getElementById("repairs")?.scrollIntoView({ behavior: "smooth", block: "start" });

const BADGE = { go: "Go", part: "Part", hold: "Hold" };

export function App() {
  const [firms, setFirms] = useState<Firm[]>([]);
  const [current, setCurrent] = useState("");
  const [names, setNames] = useState<string[]>([]);
  const [pct, setPct] = useState("5");
  const [hours, setHours] = useState("4");
  const [picked, setPicked] = useState<Picked>();
  const [writing, setWriting] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const run = useRef(0);
  const [opened, setOpened] = useState(0);

  const limits: Limits = { missing_pct: limit(pct, 0, 100) ?? 5, wall_hours: limit(hours, 0.1, 720) ?? 4 };
  const firm = firms.find((f) => f.id === current);
  const patch = (id: string, change: Partial<Firm>) => setFirms((all) => all.map((f) => (f.id === id ? { ...f, ...change } : f)));

  const checkAll = useCallback(async (all: Firm[], l: Limits) => {
    const mine = ++run.current;
    const reports = await Promise.all(all.map((f) => call<Report>("/api/check", { files: f.files, ...l }).then(
      (report) => ({ report, error: undefined }), (e: Error) => ({ report: f.report, error: e.message }))));
    // A slower, older answer must not replace a newer one, nor a repair made in the meantime.
    if (mine === run.current) setFirms((now) => now.map((f) => {
      const i = all.findIndex((x) => x.id === f.id && x.files === f.files);
      return i < 0 ? f : { ...f, ...reports[i] };
    }));
  }, []);

  const load = useCallback(async () => {
    setBusy(true);
    setError("");
    try {
      const d = await call<{ samples: Sample[]; limits: Limits; file_names: string[] }>("/api/samples");
      const fresh = d.samples.map((s) => ({ ...s, tried: [] }));
      setFirms(fresh);
      setNames(d.file_names);
      setCurrent(fresh[0].id);
      setPicked(undefined);
      setWriting(false);
      setPct(String(d.limits.missing_pct));
      setHours(String(d.limits.wall_hours));
      await checkAll(fresh, d.limits);
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy(false);
  }, [checkAll]);
  useEffect(() => void load(), [load]);

  const latest = useRef(firms);
  latest.current = firms;
  const touched = useRef(false);
  useEffect(() => {
    if (!touched.current) return;
    const t = setTimeout(() => void checkAll(latest.current, { missing_pct: limits.missing_pct, wall_hours: limits.wall_hours }), 250);
    return () => clearTimeout(t);
  }, [limits.missing_pct, limits.wall_hours, checkAll]);

  async function attempt(work: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy(false);
  }

  const repair = (fix: string) => attempt(async () => {
    if (!firm) return;
    const d = await call<{ files: Files; changes: Change[]; fix: { title: string }; report: Report }>("/api/repair", { files: firm.files, fix, ...limits });
    patch(firm.id, { files: d.files, report: d.report, tried: [...firm.tried, { title: d.fix.title, changes: d.changes, before: firm.files }] });
    setWriting(false);
  });

  const undo = () => attempt(async () => {
    const last = firm?.tried.at(-1);
    if (!firm || !last) return;
    const report = await call<Report>("/api/check", { files: last.before, ...limits });
    patch(firm.id, { files: last.before, report, tried: firm.tried.slice(0, -1) });
    setWriting(false);
  });

  const open = async (files: Files, name: string, stage: string, pick?: { person: string; doc: string }) => {
    const report = await call<Report>("/api/check", { files, ...limits });
    const own: Firm = { id: "own", name, stage, files, report, tried: [] };
    setFirms((all) => [...all.filter((f) => f.id !== "own"), own]);
    setCurrent("own");
    setWriting(false);
    setPicked(pick && { ...pick, docs: [pick.doc] });
    setOpened((n) => n + 1);
    setError("");
  };

  const pick = (p: Picked) => { setPicked(p); setWriting(false); setOpened((n) => n + 1); };
  const r = firm?.report;
  const first = r?.findings[0]?.example;
  return (
    <main>
      <header>
        <div>
          <h1>Wall check before go-live</h1>
          <p>For the person who signs off a law firm's library launch. It compares who <b>may open</b> each document in the document management system (DMS) with who <b>can find</b> it in the library.</p>
        </div>
        <button className="quiet" disabled={busy} onClick={() => { touched.current = false; void load(); }}>Reset sample data</button>
      </header>

      <nav aria-label="Firms">
        {firms.map((f) => (
          <button key={f.id} className={`firm ${f.id === current ? "on" : ""}`} aria-pressed={f.id === current}
            onClick={() => { setCurrent(f.id); setPicked(undefined); setWriting(false); setError(""); }}>
            <span><b>{f.name}</b><small>{f.stage}</small></span>
            {f.report && <i className={`badge ${f.report.verdict.state}`}>{BADGE[f.report.verdict.state]}</i>}
          </button>
        ))}
      </nav>

      {error && <p role="alert">{error}</p>}
      {firm?.error && <p role="alert">{firm.error}</p>}
      {!firms.length && !error && <p>Reading the exports…</p>}

      {firm && r && (
        <>
          <section className={`verdict ${r.verdict.state}`} aria-live="polite">
            <div>
              <h2>{r.verdict.title}</h2>
              <p>{r.verdict.reason}</p>
              {(first || r.plan.length > 0) && (
                <div className="next">
                  {first && <button onClick={() => pick({ ...first, docs: [first.doc] })}>See why, on one document</button>}
                  <button onClick={toRepairs}>Go to the repairs</button>
                </div>
              )}
            </div>
            <div className="limits">
              <label>Missing access you accept (%)
                <input type="number" min="0" max="100" step="1" value={pct} aria-invalid={limit(pct, 0, 100) === null}
                  onChange={(e) => { touched.current = true; setPct(e.target.value); }} />
                {limit(pct, 0, 100) === null && <small>Enter 0 to 100. Using {limits.missing_pct} for now.</small>}
              </label>
              <label>New wall must arrive within (hours)
                <input type="number" min="0.1" max="720" step="1" value={hours} aria-invalid={limit(hours, 0.1, 720) === null}
                  onChange={(e) => { touched.current = true; setHours(e.target.value); }} />
                {limit(hours, 0.1, 720) === null && <small>Enter 0.1 to 720. Using {limits.wall_hours} for now.</small>}
              </label>
            </div>
          </section>

          <ul className="gates">
            {r.gates.map((g) => (
              <li key={g.id} className={g.ok ? "pass" : "fail"}>
                <i>{g.ok ? "Pass" : "Fail"}</i>
                <div><b>{g.label}</b><span>{g.detail}</span></div>
              </li>
            ))}
          </ul>
          {r.notes.map((n) => <p key={n} className="note">{n}</p>)}

          <Matrix report={r} picked={picked} onPick={pick} />
          {picked && <TracePanel key={opened} files={firm.files} picked={picked} names={r.names} writing={writing}
            onDoc={(doc) => { setPicked({ ...picked, doc }); setWriting(false); }} onTicket={() => setWriting(true)} />}
          {picked && writing && <TicketPanel key={`${firm.id}|${picked.person}|${picked.doc}`} files={firm.files} picked={picked}
            onOpen={(t) => attempt(() => open(t.files, "Reproduction", `${t.rows_after} rows from a ticket`, { person: t.person, doc: t.doc }))} />}
          <Repairs report={r} tried={firm.tried} busy={busy} onRepair={repair} onUndo={undo} />
          <Findings report={r} onPick={pick} />
        </>
      )}
      {firm && <Exports key={firm.id} files={firm.files} names={names}
        onCheck={(files) => open(files, "Your exports", "Edited or uploaded by you")} />}
      <footer>
        The three firms, their people and their matters are invented. Repairs are tried on a copy of the exports. Nothing is sent to a firm's systems, and the server keeps nothing you load.
      </footer>
    </main>
  );
}
