import { useCallback, useEffect, useRef, useState } from "react";
import { ask, type State } from "./api";
import { CallTab } from "./CallTab";
import { TestTab } from "./TestTab";

const TABS = [["call", "Call to CRM"], ["test", "Past calls test"], ["log", "Log"]] as const;
type Tab = (typeof TABS)[number][0];
const fromHash = (): Tab => TABS.find(([k]) => `#${k}` === location.hash)?.[0] ?? "call";

export type Act = (what: string, path: string, body?: unknown) => Promise<boolean>;

export function App() {
  const [s, setS] = useState<State | null>(null);
  const [tab, setTab] = useState<Tab>(fromHash);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const lock = useRef(false);

  const act: Act = useCallback(async (what, path, body) => {
    if (lock.current) return false;
    lock.current = true;
    setBusy(what);
    setError("");
    try {
      setS(await ask(path, body));
      return true;
    } catch (e) {
      setError((e as Error).message);
      const call = (body as { call_id?: string } | undefined)?.call_id ?? new URLSearchParams(path.split("?")[1]).get("call");
      const now = await ask(`/api/state?call=${call ?? ""}`).catch(() => null);
      if (now) setS((old) => (call || !old ? now : old));
      return false;
    } finally {
      lock.current = false;
      setBusy("");
    }
  }, []);

  useEffect(() => {
    void act("load", "/api/state");
    const move = () => setTab(fromHash());
    addEventListener("hashchange", move);
    return () => removeEventListener("hashchange", move);
  }, [act]);

  return (
    <>
      <header>
        <div className="wrap">
          <h1>After a sales call: what may the agent save in the CRM by itself?</h1>
          <p>
            For the team that runs AI agents for Sales. The agent reads the call and proposes changes. Code checks each one
            against the words of the call, and against how often this reader was right before.
          </p>
          <nav>
            {TABS.map(([k, name]) => (
              <a key={k} href={`#${k}`} aria-current={tab === k ? "page" : undefined} onClick={() => setError("")}>{name}</a>
            ))}
            <button className="quiet" disabled={!!busy} onClick={() => void act("reset", "/api/reset", {})}>
              {busy === "reset" ? "Loading…" : "Reset sample data"}
            </button>
          </nav>
        </div>
      </header>
      <main className="wrap">
        {error && <div className="error" role="alert">{error}</div>}
        {!s ? (
          error ? <button onClick={() => void act("load", "/api/state")}>Try again</button> : <p>Loading the calls…</p>
        ) : tab === "call" ? (
          <CallTab s={s} act={act} busy={busy} />
        ) : tab === "test" ? (
          <TestTab s={s} act={act} busy={busy} />
        ) : (
          <LogTab s={s} />
        )}
      </main>
      <footer className="wrap">All companies, people, calls and numbers here are invented. The CRM is a small one inside this demo.</footer>
    </>
  );
}

function LogTab({ s }: { s: State }) {
  const title = (id: string) => s.calls.find((c) => c.id === id)?.title ?? "";
  return (
    <section>
      <h2>Who changed what, and why</h2>
      <p>Newest first. Times are UTC. The last 100 lines are shown.</p>
      <div className="scroll">
        <table>
          <thead><tr><th>Time</th><th>Who</th><th>What</th><th>Detail</th><th>Call</th></tr></thead>
          <tbody>
            {s.log.map((l, i) => (
              <tr key={i}><td className="nowrap">{l.at}</td><td>{l.who}</td><td>{l.what}</td><td>{l.detail}</td><td>{title(l.call)}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
