import { useCallback, useEffect, useRef, useState } from "react";
import { Refused, type State, act, load, reset } from "./api";
import { Definition } from "./Definition";
import { Detail } from "./Detail";
import { Events, Outside } from "./Outside";
import { Runs } from "./Runs";
import { count, day, headline, phase } from "./view";

export type Do = (path: string, body: unknown, say?: (s: State & { run?: number; known?: boolean }) => string) => Promise<Refused | null>;

export function App() {
  const [state, setState] = useState<State | null>(null);
  const [open, setOpen] = useState<number | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [note, setNote] = useState<{ text: string; bad?: boolean; undo?: () => Promise<State> } | null>(null);
  const [round, setRound] = useState(0);
  const [edited, setEdited] = useState(false);
  const working = useRef(false);

  const first = useCallback(() => {
    setNote(null);
    load().then(setState, (e: Error) => setNote({ text: e.message, bad: true }));
  }, []);
  useEffect(first, [first]);
  const running = state?.job?.state === "running" && !busy;
  useEffect(() => {
    if (!running) return;
    const again = setInterval(() => void load().then((s) => !working.current && setState(s), () => undefined), 1000);
    return () => clearInterval(again);
  }, [running]);

  const run = async (label: string, work: () => Promise<void>): Promise<Refused | null> => {
    if (working.current) return null;
    working.current = true;
    setBusy(label);
    setNote(null);
    try {
      await work();
      return null;
    } catch (e) {
      const problem = e instanceof Refused ? e : new Refused("This did not work. Try again.", 0);
      // The two forms show their own mistakes beside the text.
      if (problem.status !== 422 || !/^(check|events)/.test(label)) setNote({ text: problem.message, bad: true });
      if (problem.status === 409) await load().then(setState).catch(() => undefined);
      return problem;
    } finally {
      working.current = false;
      setBusy(null);
    }
  };
  const doIt: Do = (path, body, say) =>
    run(path, async () => {
      const next = await act(path, body);
      setState(next);
      if (next.run) setOpen(next.run);
      if (say) setNote({ text: say(next) });
    });

  if (!state)
    return (
      <main className="first">
        {note ? (
          <>
            <p role="alert">{note.text}</p>
            <button onClick={first}>Try again</button>
          </>
        ) : (
          <p>Loading the suspended runs…</p>
        )}
      </main>
    );

  const now = phase(state);
  const { title, text } = headline(state);
  const moving = count(state, "moves") + count(state, "ask");
  const chosen = state.runs.find((r) => r.id === open) ?? state.runs.find((r) => state.plan?.runs.some((p) => p.run === r.id && (now === "stopped" ? p.state === "started" : p.verdict === "ask"))) ?? state.runs[0];
  const startOver = () =>
    run("reset", async () => {
      const { state: next, undo } = await reset();
      setState(next);
      setOpen(null);
      setRound((n) => n + 1);
      setNote({ text: "The sample data is back.", undo });
    });

  return (
    <>
      <header>
        <b>Suspended run upgrade</b>
        <span>
          commission-fix, version {state.live} is live · sample date {day(state.clock)}
        </span>
        <button onClick={startOver} disabled={!!busy}>Reset sample data</button>
      </header>
      <main>
        <section className="top">
          <p className="what">For teams whose AI agents wait for a human yes. Change the workflow while runs are suspended, and no agent acts on a yes that was given to something else.</p>
          <h1>{title}</h1>
          <p className="sub">{text}</p>
          <div className="actions">
            {now === "checked" && (
              <>
                <button className="main" disabled={!!busy || edited} onClick={() => doIt("ship", { mark: state.mark })}>
                  {moving ? `Ship version ${state.live + 1} and move ${moving} runs` : `Ship version ${state.live + 1}`}
                </button>
                {moving > 0 && (
                  <button disabled={!!busy || edited} onClick={() => doIt("ship", { mark: state.mark, kill: true })}>
                    Ship it, and kill the worker halfway
                  </button>
                )}
              </>
            )}
            {now === "stopped" && (
              <button className="main" disabled={!!busy} onClick={() => doIt("resume", {})}>
                Start a new worker
              </button>
            )}
            {now === "checked" && edited && <span>Your edits of version {state.live + 1} are not checked yet. <a href="#definition">Go to the text</a></span>}
            {(busy === "ship" || busy === "resume") && <span role="status">A worker is moving the runs…</span>}
          </div>
        </section>
        <div className="two">
          <Runs state={state} open={chosen?.id ?? null} pick={setOpen} />
          {chosen && <Detail key={chosen.id} state={state} run={chosen} busy={!!busy} doIt={doIt} />}
        </div>
        <Definition onEdit={setEdited} key={`${round}-${state.live}-${state.draft}`} state={state} busy={busy} doIt={doIt} />
        <div className="half">
          <Events key={round} state={state} busy={!!busy} doIt={doIt} />
          <Outside state={state} pick={setOpen} />
        </div>
        <footer>Orders, creators, brands and money are invented. The services outside are stand-ins that count every call.</footer>
      </main>
      <div className={note?.bad ? "say bad" : "say"} role="status">
        {note && (
          <>
            <span>{note.text}</span>
            {note.undo && <button onClick={() => run("undo", async () => { setState(await note.undo!()); setRound((n) => n + 1); })}>Undo</button>}
            <button aria-label="Close this message" onClick={() => setNote(null)}>×</button>
          </>
        )}
      </div>
    </>
  );
}
