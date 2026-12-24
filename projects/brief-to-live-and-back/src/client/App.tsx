import { useCallback, useEffect, useRef, useState } from "react";
import type { Idea } from "../shared/types";
import { type Answer, call } from "./api";
import { Down } from "./Down";
import { Draft } from "./Draft";
import { Live } from "./Live";
import { Preview } from "./Preview";

export type Act = (path: string, body?: unknown) => Promise<boolean>;
const STEPS: [Idea["state"][], string][] = [[["draft"], "Brief"], [["live"], "Live"], [["closing", "closed"], "Taken down"]];

export function App() {
  const [d, setD] = useState<Answer | null>(null);
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState("");
  const turn = useRef(0);
  const running = useRef(0);

  // Answers can overtake each other while someone types; only the newest request may change the screen.
  const act = useCallback<Act>(async (path, body) => {
    const mine = ++turn.current;
    running.current += 1;
    setBusy(path);
    try {
      const next = await call(path, body);
      if (mine === turn.current) {
        setD((was) => (path === "desk" && was?.traffic && was.idea.state === next.idea.state ? { ...next, traffic: was.traffic } : next));
        setProblem("");
      }
      return true;
    } catch (e) {
      if (mine === turn.current) {
        setProblem((e as Error).message);
        const fresh = path === "desk" ? null : await call("desk").catch(() => null);
        if (fresh && mine === turn.current) setD(fresh);
      }
      return false;
    } finally {
      running.current -= 1;
      if (!running.current) setBusy("");
    }
  }, []);

  useEffect(() => { void act("desk"); }, [act]);

  // The page may be open on a phone beside this one, so new orders have to show up by themselves.
  const state = d?.idea.state;
  useEffect(() => {
    if (state !== "live" && state !== "closing") return;
    const timer = setInterval(() => {
      if (document.hidden || running.current) return;
      const mine = turn.current;
      call("desk").then((n) => { if (mine === turn.current && !running.current) setD((was) => ({ ...n, traffic: was?.traffic })); }).catch(() => undefined);
    }, 2500);
    return () => clearInterval(timer);
  }, [state]);

  return (
    <>
      <header>
        <p className="mark">Brief to live, and back</p>
        <ol className="steps" aria-label="Where this idea is">
          {STEPS.map(([s, label]) => <li key={label} aria-current={state && s.includes(state) ? "step" : undefined}>{label}</li>)}
        </ol>
        <button className="quiet" disabled={!!busy || !d} onClick={() => act("reset")}>Reset sample data</button>
      </header>
      {problem && <p className="problem" role="alert">{problem} {!d && <button onClick={() => act("desk")}>Try again</button>}</p>}
      {d ? (
        <main className={d.idea.state}>
          <div className="work">
            {d.idea.state === "draft" && <Draft key={d.idea.slug} d={d} act={act} busy={busy} />}
            {d.idea.state === "live" && <Live d={d} act={act} busy={busy} />}
            {(d.idea.state === "closing" || d.idea.state === "closed") && <Down d={d} act={act} busy={busy} />}
          </div>
          <Preview d={d} act={act} />
        </main>
      ) : !problem && <p className="wait">Opening the desk...</p>}
      <footer>People, products and the four connected systems are invented stand-ins. No money moves and no email leaves. This browser has its own desk.</footer>
    </>
  );
}
