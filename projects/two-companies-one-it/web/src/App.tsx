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

function forget() {
  try {
    localStorage.removeItem(KEY);
  } catch {
    // Nothing was stored.
  }
}

/** A function gets the newest version, so a second click does not undo a first one that is still being worked out. */
export type Commit = (next: Workspace | Patch | ((newest: Workspace) => Patch)) => Promise<boolean>;

export function App() {
  const [ws, setWs] = useState<Workspace | null>(null);
  const [view, setView] = useState<Overview | null>(null);
  const [past, setPast] = useState<Workspace[]>([]);
  const [error, setError] = useState("");
  const [open, setOpen] = useState<string | System | null>(null);
  const [asked, setAsked] = useState("");
  const turn = useRef(0);
  const shown = useRef<Workspace | null>(null);
  const newest = useRef<Workspace | null>(null);

  const load = useCallback(async (next: Workspace, before: Workspace | null) => {
    const mine = ++turn.current;
    newest.current = next;
    try {
      const plan = await call<Overview>("/api/plan", { workspace: next });
      if (mine !== turn.current) return false;
      shown.current = next;
      setWs(next);
      setView(plan);
      setError("");
      if (before) save(next);
      if (before) setPast((p) => [...p.slice(-19), before]);
      return true;
    } catch (e) {
      if (mine === turn.current) {
        newest.current = shown.current;
        setError((e as Error).message);
      }
      return false;
    }
  }, []);

  const reset = useCallback(async (before: Workspace | null) => {
    try {
      if (await load(await call<Workspace>("/api/sample"), before)) forget();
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

  // On a phone "back" is how people close a full page, so an open tool is a step in the history.
  useEffect(() => {
    if (history.state?.tool) history.replaceState(null, "");
    const back = () => { setOpen(null); setError(""); };
    addEventListener("popstate", back);
    return () => removeEventListener("popstate", back);
  }, []);
  const openTool = (target: string | System) => {
    history.pushState({ tool: true }, "");
    setError("");
    setOpen(target);
  };
  const closeTool = () => { if (history.state?.tool) history.back(); else setOpen(null); };

  if (!ws || !view)
    return (
      <main className="wait">
        <p>{error || "Working out the plan…"}</p>
        {error && <button onClick={() => reset(null)}>Try again</button>}
      </main>
    );

  const commit: Commit = (next) => {
    const from = newest.current ?? ws;
    const change = typeof next === "function" ? next(from) : next;
    return load("as_of" in change ? change : applyPatch(from, change as Patch), ws);
  };
  const undo = async () => {
    const back = past[past.length - 1];
    if (back && (await load(back, null))) {
      save(back);
      setPast((p) => p.slice(0, -1));
    }
  };
  const s = view.summary;
  const firstWay = view.decisions.find((d) => d.kind === "trap" && d.urgent);
  const showFirst = () => {
    setAsked(firstWay!.system);
    document.querySelector(".decisions .trap")?.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <main>
      <header>
        <div>
          <h1>Two companies, one IT</h1>
          <p>
            For the head of IT after one clinic group buys another: which tool stays for each job, in what order the
            others go, and which notice letters are safe to send this week.
          </p>
          <p className="small">
            Invented example: {ws.name_b} joined {ws.name_a}.
            {!past.length && firstWay && (
              <> Start here: <button className="link" onClick={showFirst}>stop the {usd(firstWay.money)} renewal</button>.</>
            )}
          </p>
        </div>
        <div className="actions">
          <button onClick={undo} disabled={!past.length}>Undo</button>
          <button onClick={() => reset(ws)}>Reset sample data</button>
        </div>
      </header>

      {error && !open && (
        <p className="error top-error" role="alert">
          <span>{error} The plan below is unchanged.</span> <button onClick={() => setError("")}>Close</button>
        </p>
      )}
      {view.notes.map((n) => <p className="note" key={n}>{n}</p>)}

      <Decisions asked={asked} ask={setAsked} ws={ws} view={view} commit={commit} open={openTool} />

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

      <Order ws={ws} view={view} commit={commit} open={openTool} />
      <SideBySide ws={ws} view={view} commit={commit} open={openTool} />
      <Evidence ws={ws} commit={commit} />
      <Memo ws={ws} />

      <footer>
        Both companies, their people and their contracts are invented. Your version is kept in this browser and is sent to
        the server only to work out the plan. The rules cover contracts, work and access. They are not legal advice.
      </footer>
      {open && (
        <Detail key={typeof open === "string" ? open : open.id} ws={ws} view={view} target={open} commit={commit}
          error={error} close={closeTool} />
      )}
    </main>
  );
}
