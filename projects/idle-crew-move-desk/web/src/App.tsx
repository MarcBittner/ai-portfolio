import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, type Board, type Changed, type Move, type Note, type Settings, type Tables, call, count, short, usd } from "./api";
import { CrewBoard } from "./Board";
import { MoveCard } from "./Moves";
import { OwnData } from "./OwnData";

type Waiting = Note & { state: "no-answer" };
type World = { tables: Tables; live: string; settings: Settings; channel: Note[]; waiting: Waiting[]; log: string[]; edited: string | null };
const KEY = "idle-crew-move-desk";
const load = (): World | null => { try { return JSON.parse(sessionStorage.getItem(KEY) ?? "null"); } catch { return null; } };
const plain = (e: unknown) => (e instanceof ApiError ? e : new ApiError("Something went wrong. Press Reset sample data."));

function NumberField({ label, unit, value, max, onSet }: { label: string; unit?: string; value: number; max: number; onSet: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const n = Number(text), bad = text.trim() === "" || !(n >= 0 && n <= max) || (max <= 20 && !Number.isInteger(n));
  return <label className="field">{label}<span>{unit}<input inputMode="decimal" value={text} aria-invalid={bad}
    onChange={(e) => { setText(e.target.value); const v = Number(e.target.value); if (e.target.value.trim() !== "" && v >= 0 && v <= max && (max > 20 || Number.isInteger(v))) onSet(v); }} /></span>
    {bad && <em>{max <= 20 ? "A whole number" : "A number"} from 0 to {max.toLocaleString("en-US")}</em>}</label>;
}

export function App() {
  const [world, setWorld] = useState<World | null>(null);
  const [board, setBoard] = useState<Board | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [conflict, setConflict] = useState<{ id: string; changed: Changed[] } | null>(null);
  const [busy, setBusy] = useState(true);
  const [own, setOwn] = useState(false);
  const [lose, setLose] = useState(false);
  const [said, setSaid] = useState("");
  const [brief, setBrief] = useState(false);
  const turn = useRef(0);

  const check = useCallback(async (next: World) => {
    const mine = ++turn.current;
    setBusy(true);
    try {
      const result = await call<Board>("/api/check", { tables: next.tables, settings: next.settings });
      if (mine !== turn.current) return false;
      setBoard(result); setWorld(next); setError(null); setConflict(null);
      try { sessionStorage.setItem(KEY, JSON.stringify(next)); } catch { /* too large to keep: the page still works */ }
      return true;
    } catch (e) {
      if (mine === turn.current) setError(plain(e));
      return false;
    } finally { if (mine === turn.current) setBusy(false); }
  }, []);

  const reset = useCallback(async () => {
    setBusy(true); setSaid(""); setLose(false); setBrief(false);
    try {
      const s = await call<{ tables: Tables; settings: Settings }>("/api/sample");
      setOwn(false);
      await check({ tables: s.tables, live: s.tables.calendar, settings: s.settings, channel: [], waiting: [], log: [], edited: null });
    } catch (e) { setError(plain(e)); setBusy(false); }
  }, [check]);

  useEffect(() => { const kept = load(); void (kept?.tables && kept.settings ? check(kept).then((ok) => (ok ? undefined : reset())) : reset()); }, [check, reset]);

  if (!world || !board) return <main className="wait">{error ? <><p role="alert">{error.message}</p><button className="go" onClick={() => void reset()}>Try again</button></> : <p>Reading the calendar and the machines</p>}</main>;

  const act = async (work: () => Promise<void>) => {
    if (busy) return;
    setBusy(true); setSaid("");
    try { await work(); } catch (e) { setError(plain(e)); } finally { setBusy(false); }
  };
  const approve = (m: Move) => act(async () => {
    try {
      const r = await call<{ calendar: string; channel: Note[]; result: string; note: Note; written: number }>("/api/apply",
        { tables: world.tables, settings: world.settings, move: m.id, live: world.live, channel: world.channel, fault: lose });
      const waiting = r.result === "no-answer" ? [...world.waiting, { ...r.note, state: "no-answer" as const }] : world.waiting;
      const line = `${m.crew} to ${m.name}: ${count(r.written, "calendar booking")} written, ${r.result === "no-answer" ? "no answer from Teams yet" : "crew told in Teams"}.`;
      setLose(false);
      await check({ ...world, tables: { ...world.tables, calendar: r.calendar }, live: r.calendar, channel: r.channel, waiting, log: [line, ...world.log], edited: null });
    } catch (e) {
      const known = plain(e);
      if (known.changed) setConflict({ id: m.id, changed: known.changed.length ? known.changed : [{ event: "", what: known.message }] }); else throw known;
    }
  });
  const reread = () => act(async () => { await check({ ...world, tables: { ...world.tables, calendar: world.live }, edited: null, log: ["Calendar read again. The plan was worked out anew.", ...world.log] }); });
  const dispatcher = () => act(async () => {
    const move = board.moves[0], target = move.changes.find((c) => c.version !== null && c.from!.start > board.today) ?? move.changes[0];
    const r = await call<{ calendar: string; what: string }>("/api/edit", { live: world.live, event: target.event, settings: world.settings });
    const next = { ...world, live: r.calendar, edited: r.what };
    setWorld(next); try { sessionStorage.setItem(KEY, JSON.stringify(next)); } catch { /* see above */ }
  });
  const again = (note: Waiting) => act(async () => {
    const { state: _, ...bare } = note;
    const r = await call<{ channel: Note[]; result: string }>("/api/post", { note: bare, channel: world.channel });
    const line = r.result === "already" ? `${note.to}: the first post had arrived. It was not posted twice.` : `${note.to}: posted.`;
    const next = { ...world, channel: r.channel, waiting: world.waiting.filter((w) => w.key !== note.key), log: [line, ...world.log] };
    setWorld(next); setSaid(line); try { sessionStorage.setItem(KEY, JSON.stringify(next)); } catch { /* see above */ }
  });
  const swap = (a: string, b: string) => act(async () => {
    const r = await call<{ machines: string }>("/api/swap", { machines: world.tables.machines, crews: [a, b] });
    await check({ ...world, tables: { ...world.tables, machines: r.machines }, log: [`Machine records of ${a} and ${b} swapped.`, ...world.log] });
  });
  const set = (part: Partial<Settings>) => void check({ ...world, settings: { ...world.settings, ...part } });
  const own_ = async (tables: Tables, settings: Settings) => {
    if (await check({ tables, live: tables.calendar, settings, channel: [], waiting: [], log: [], edited: null })) setOwn(false);
  };
  const copy = async () => {
    try { await navigator.clipboard.writeText(JSON.stringify(board.briefing, null, 2)); setSaid("Card copied. Paste it into a Power Automate step that posts to Teams."); }
    catch { setSaid("This browser does not allow copying. Select the text instead."); }
  };
  const n = board.standing.length;

  return (
    <>
      <header>
        <strong className="name">Idle crew move desk</strong>
        <span>{short(board.today)}, morning check of {count(board.crews.length, "crew")}</span>
        <div className="row"><button className="quiet" onClick={() => { setError(null); setOwn(!own); }}>Use your own exports</button>
          <button className="quiet" onClick={() => void reset()}>Reset sample data</button></div>
      </header>
      <main aria-busy={busy}>
        <section className="lead">
          <h1>{n ? `${count(n, "crew")} ${n === 1 ? "stands" : "stand"} still. The calendar shows ${n === 1 ? "it" : "them all"} as busy.` : "No booked crew stands still this morning."}</h1>
          <p>For the person who sends crushing crews from job to job. The page checks each booking against machine hours and logged tons.
            {n > 0 && <> Standing costs <b>{usd(board.standingCost)} a day</b>.</>}
            {board.moves.length > 0 && <> The {count(board.moves.length, "move")} below {board.moves.length === 1 ? "is" : "are"} worth <b>{usd(board.value)}</b> over two weeks.</>}</p>
        </section>
        {own && <OwnData tables={{ ...world.tables, calendar: world.live }} settings={world.settings} error={error} busy={busy} onCheck={(t, s) => void own_(t, s)} onClose={() => { setOwn(false); setError(null); }} />}
        {error && !own && <p className="stop" role="alert">{error.message}</p>}
        <div className="cols">
          <section className="moves">
            <h2>Moves to make, by load-out day</h2>
            {board.moves.length === 0 && <p className="empty">No move is left that pays for itself with {count(world.settings.trucks, "haul truck")} a day and these costs.</p>}
            <ol>{board.moves.map((m, i) => <MoveCard key={m.id} move={m} days={board.days} crew={board.crews.find((c) => c.name === m.crew)!} n={i + 1} busy={busy} conflict={conflict?.id === m.id ? conflict.changed : null}
              onApprove={() => void approve(m)} onReread={() => void reread()} />)}</ol>
            {!board.complete && <p className="note">There are too many combinations to try all of them. This is the best plan found.</p>}
          </section>
          <aside>
            <section className="panel">
              <h2>What decides the plan</h2>
              <NumberField label="Haul trucks a day" value={world.settings.trucks} max={20} onSet={(v) => set({ trucks: v })} />
              <NumberField label="Cost of an idle crew day" unit="$" value={world.settings.idle_cost} max={1000000} onSet={(v) => set({ idle_cost: v })} />
              <NumberField label="Cost of a day late at a job" unit="$" value={world.settings.late_cost} max={1000000} onSet={(v) => set({ late_cost: v })} />
              <NumberField label="Haul cost a mile" unit="$" value={world.settings.mile_cost} max={1000} onSet={(v) => set({ mile_cost: v })} />
              <p className="note">{board.truckWorth > 0 ? <>One more haul truck a day would be worth <b>{usd(board.truckWorth)}</b> over the two weeks.</> : "One more haul truck would not change the result."}</p>
            </section>
            {board.calls.length > 0 && <section className="panel">
              <h2>Calls to make first</h2>
              <p className="note">The exports cannot answer these.</p>
              <ul className="calls">{board.calls.map((c) => <li key={c.crew}><b>{c.crew}</b> {c.verdict}<br />{c.ask}</li>)}</ul>
            </section>}
            <section className="panel test">
              <h2>Try to break it</h2>
              <button className="quiet" disabled={busy || !board.moves.length || !!world.edited} onClick={() => void dispatcher()}>Let a dispatcher change the calendar</button>
              {world.edited && <p className="note">{world.edited} This page has not read it yet. Approve the first move now.</p>}
              <label className="tick"><input type="checkbox" checked={lose} onChange={(e) => setLose(e.target.checked)} /> Lose the next answer from Teams</label>
            </section>
            {(world.waiting.length > 0 || world.log.length > 0) && <section className="panel" aria-live="polite">
              <h2>Written and sent</h2>
              {world.waiting.map((w) => <div key={w.key} className="unsure"><p><b>{w.to}:</b> the calendar is saved. Teams did not answer, so nobody knows if the crew was told.</p>
                <button disabled={busy} onClick={() => void again(w)}>Send again</button></div>)}
              <ul className="log">{world.log.map((l, i) => <li key={world.log.length - i}>{l}</li>)}</ul>
            </section>}
          </aside>
        </div>
        <CrewBoard board={board} busy={busy} onSwap={(a, b) => void swap(a, b)} />
        <section className="brief">
          <button className="quiet" aria-expanded={brief} onClick={() => setBrief(!brief)}>Morning message for Teams</button>
          {brief && <div className="card">{board.briefing.body.map((b, i) => (i ? <p key={i}>{b.text}</p> : <h3 key={i}>{b.text}</h3>))}
            <button onClick={() => void copy()}>Copy as Adaptive Card</button></div>}
          <p role="status" className="note">{said}</p>
        </section>
        <footer>Crews, jobs and prices are invented. The calendar, the machine portal and Teams are played by this page: nothing is sent to a real system.</footer>
      </main>
    </>
  );
}
