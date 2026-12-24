import { useCallback, useEffect, useRef, useState } from "react";
import { PlanView } from "./PlanView";
import { Defects, Records } from "./Data";
import type { Report, Sample, Settings } from "./types";
import { memo } from "./view";

const KEY = "quality-spend-replay-desk-1";
const START: Settings = { csv: null, causes: {}, budget: 30, catch: 70, costs: {}, limits: {}, mine: null, quotes: {} };
const TABS: ["plan" | "defects" | "memo" | "records", string][] = [["plan", "Plan"], ["defects", "Defect notes"], ["memo", "Memo"], ["records", "Records"]];
type Change = Partial<Settings> | ((now: Settings) => Partial<Settings>);
export type Run = (change: Change, quiet?: boolean) => Promise<string>;

export async function post<T>(url: string, body: unknown): Promise<T> {
  let r: Response;
  try { r = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(60000) }); }
  catch { throw new Error("The server does not answer. Wait a moment and try again."); }
  const data = await r.json().catch(() => null);
  if (r.ok && data) return data;
  throw new Error(typeof data?.detail === "string" ? data.detail : r.status === 422 ? "The server could not read this input." : "The server had a problem. Try again.");
}
function load(): Settings {
  try { return { ...START, ...JSON.parse(sessionStorage.getItem(KEY) ?? "{}") }; } catch { return START; }
}
const route = () => TABS.find(([t]) => t === location.hash.replace(/^#\/?/, ""))?.[0] ?? "plan";
export const go = (tab: string) => { location.hash = `#/${tab}`; };

export function App() {
  const settings = useRef(load()), accepted = useRef(settings.current);
  const [report, setReport] = useState<Report | null>(null);
  const [sample, setSample] = useState<Sample | null>(null);
  const [error, setError] = useState("");
  const [down, setDown] = useState(false);
  const [tab, setTab] = useState(route);
  const turn = useRef(0);

  useEffect(() => { const on = () => setTab(route()); addEventListener("hashchange", on); return () => removeEventListener("hashchange", on); }, []);

  /** Quick presses build on each other. A fault goes back to the last settings the server accepted. With quiet, the caller shows it. */
  const run: Run = useCallback(async (change, quiet = false) => {
    const mine = ++turn.current, now = settings.current, next = { ...now, ...(typeof change === "function" ? change(now) : change) };
    settings.current = next;
    try {
      const r = await post<Report>("/api/plan", next);
      if (mine !== turn.current) return "";
      accepted.current = next; setReport(r); setError("");
      try { sessionStorage.setItem(KEY, JSON.stringify(next)); } catch { /* a large file is simply not kept over a reload */ }
      return "";
    } catch (e) {
      if (mine === turn.current) { settings.current = accepted.current; if (!quiet) setError((e as Error).message); }
      return (e as Error).message;
    }
  }, []);
  const start = useCallback(() => {
    setDown(false); run({});
    fetch("/api/sample", { signal: AbortSignal.timeout(20000) }).then((r) => (r.ok ? r.json() : Promise.reject())).then(setSample).catch(() => setDown(true));
  }, [run]);
  useEffect(start, [start]);

  const ready = report && sample;
  return (
    <>
      <header><div className="wrap bar">
        <strong>Quality spend replay desk</strong>
        <nav>{TABS.map(([id, label]) => <a key={id} href={`#/${id}`} aria-current={tab === id ? "page" : undefined}>{label}</a>)}</nav>
        <button className="quiet" onClick={() => { run(START); go("plan"); }}>Reset sample data</button>
      </div></header>
      <main className="wrap">
        {error && <p className="error" role="alert">{error}</p>}
        {!ready && (error || down) && <p>{!error && "The server does not answer. "}<button className="main" onClick={start}>Try again</button></p>}
        {!ready && !error && !down && <p className="wait">Replaying the changes...</p>}
        {ready && tab === "plan" && <PlanView r={report} s={sample} run={run} />}
        {ready && tab === "defects" && <Defects r={report} s={sample} run={run} quotes={settings.current.quotes} />}
        {ready && tab === "memo" && <Memo text={memo(report, sample)} />}
        {ready && tab === "records" && <Records s={sample} csv={settings.current.csv} run={run} />}
      </main>
      <footer className="wrap">Product areas, changes and defects are invented. The server keeps nothing you type.</footer>
    </>
  );
}

function Memo({ text }: { text: string }) {
  const [said, setSaid] = useState("");
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setSaid("Copied"); } catch { setSaid("This browser does not allow copying. Select the text instead."); }
  };
  return <section><h1>The plan in words, for the CTO and the area leads</h1><div className="row"><button className="main" onClick={copy}>Copy the memo</button><span role="status">{said}</span></div><pre className="memo">{text}</pre></section>;
}
