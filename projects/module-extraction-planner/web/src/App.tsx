import { useCallback, useEffect, useRef, useState } from "react";
import { type Choices, type Input, NO_CHOICES, Refused, type Report, analyse, getSample } from "./api";
import { forget, inHash, recall, remember } from "./keep";
import { Detail } from "./Detail";
import { InputPanel } from "./InputPanel";
import { VERDICT, changes, gain, headline, loudest, num } from "./words";

export function App() {
  const [input, setInput] = useState<Input | null>(null);
  const [choices, setChoices] = useState<Choices>(NO_CHOICES);
  const [report, setReport] = useState<Report | null>(null);
  const [picked, setPicked] = useState(inHash());
  const [busy, setBusy] = useState(false);
  const [own, setOwn] = useState(false);
  const [error, setError] = useState<{ where: string; message: string } | null>(null);
  const [editing, setEditing] = useState(false);
  const [round, setRound] = useState(0);
  const latest = useRef(0);
  const detail = useRef<HTMLDivElement>(null);

  const run = useCallback(async (i: Input, c: Choices, mine: boolean) => {
    const turn = ++latest.current;
    setInput(i); setChoices(c); setOwn(mine); setError(null); setBusy(true);
    try {
      const r = await analyse(i, c);
      if (turn !== latest.current) return;
      setReport(r);
      remember(mine ? i : null, c);
    } catch (e) {
      if (turn !== latest.current) return;
      setReport(null);
      setError(e instanceof Refused ? { where: e.where, message: e.message } : { where: "server", message: String(e) });
    } finally {
      if (turn === latest.current) setBusy(false);
    }
  }, []);

  const pick = (name: string) => {
    if (inHash() !== name) window.history.pushState(null, "", name ? `#${encodeURIComponent(name)}` : window.location.pathname);
    setPicked(name);
  };
  useEffect(() => {
    const back = () => setPicked(inHash());
    window.addEventListener("popstate", back);
    return () => window.removeEventListener("popstate", back);
  }, []);

  const loadSample = useCallback(async (c: Choices) => {
    const turn = ++latest.current;
    setError(null); setBusy(true);
    try {
      const s = await getSample();
      if (turn !== latest.current) return;
      setRound((n) => n + 1);
      await run(s, c, false);
    } catch (e) {
      if (turn !== latest.current) return;
      setBusy(false);
      setError({ where: "server", message: (e as Error).message });
    }
  }, [run]);
  useEffect(() => {
    const kept = recall();
    if (kept.input) void run(kept.input, kept.choices, true);
    else void loadSample(kept.choices);
  }, [loadSample, run]);

  const reset = () => { forget(); setEditing(false); pick(""); void loadSample(NO_CHOICES); };
  const show = (name: string) => {
    pick(name);
    requestAnimationFrame(() => detail.current?.scrollIntoView({ block: "start" }));
  };
  const change = (edit: (c: Choices) => Choices) => {
    if (selected) setPicked(selected); // The reader stays on this module even when the advice moves to another.
    if (input) void run(input, edit(choices), own);
  };
  const loud = report && loudest(report);
  const next = report?.modules.find((m) => m.name === report.next);
  const start = loud ?? next ?? report?.modules[0];
  const selected = report && (report.modules.some((m) => m.name === picked) ? picked : (next ?? report.modules[0]).name);
  const changed = changes(choices);

  return (
    <main>
      <header className="top">
        <div><h1>Which module leaves the monolith next?</h1>
          <p>For the engineering manager who splits a coupled system while the team still ships its roadmap. It reads a
            database log and the team’s plan, then says which module to cut, what that breaks and which date pays for it.</p></div>
        <div className="row">
          <button type="button" aria-expanded={editing} onClick={() => setEditing(!editing)}>Use your own log and plan</button>
          <button type="button" onClick={reset}>Reset sample data</button>
        </div>
      </header>

      {editing && input && <InputPanel key={round} input={input} error={error} busy={busy} onRun={(i) => { pick(""); void run(i, NO_CHOICES, true); }} />}
      {error && (!editing || !["log", "plan"].includes(error.where)) && (
        <p className="alert" role="alert">{error.message}{" "}
          {["log", "plan"].includes(error.where) ? <button type="button" onClick={() => setEditing(true)}>Change the log or plan</button>
            : <button type="button" onClick={() => (input ? void run(input, choices, own) : void loadSample(choices))}>Try again</button>}</p>
      )}

      {report && (
        <>
          <section className="answer" aria-live="polite">
            <p className="hint">{own ? "Your log and plan" : "Sample: an invented home insurance system"}, one team, {report.horizon} weeks</p>
            <p className="big">{headline(report)}</p>
            <p>{next ? next.reason : `No module is safe, proven, worth it and small enough for these ${report.horizon} weeks.`}
              {loud && <> <strong>Not {loud.name}</strong>, although incidents across its boundary cost {num(loud.lost_days)} engineer-days last quarter. {loud.reason}</>}</p>
            {start && <p className="row"><button type="button" className="primary" onClick={() => show(start.name)}>
              {start === next ? `See what the ${start.name} cut takes` : `See what blocks ${start.name}`}</button>
              <span className="hint">or pick any module below</span></p>}
            {changed.length > 0 && <p className="changed">You changed: {changed.join("; ")}.{" "}
              <button type="button" onClick={() => change(() => NO_CHOICES)}>Undo my changes</button></p>}
            {report.warnings.map((w) => <p key={w} className="alert">{w}</p>)}
          </section>

          <div className="scroll">
            <table className="modules stack">
              <thead><tr><th scope="col">Module</th><th scope="col">Advice</th><th scope="col">Why</th>
                <th scope="col">Shared transactions</th><th scope="col">Work, engineer-weeks</th><th scope="col">Days lost last quarter</th><th scope="col">Gain in the first year, engineer-weeks</th></tr></thead>
              <tbody>
                {report.modules.map((m) => {
                  const v = VERDICT[m.verdict];
                  return (
                    <tr key={m.name} className={m.name === selected ? "on" : ""} onClick={() => show(m.name)}>
                      <th scope="row"><button type="button" aria-pressed={m.name === selected}>{m.name}</button><small>{m.owner || "no owner"}</small></th>
                      <td><span className={`pill ${v.tone}`}>{v.mark} {v.text}</span></td>
                      <td className="why">{m.reason}</td>
                      <td className="n" data-label="Shared transactions">{m.boundary.work.filter((w) => w.kind === "shared").length}</td>
                      <td className="n" data-label="Work, engineer-weeks">{m.at_least && "≥ "}{num(m.weeks)}</td>
                      <td className="n" data-label="Days lost last quarter">{num(m.lost_days)}</td>
                      <td className="n" data-label="Gain in the first year">{gain(m)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p className="hint">From {report.evidence.transactions} transactions and {report.evidence.statements} statements,{" "}
            {report.evidence.first.slice(0, 10)} to {report.evidence.last.slice(0, 10)}. Gain: four quarters without these incidents, less the work and the upkeep of one more service. ≥ and ≤ mark a module whose evidence is incomplete.</p>

          <div ref={detail}><Detail key={selected!} report={report} name={selected!} choices={choices} change={change} /></div>
        </>
      )}
      {busy && <p className="busy" role="status">Working…</p>}
    </main>
  );
}
