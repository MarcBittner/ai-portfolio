import { useCallback, useEffect, useRef, useState } from "react";
import { type Choices, type Input, NO_CHOICES, Refused, type Report, analyse, getSample } from "./api";
import { Detail } from "./Detail";
import { InputPanel } from "./InputPanel";
import { VERDICT, headline, loudest, num } from "./words";

export function App() {
  const [input, setInput] = useState<Input | null>(null);
  const [choices, setChoices] = useState<Choices>(NO_CHOICES);
  const [report, setReport] = useState<Report | null>(null);
  const [selected, setSelected] = useState("");
  const [error, setError] = useState<{ where: string; message: string } | null>(null);
  const [editing, setEditing] = useState(false);
  const [round, setRound] = useState(0);
  const latest = useRef(0);

  const run = useCallback(async (i: Input, c: Choices, fresh = false) => {
    const turn = ++latest.current;
    setInput(i); setChoices(c); setError(null);
    try {
      const r = await analyse(i, c);
      if (turn !== latest.current) return;
      setReport(r);
      setSelected((s) => (!fresh && r.modules.some((m) => m.name === s) ? s : r.next ?? r.modules[0].name));
    } catch (e) {
      if (turn !== latest.current) return;
      setReport(null);
      setError(e instanceof Refused ? { where: e.where, message: e.message } : { where: "server", message: String(e) });
    }
  }, []);

  const reset = useCallback(async () => {
    try {
      const s = await getSample();
      setEditing(false); setRound((n) => n + 1);
      await run(s, NO_CHOICES, true);
    } catch (e) {
      setError({ where: "server", message: (e as Error).message });
    }
  }, [run]);
  useEffect(() => { void reset(); }, [reset]);

  const change = (edit: (c: Choices) => Choices) => { if (input) void run(input, edit(choices)); };
  const loud = report && loudest(report);

  return (
    <main>
      <header className="top">
        <div><h1>Which module leaves the monolith next?</h1>
          <p>Reads what your transactions really do, and what the roadmap has already promised.</p></div>
        <div className="row">
          <button type="button" aria-expanded={editing} onClick={() => setEditing(!editing)}>Use your own log and plan</button>
          <button type="button" onClick={() => void reset()}>Reset sample data</button>
        </div>
      </header>

      {editing && input && <InputPanel key={round} input={input} error={error} onRun={(i) => void run(i, NO_CHOICES, true)} />}
      {error && (!editing || !["log", "plan"].includes(error.where)) && (
        <p className="alert" role="alert">{error.message}{" "}
          <button type="button" onClick={() => (input ? void run(input, choices) : void reset())}>Try again</button></p>
      )}

      {report && (
        <>
          <section className="answer" aria-live="polite">
            <p className="big">{headline(report)}</p>
            <p>{report.next ? report.modules.find((m) => m.name === report.next)!.reason : "No module is safe, proven, worth it and small enough for this quarter."}
              {loud && <> <strong>Not {loud.name}</strong>, although incidents across its boundary cost {num(loud.lost_days)} engineer-days last quarter. {loud.reason}</>}</p>
            {report.warnings.map((w) => <p key={w} className="alert">{w}</p>)}
          </section>

          <div className="scroll">
            <table className="modules">
              <thead><tr><th scope="col">Module</th><th scope="col">Advice</th><th scope="col">Why</th>
                <th scope="col">Shared transactions</th><th scope="col">Work, engineer-weeks</th><th scope="col">Days lost last quarter</th><th scope="col">First year, engineer-weeks</th></tr></thead>
              <tbody>
                {report.modules.map((m) => {
                  const v = VERDICT[m.verdict];
                  return (
                    <tr key={m.name} className={m.name === selected ? "on" : ""} onClick={() => setSelected(m.name)}>
                      <th scope="row"><button type="button" aria-pressed={m.name === selected}>{m.name}</button><small>{m.owner || "no owner"}</small></th>
                      <td><span className={`pill ${v.tone}`}>{v.mark} {v.text}</span></td>
                      <td className="why">{m.reason}</td>
                      <td className="n">{m.boundary.work.filter((w) => w.kind === "shared").length}</td>
                      <td className="n">{m.at_least && "≥ "}{num(m.weeks)}</td>
                      <td className="n">{num(m.lost_days)}</td>
                      <td className="n">{m.first_year > 0 && "+"}{num(m.first_year)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p className="hint">From {report.evidence.transactions} transactions and {report.evidence.statements} statements,{" "}
            {report.evidence.first.slice(0, 10)} to {report.evidence.last.slice(0, 10)}. First year: four quarters without these incidents, less the work and the upkeep of one more service.</p>

          <Detail key={selected} report={report} name={selected} change={change} />
        </>
      )}
      {!report && !error && <p>Reading the log…</p>}
    </main>
  );
}
