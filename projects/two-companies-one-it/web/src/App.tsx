import { useCallback, useEffect, useRef, useState } from "react";
import { call } from "./api";
import { Decisions } from "./Decisions";
import { Detail } from "./Detail";
import { Evidence } from "./Evidence";
import { Memo } from "./Memo";
import { Order } from "./Order";
import { SideBySide } from "./SideBySide";
import type { Overview, Patch, System, Workspace } from "./types";
import { applyPatch, fmt, usd } from "./view";

const KEY = "two-companies-one-it";

function saved(): Workspace | null {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? "null");
  } catch {
    return null;
  }
}

function save(ws: Workspace) {
  try {
    localStorage.setItem(KEY, JSON.stringify(ws));
  } catch {
    // A full or blocked store only costs the reader the memory between visits.
  }
}

export type Commit = (next: Workspace | Patch) => Promise<boolean>;

export function App() {
  const [ws, setWs] = useState<Workspace | null>(null);
  const [view, setView] = useState<Overview | null>(null);
  const [past, setPast] = useState<Workspace[]>([]);
  const [error, setError] = useState("");
  const [open, setOpen] = useState<string | System | null>(null);
  const turn = useRef(0);

  const load = useCallback(async (next: Workspace, before: Workspace | null) => {
    const mine = ++turn.current;
    try {
      const plan = await call<Overview>("/api/plan", { workspace: next });
      if (mine !== turn.current) return false;
      setWs(next);
      setView(plan);
      setError("");
      save(next);
      if (before) setPast((p) => [...p.slice(-19), before]);
      return true;
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
      return false;
    }
  }, []);

  const reset = useCallback(async (before: Workspace | null) => {
    try {
      await load(await call<Workspace>("/api/sample"), before);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [load]);

  useEffect(() => {
    (async () => {
      const mine = saved();
      if (!mine || !(await load(mine, null))) await reset(null);
    })();
  }, [load, reset]);

  if (!ws || !view)
    return (
      <main className="wait">
        <p>{error || "Working out the plan…"}</p>
        {error && <button onClick={() => reset(null)}>Try again</button>}
      </main>
    );

  const commit: Commit = (next) => load("as_of" in next ? next : applyPatch(ws, next as Patch), ws);
  const undo = async () => {
    const back = past[past.length - 1];
    if (back && (await load(back, null))) setPast((p) => p.slice(0, -1));
  };
  const s = view.summary;

  return (
    <main>
      <header>
        <div>
          <h1>Two companies, one IT</h1>
          <p>
            {ws.name_b} joined {ws.name_a}, so almost every job has two tools. Decide which survives, and send each notice
            letter only when no clinic will lose a tool it still uses.
          </p>
        </div>
        <div className="actions">
          <button onClick={undo} disabled={!past.length}>Undo</button>
          <button onClick={() => reset(ws)}>Reset sample data</button>
        </div>
      </header>

      {error && <p className="error" role="alert">{error}</p>}
      {view.notes.map((n) => <p className="note" key={n}>{n}</p>)}

      <Decisions ws={ws} view={view} commit={commit} open={setOpen} />

      <dl className="totals">
        <div>
          <dt>IT cost per person, a year</dt>
          <dd>{usd(s.per_person_before)} now, {usd(s.per_person_after)} after</dd>
        </div>
        <div>
          <dt>Renewals this plan avoids</dt>
          <dd>{usd(s.avoided)}</dd>
        </div>
        <div>
          <dt>Paid for retired tools and outside help</dt>
          <dd>{usd(s.waste)}</dd>
        </div>
        <div className={s.clinic_days ? "bad" : ""}>
          <dt>Site-days without a tool</dt>
          <dd>{s.clinic_days.toLocaleString("en-US")}</dd>
        </div>
        <div>
          <dt>Last old tool off</dt>
          <dd>{s.last_off ? fmt(s.last_off) : "All off"}</dd>
        </div>
      </dl>

      <Order ws={ws} view={view} commit={commit} open={setOpen} />
      <SideBySide ws={ws} view={view} commit={commit} open={setOpen} />
      <Evidence ws={ws} commit={commit} />
      <Memo ws={ws} />

      <footer>
        Both companies, their people and their contracts are invented. Your version stays in this browser. The rules cover
        contracts, work and access. They are not legal advice.
      </footer>
      {open && (
        <Detail key={typeof open === "string" ? open : open.id} ws={ws} view={view} target={open} commit={commit}
          error={error} close={() => { setOpen(null); setError(""); }} />
      )}
    </main>
  );
}
