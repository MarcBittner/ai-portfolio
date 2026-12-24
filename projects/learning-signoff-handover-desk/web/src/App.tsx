import { useCallback, useEffect, useRef, useState } from "react";
import { call, messages } from "./api";
import { CellPanel } from "./CellPanel";
import { Piece } from "./Piece";
import { Log, Reader } from "./Tools";
import type { Board, Moved, Outcome, Row, Sample, Settings, Stage } from "./types";
import { STATE } from "./view";
import { Hours, Matrix } from "./Week";

interface Saved { rows: Row[]; settings: Settings; own: boolean }
interface Change { title: string; outcome?: Outcome; changes: string[]; before: Row[] }
type Focus = { group: string; stage: Stage } | undefined;
const KEY = "signoff-desk";

function stored(): Saved | undefined {
  try {
    const s = JSON.parse(sessionStorage.getItem(KEY) ?? "null");
    return Array.isArray(s?.rows) && s.settings ? s : undefined;
  } catch {
    return undefined;
  }
}

function keep(s: Saved | undefined) {
  try {
    if (s) sessionStorage.setItem(KEY, JSON.stringify(s));
    else sessionStorage.removeItem(KEY);
  } catch { /* private mode: the page still works, it only forgets on reload */ }
}

export function App() {
  const [sample, setSample] = useState<Sample>();
  const [data, setData] = useState<Saved>();
  const [board, setBoard] = useState<Board>();
  const [tab, setTab] = useState<"week" | "reader" | "log">("week");
  const [focus, setFocus] = useState<Focus>();
  const [piece, setPiece] = useState<string>();
  const [change, setChange] = useState<Change>();
  const [error, setError] = useState<string[]>([]);
  const [copied, setCopied] = useState(false);
  const latest = useRef(0);

  const compute = useCallback(async (next: Saved) => {
    const turn = ++latest.current;
    setData(next);
    try {
      const b = await call<Board>("/api/board", { rows: next.rows, settings: next.settings });
      if (turn !== latest.current) return;
      setBoard(b);
      setError([]);
      keep(next);
    } catch (e) {
      if (turn === latest.current) setError(messages(e));
    }
  }, []);

  const start = useCallback(async (fresh: boolean) => {
    if (fresh) keep(undefined);
    setError([]);
    try {
      const s = await call<Sample>("/api/sample");
      setSample(s);
      const saved = stored();
      setChange(undefined);
      setPiece(undefined);
      setFocus(saved?.own ? undefined : { group: s.guide.trap_group, stage: s.guide.trap_stage });
      await compute(saved ?? { rows: s.rows, settings: s.settings, own: false });
    } catch (e) {
      setError(messages(e));
    }
  }, [compute]);
  useEffect(() => void start(false), [start]);

  const toWork = (id = "work") => setTimeout(() => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" }), 60);
  const select = (group: string, stage: Stage) => { setPiece(undefined); setFocus({ group, stage }); toWork(); };
  const open = (id: string) => { setChange(undefined); setPiece(id); toWork(); };

  if (!sample || !data || !board) {
    return <main>{error.length ? <p role="alert">{error.join(" ")} <button onClick={() => start(false)}>Try again</button></p> : <p>Loading the week…</p>}</main>;
  }
  const { rows, settings } = data;

  function moved(m: Moved, title: string) {
    latest.current++;
    setChange({ title, outcome: m.outcome, changes: m.changes, before: rows });
    const next = { ...data!, rows: m.rows };
    setData(next);
    setBoard(m.board);
    keep(next);
    setPiece(undefined);
    toWork("changed");
  }

  const row = rows.find((r) => r.work_id === piece && r.status === "due" && !r.second_flags);
  const cell = focus && board.cells[focus.group]?.[focus.stage];
  const text = (id: string) => (data.own ? undefined : sample.documents[id]);
  const names = (flags: string[]) => (flags.length ? flags.map((f) => sample.standard[f].name.toLowerCase()).join(", ") : "nothing");
  const waiting = (id: string) => rows.some((r) => r.work_id === id && !r.second_flags);

  return (
    <main>
      <header>
        <div>
          <h1>Learning sign-off handover desk</h1>
          <p>Your team now drafts learning content with AI. Which team leads can sign it off without you this week, and where do your own hours go?</p>
        </div>
        <button className="quiet" onClick={() => { setTab("week"); start(true); }}>Reset sample data</button>
      </header>
      <nav aria-label="Screens">
        {([["week", "This week"], ["reader", "Check a document"], ["log", "Your log and standard"]] as const).map(([k, n]) =>
          <button key={k} className="tab" aria-current={tab === k ? "page" : undefined} onClick={() => setTab(k)}>{n}</button>)}
      </nav>
      {error.length > 0 && <p role="alert">{error.join(" ")} <button className="quiet" onClick={() => compute(data)}>Try again</button></p>}

      {tab === "reader" && <Reader sample={sample} critical={settings.critical} />}
      {tab === "log" && <Log sample={sample} rows={rows} settings={settings} onSettings={(s) => compute({ ...data, settings: s })}
        onImport={async (r) => { await compute({ ...data, rows: r, own: true }); setFocus(undefined); setPiece(undefined); setChange(undefined); setTab("week"); }} />}
      {tab === "week" && <>
        <section className="verdict">
          <p className="headline">{board.headline}</p>
          {board.trap && <p>{board.trap}</p>}
        </section>
        {!data.own && (
          <ol className="steps">
            <li><button className="link" disabled={!waiting(sample.guide.sample_piece)} onClick={() => open(sample.guide.sample_piece)}>Open {sample.guide.sample_piece}</button>, a sample from a lead you trust. Read it, keep the findings, record.</li>
            <li>See the sign-off come back to you and pieces start to wait.</li>
            <li><button className="link" disabled={!waiting(sample.guide.recovery_piece)} onClick={() => open(sample.guide.recovery_piece)}>Open {sample.guide.recovery_piece}</button>, the last read before another lead is released. Record it and get time back.</li>
          </ol>
        )}
        <div className="layout">
          <div>
            <section className="panel">
              <div className="row between"><h2>Who can sign off alone</h2>{board.as_of && <small>Log up to {board.as_of}, last eight weeks</small>}</div>
              {board.groups.length ? <Matrix board={board} sample={sample} selected={focus} onSelect={select} /> : <p>The log is empty.</p>}
              <ul className="legend">
                {(["solo", "paired", "hold", "unproven"] as const).map((s) => <li key={s}><span className={`tag ${s}`}>{STATE[s].name}</span> {STATE[s].means}</li>)}
              </ul>
            </section>
            {change && !row && (
              <section className="panel change" id="changed" role="status">
                <h2>{change.title}</h2>
                {change.outcome && <p>You found: {names(change.outcome.second_flags)}. The lead had flagged: {names(change.outcome.lead_flags)}. {change.outcome.missed.length ? <b>The lead missed: {names(change.outcome.missed)}.</b> : <b>The lead missed nothing.</b>}{change.outcome.false_alarms.length > 0 && ` Flagged without need: ${names(change.outcome.false_alarms)}.`}</p>}
                {change.changes.length ? <ul>{change.changes.map((c) => <li key={c}>{c}</li>)}</ul> : <p>No sign-off changed.</p>}
                <button className="quiet" onClick={() => { compute({ ...data, rows: change.before }); setChange(undefined); }}>Undo</button>
              </section>
            )}
            {row ? (
              <Piece key={row.work_id} row={row} text={text(row.work_id)} sample={sample} critical={settings.critical} onClose={() => setPiece(undefined)}
                onRecord={async (flags) => {
                  const m = await call<Moved>("/api/record", { rows, settings, work_id: row.work_id, flags });
                  setFocus({ group: row.group, stage: row.stage });
                  moved(m, `Your read of ${row.work_id} is recorded`);
                }} />
            ) : cell && (
              <CellPanel key={cell.group + cell.stage} cell={cell} rows={rows} settings={settings} sample={sample}
                has={(id) => !!text(id)} onOpen={open} onMoved={(m) => moved(m, "The practice result is recorded")} />
            )}
            <section className="panel">
              <h2>Line for the sponsor</h2>
              <p>{board.sponsor || "Nothing to report yet."}</p>
              <button className="quiet" onClick={async () => {
                try { await navigator.clipboard.writeText(board.sponsor); setCopied(true); setTimeout(() => setCopied(false), 2000); }
                catch { setError(["The browser did not allow copying. Select the text instead."]); }
              }}>{copied ? "Copied" : "Copy"}</button>
            </section>
          </div>
          <Hours board={board} sample={sample} settings={settings} onSettings={(s) => compute({ ...data, settings: s })} onOpen={open} onSelect={select} />
        </div>
      </>}
      <footer>
        All groups, pieces and figures are invented. {sample.model ? "A language model adds findings, code checks its quotes." : "No language model is connected: the rules read alone."} Your log stays in this browser tab. <a href="/docs">API</a>
      </footer>
    </main>
  );
}
