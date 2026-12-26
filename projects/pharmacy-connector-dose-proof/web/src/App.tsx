import { useCallback, useEffect, useRef, useState } from "react";
import { type Config, type Files, type Match, type Proof, type Rules, type Run, call, get } from "./api";
import { OwnFiles } from "./OwnFiles";
import { Orders, Questions, RuleTable } from "./Prove";
import { Today } from "./Today";
import { afterPrinting, answered, headline } from "./view";

const DRAFT: Rules = { unit: "mg", strength: "tablet", qty: "tablets", basis: {} };
const SITES = { one: "Sample site 1", two: "Sample site 2" };
type Site = keyof typeof SITES | "own";

export default function App() {
  const [site, setSite] = useState<Site>("one");
  const [files, setFiles] = useState<Files | null>(null);
  const [match, setMatch] = useState<Match | null>(null);
  const [rules, setRules] = useState<Rules>(DRAFT);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [aside, setAside] = useState<string[]>([]);
  const [tolerance, setTolerance] = useState("3");
  const [proof, setProof] = useState<Proof | null>(null);
  const [config, setConfig] = useState<Config | null>(null);
  const [runs, setRuns] = useState<{ today?: Run; after?: Run }>({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const turn = useRef(0);
  const [loads, setLoads] = useState(0);

  const guard = useCallback(async (work: (mine: () => boolean) => Promise<void>) => {
    const id = ++turn.current;
    setBusy(true);
    setError("");
    try {
      await work(() => id === turn.current);
    } catch (e) {
      if (id === turn.current) setError((e as Error).message);
    } finally {
      if (id === turn.current) setBusy(false);
    }
  }, []);

  const load = useCallback((next: Site, own?: Files) => guard(async (mine) => {
    const f = own ?? await get<Files>(`/api/sample/${next}`);
    const m = await get<Match>("/api/columns", { past: f.past, sheets: f.sheets });
    if (!mine()) return;
    setSite(next); setFiles(f); setLoads((n) => n + 1); setMatch(m); setRules(DRAFT); setAnswers({}); setAside([]); setTolerance("3");
    setProof(null); setConfig(null); setRuns({}); setNote("");
    if (own) window.scrollTo({ top: 0 });
  }), [guard]);

  useEffect(() => { void load("one"); }, [load]);

  useEffect(() => {
    if (!files || !match) return;
    const missing = [...match.orders_missing.map((x) => `${x} (past orders)`), ...match.sheets_missing.map((x) => `${x} (worksheets)`)];
    if (missing.length) {
      setProof(null); setConfig(null); setRuns({});
      setError(`Choose the column for: ${missing.join(", ")}. The choices are under "Your own files".`);
      return;
    }
    const tol = Number(tolerance);
    if (!(tol >= 0.5 && tol <= 10)) { setError("The weighing error must be a number from 0.5 to 10 percent."); return; }
    void guard(async (mine) => {
      const p = await get<Proof>("/api/prove", {
        past: files.past, sheets: files.sheets, ingredients: files.ingredients, orders: match.orders, worksheet: match.sheets, rules, answers, tolerance: tol, aside,
      });
      if (!mine()) return;
      setProof(p); setConfig(p.config); setRuns({});
    });
  }, [files, match, rules, answers, aside, tolerance, guard]);

  const change = (id: string, value: string) => {
    setAnswers(({ [id]: _, ...rest }) => rest);
    setRules((r) => answered(r, { [id]: value }));
  };
  const run = (which: "today" | "after", c: Config) => guard(async (mine) => {
    const r = await get<Run>("/api/run", { export: which === "today" ? files!.today : files!.after, config: c });
    if (!mine()) return;
    setRuns((old) => ({ ...old, [which]: r }));
    setConfig(r.stop ? c : afterPrinting(c, r));
  });
  const download = () => guard(async () => {
    const text = await (await call("/api/connector", config)).text();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: "text/x-python" }));
    a.download = "connector.py";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    setNote("Saved as connector.py.");
  });
  const copy = async (text: string) => {
    try { await navigator.clipboard.writeText(text); setNote("Copied."); } catch { setNote("This browser does not allow copying. Select the text instead."); }
  };

  useEffect(() => {
    if (!note) return;
    const t = setTimeout(() => setNote(""), 4000);
    return () => clearTimeout(t);
  }, [note]);

  const h = proof && headline(proof);
  const canImprove = proof && !proof.lost && (proof.wrong > 0 || proof.rules.some((r) => r.state === "settled" && r.selected !== r.best));
  return (
    <>
      <header>
        <div>
          <h1>Would the connector print the tablet the pharmacist made?</h1>
          <p>For the engineer who joins a compounding pharmacy's order system to a tablet printer. Before the first print, this page sends the
            pharmacy's past orders through the new connector and compares each tablet with the powder that was really weighed.</p>
        </div>
        <button className="quiet" onClick={() => void load(site === "own" ? "one" : site)}>Reset sample data</button>
      </header>
      <main aria-busy={busy}>
        <nav aria-label="Pharmacy">
          {(Object.keys(SITES) as (keyof typeof SITES)[]).map((s) => (
            <button key={s} aria-pressed={site === s} onClick={() => void load(s)}>{SITES[s]}</button>))}
          <button aria-pressed={site === "own"} onClick={() => document.getElementById("own")?.scrollIntoView({ behavior: "smooth" })}>Your own files</button>
          <span>{site === "own" ? "The server works on your files and keeps no copy." : "Invented orders. No real pharmacy, no real patient."}</span>
        </nav>
        {error && <p className="error" role="alert">{error}</p>}
        {!proof && !error && <p>Reading the past orders…</p>}
        {proof && h && (
          <>
            <section className={`verdict ${proof.verdict}`} aria-live="polite">
              <div>
                <h2>{h.title}</h2>
                <p>{h.text}</p>
              </div>
              {canImprove ? <button className="main" onClick={() => { setAnswers({}); setRules(proof.suggested); }}>Use the rules the powder supports</button>
                : proof.verdict !== "stop" && <a className="button" href="#today">Go to today's orders</a>}
            </section>
            <Orders proof={proof} />
            <section>
              <h2>2. How the connector reads the export</h2>
              <p>A first draft of the rules takes each column at its word. The bar shows how many of the {proof.compared} past orders can be
                explained if a rule is set that way and all others may bend.</p>
              <RuleTable proof={proof} change={change} />
              <p className="fine">
                The pharmacy weighs about {proof.extra_percent}% extra powder.{" "}
                <label>A weighing may be off by <input inputMode="decimal" value={tolerance} onChange={(e) => setTolerance(e.target.value)} aria-label="Weighing error in percent" /> %</label>
              </p>
            </section>
            {proof.questions.length > 0 && (
              <Questions proof={proof} copy={copy} answer={(o) => {
                if (o.aside) setAside((a) => [...a, o.aside!]);
                else { setAnswers((a) => ({ ...a, ...o.set })); setRules((r) => answered(r, o.set)); }
              }} />)}
            {config && files && (
              <Today proof={proof} files={files} config={config} runs={runs} busy={busy} run={run}
                accept={(p) => void run("after", { ...config, reading: p.reading, standing: p.standing })} />)}
            <section>
              <h2>{proof.questions.length > 0 ? 5 : 4}. Take it with you</h2>
              <div className="two">
                <div>
                  <h3>For the pharmacy's machine</h3>
                  <p>One Python file with these rules and the same reading code as this page. It writes one print job per order into a folder.
                    It has no link to a real printer.</p>
                  {proof.verdict === "stop" ? <p className="held">Not offered while the verdict is red.</p>
                    : <button onClick={() => void download()}>Download connector.py</button>}
                </div>
                <div>
                  <h3>For the platform team</h3>
                  <p>What this site needs from the core product, with the evidence and a check for "done".</p>
                  <button onClick={() => void copy(proof.handover)}>Copy the needs</button>
                  <details><summary>Read the needs</summary><pre>{proof.handover}</pre></details>
                </div>
              </div>
            </section>
          </>
        )}
        {note && <p className="note" role="status">{note}</p>}
        {files && match && <OwnFiles key={loads} files={files} match={match} setMatch={setMatch} use={(f) => void load("own", f)} />}
      </main>
    </>
  );
}
