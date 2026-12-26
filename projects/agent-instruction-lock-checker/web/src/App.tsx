import { useCallback, useEffect, useRef, useState } from "react";
import { call, Refused } from "./api";
import { Checks } from "./Checks";
import { NewCheck } from "./NewCheck";
import { ScriptPane } from "./ScriptPane";
import type { Report, Work } from "./types";
import { changes, dollars, headline, reopen } from "./view";

const KEY = "instruction-or-lock";
interface Step { work: Work; report: Report; added: number[] }

export default function App() {
  const [now, setNow] = useState<Step | null>(null);
  const [past, setPast] = useState<Step[]>([]);
  const [picked, setPicked] = useState("");
  const [told, setTold] = useState<{ what: string; lines: string[] } | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const turn = useRef(0);
  const top = useRef<HTMLDivElement>(null);
  const latest = useRef<Step | null>(null);

  const show = useCallback((s: Step) => {
    setNow(s); latest.current = s;
    try { localStorage.setItem(KEY, JSON.stringify(s.work)); } catch { /* private window: the script lives in the page only */ }
  }, []);

  const go = useCallback(async (work: Work, what: string, from: Step | null, added: number[] = []): Promise<"done" | "refused" | "away" | "late"> => {
    const mine = ++turn.current;
    setBusy(true); setError("");
    try {
      const report = await call<Report>("/api/check", work);
      if (mine !== turn.current) return "late";
      const first = report.checks.find((c) => c.state === "broken")?.id ?? report.checks.find((c) => c.state !== "holds")?.id ?? report.checks[0]?.id ?? "";
      if (from) {
        const lines = changes(from.report, report);
        setPast((p) => [...p.slice(-19), from]);
        setTold({ what, lines: lines.length ? lines : ["No check changed."] });
        const lost = report.checks.find((c) => c.state === "broken" && from.report.checks.some((o) => o.id === c.id && o.state !== "broken"));
        setPicked(lost?.id ?? first);
      } else { setTold(null); setPicked(first); }
      show({ work, report, added });
      if (from) requestAnimationFrame(() => { if ((top.current?.getBoundingClientRect().top ?? 0) < 0) top.current?.scrollIntoView(); });
      return "done";
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
      return e instanceof Refused ? "refused" : "away";
    } finally { if (mine === turn.current) setBusy(false); }
  }, [show]);

  const reset = useCallback(async () => {
    setError("");
    const before = latest.current;
    try {
      const w = await call<Work>("/api/sample");
      // What was on the page can come back with Undo.
      if (await go(w, "", null) === "done" && before) setPast((p) => [...p.slice(-19), before]);
    } catch (e) { setError((e as Error).message); }
  }, [go]);

  const open = useCallback(() => {
    let saved: string | null = null;
    try { saved = localStorage.getItem(KEY); } catch { /* no storage: start from the sample */ }
    const work = reopen(saved);
    // Only a saved script the checker refuses is replaced. When the server is away it stays for the next try.
    if (work) void go(work, "", null).then((end) => { if (end === "refused") void reset(); });
    else void reset();
  }, [go, reset]);
  useEffect(open, [open]);

  const undo = () => {
    const last = past[past.length - 1];
    if (!last || busy) return;
    turn.current++;
    setPast(past.slice(0, -1)); setTold(null); setError("");
    setPicked(last.report.checks.find((c) => c.state === "broken")?.id ?? picked);
    show(last);
  };
  const change = (work: Work, what: string, added?: number[]) => go(work, what, now, added).then((end) => end === "done");
  const chosen = now?.report.checks.find((c) => c.id === picked);

  return (
    <main>
      <header>
        <div>
          <p className="kicker">For the architect who signs off a customer service agent before go-live</p>
          <h1>Which client rules can your agent break?</h1>
          <p className="lede">"Always verify the customer" in an instruction is a request. The model can miss it. Only a condition on the action
            is a lock. This page reads the agent's script, tries the orders of steps it allows, and shows the shortest way to break each
            rule. The store and its agent are invented.</p>
          <p className="lede"><b>Start here:</b> read how the first red rule is broken, then press its purple button to repair the script.</p>
        </div>
        <div className="row"><button onClick={undo} disabled={!past.length || busy}>Undo</button>
          <button onClick={() => void reset()} disabled={busy}>Reset sample data</button></div>
      </header>
      {error && <p className="error" role="alert">{error} {!now && <button onClick={open}>Try again</button>}</p>}
      {!now && !error && <p>Reading the script. The first visit can take a few seconds.</p>}
      {now && <>
        <div className="verdict" ref={top}>
          <p className={now.report.ready ? "big good" : "big bad"}>{headline(now.report)}</p>
          <Value step={now} busy={busy} change={change} />
        </div>
        {told && <section className="told" aria-live="polite"><b>{told.what}</b><ul>{told.lines.map((l) => <li key={l}>{l}</li>)}</ul></section>}
        <div className="split">
          <Checks work={now.work} report={now.report} picked={picked} pick={setPicked} busy={busy} change={change} />
          <ScriptPane work={now.work} report={now.report} chosen={chosen} added={now.added} busy={busy} change={change} />
        </div>
        <NewCheck work={now.work} report={now.report} busy={busy} change={change} />
      </>}
    </main>
  );
}

function Value({ step, busy, change }: { step: Step; busy: boolean; change: (w: Work, what: string) => Promise<boolean> }) {
  const { work, report } = step;
  const [costs, setCosts] = useState(work.costs);
  useEffect(() => setCosts(work.costs), [work.costs]);
  const fits = [costs.person, costs.agent].every((x) => x >= 0 && x <= 10_000) && costs.finished_pct >= 0 && costs.finished_pct <= 100;
  const field = (k: keyof Work["costs"], text: string) => (
    <label>{text}<input type="number" min="0" step="any" value={costs[k]} onChange={(e) => setCosts({ ...costs, [k]: Number(e.target.value) })} /></label>);
  return (
    <details className="value"><summary>Monthly saving <b>{dollars(report.value.now)}</b> of a possible {dollars(report.value.ceiling)}, on assumed volumes</summary>
      <p>Only requests that work and break no rule count. Contacts a month, times the share finished, times the cost saved per contact.</p>
      <ul className="plain">{report.checks.filter((c) => c.kind === "goal").map((c) => <li key={c.id}>{c.text}: {c.volume?.toLocaleString("en-US")} a
        month, {c.counts ? "counted" : c.says.includes("reach a person") ? "goes to a person, saves nothing" : "not counted"}</li>)}</ul>
      <div className="row">{field("person", "Cost with a person, $")}{field("agent", "Cost with the agent, $")}{field("finished_pct", "Finished by the agent, %")}
        <button disabled={busy || !fits} onClick={() => void change({ ...work, costs }, "New costs.")}>Use these costs</button></div>
      {!fits && <p className="error">Costs go from 0 to 10,000 dollars, and the share from 0 to 100 percent.</p>}
      <p className="soft">These figures are assumptions. Put in the client's own.</p>
    </details>
  );
}
