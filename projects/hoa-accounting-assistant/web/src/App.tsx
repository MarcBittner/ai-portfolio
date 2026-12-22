import { useEffect, useState } from "react";
import { Answer, type Result } from "./Answer";

const EXAMPLES = [
  "How much is the late fee?",
  "What does unit 103 owe?",
  "Draft a late fee for unit 103",
  "Draft a late fee for unit 104",
  "Set up a payment plan for unit 103",
];
const TABS = ["Ask", "Approvals", "Data quality", "Retrieval eval"] as const;
type Tab = (typeof TABS)[number];

async function api<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(path, body === undefined ? undefined : {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(`request failed (${r.status})`);
  return r.json();
}

const usd = (cents: number) => `$${(cents / 100).toFixed(2)}`;

export function App() {
  const [tab, setTab] = useState<Tab>("Ask");
  return (
    <main>
      <h1>HOA accounting assistant</h1>
      <p>
        Answer owner and board questions from the association's ledger and governing documents,
        and draft the accounting action for a person to approve. All data is made up.
      </p>
      <nav>
        {TABS.map((t) => (
          <button key={t} className={t === tab ? "on" : ""} aria-pressed={t === tab}
            onClick={() => setTab(t)}>{t}</button>
        ))}
      </nav>
      <div hidden={tab !== "Ask"}><AskTab /></div>
      {tab === "Approvals" && <Approvals />}
      {tab === "Data quality" && <Quality />}
      {tab === "Retrieval eval" && <Evaluation />}
    </main>
  );
}

function AskTab() {
  const [question, setQuestion] = useState(EXAMPLES[0]);
  const [flags, setFlags] = useState({ use_model: true, hybrid: true, actions: true });
  const [result, setResult] = useState<Result | null>(null);
  const [state, setState] = useState<"idle" | "busy" | string>("idle");

  async function run(q: string) {
    setQuestion(q);
    setState("busy");
    setResult(null);
    try {
      setResult(await api<Result>("/api/ask", { question: q, ...flags }));
      setState("idle");
    } catch (e) {
      setState(`${(e as Error).message}. Try again.`);
    }
  }

  return (
    <>
      <div className="row">
        {EXAMPLES.map((q) => (
          <button key={q} disabled={state === "busy"} onClick={() => run(q)}>{q}</button>
        ))}
      </div>
      <form onSubmit={(e) => { e.preventDefault(); run(question); }}>
        <label htmlFor="q">Question</label>
        <input id="q" value={question} minLength={3} maxLength={300}
          onChange={(e) => setQuestion(e.target.value)} />
        <button disabled={state === "busy"}>Ask</button>
      </form>
      <fieldset>
        <legend>Feature flags</legend>
        {([["use_model", "Language model"], ["hybrid", "Hybrid retrieval"],
          ["actions", "Draft actions"]] as const).map(([k, label]) => (
          <label key={k}>
            <input type="checkbox" checked={flags[k]}
              onChange={(e) => setFlags({ ...flags, [k]: e.target.checked })} /> {label}
          </label>
        ))}
      </fieldset>
      <div aria-live="polite">
        {state === "busy" && <p>Working… the free model can take a little while.</p>}
        {state !== "busy" && state !== "idle" && <p className="warn">{state}</p>}
        {result && <Answer result={result} />}
      </div>
    </>
  );
}

function useLoad<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [n, setN] = useState(0);
  useEffect(() => { api<T>(path).then(setData); }, [path, n]);
  return [data, () => setN((x) => x + 1)] as const;
}

type Drafts = {
  drafts: { id: string; summary: string; basis: string; status: string; lineage: string[] }[];
};

function Approvals() {
  const [data, reload] = useLoad<Drafts>("/api/drafts");
  if (!data) return <p>Loading…</p>;
  return (
    <>
      {!data.drafts.length && <p>No drafts yet. Ask for a late fee for unit 103.</p>}
      {data.drafts.map((d) => (
        <section className="card" key={d.id}>
          <p><strong>{d.id}</strong> {d.summary}</p>
          <p className="muted">
            Basis {d.basis} · {d.lineage.length} source rows · {d.status}
          </p>
          {d.status === "waiting for approval" && [true, false].map((approve) => (
            <button key={String(approve)}
              onClick={() => api(`/api/drafts/${d.id}`, { approve }).then(reload)}>
              {approve ? "Approve" : "Reject"}
            </button>
          ))}
        </section>
      ))}
      <button onClick={() => api("/api/reset", {}).then(reload)}>Reset demo</button>
    </>
  );
}

type Pipeline = {
  bronze: number; silver: number;
  rejected: { row: string; source: string; ref: string; reason: string }[];
  gold: { unit: string; owner: string; balance: number; unposted: number }[];
  freshness: { source: string; age_days: number; limit_days: number; stale: boolean }[];
  metrics: Record<string, number | null>;
};

function Table({ head, rows }: { head: string[]; rows: (string | number)[][] }) {
  return (
    <div className="scroll">
      <table>
        <thead><tr>{head.map((h) => <th key={h}>{h}</th>)}</tr></thead>
        <tbody>
          {rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>)}
        </tbody>
      </table>
    </div>
  );
}

function Quality() {
  const [d] = useLoad<Pipeline>("/api/data");
  if (!d) return <p>Loading…</p>;
  return (
    <>
      <p>Bronze {d.bronze} raw rows → Silver {d.silver} clean rows → Gold {d.gold.length} unit
        accounts. {d.rejected.length} rows rejected.</p>
      <h2>Rejected rows</h2>
      <Table head={["Row", "Source", "Reference", "Reason"]}
        rows={d.rejected.map((r) => [r.row, r.source, r.ref, r.reason])} />
      <h2>Gold: unit accounts</h2>
      <Table head={["Unit", "Owner", "Balance", "Unposted bank deposit"]}
        rows={d.gold.map((a) => [a.unit, a.owner, usd(a.balance), usd(a.unposted)])} />
      <h2>Freshness</h2>
      <Table head={["Source", "Age (days)", "Limit", "State"]}
        rows={d.freshness.map((f) => [f.source, f.age_days, f.limit_days,
          f.stale ? "STALE" : "fresh"])} />
      <h2>Since last reset</h2>
      <Table head={["Measure", "Value"]}
        rows={Object.entries(d.metrics).map(([k, v]) => [k.replaceAll("_", " "), v ?? "-"])} />
    </>
  );
}

type Eval = Record<string, {
  hit_at_1: number; hit_at_3: number; total: number;
  rows: { question: string; expected: string; rank: number | null }[];
}>;

function Evaluation() {
  const [d] = useLoad<Eval>("/api/eval");
  if (!d) return <p>Loading…</p>;
  const modes = Object.keys(d);
  return (
    <>
      <p>Ten hand-written questions, each with the section that should be found.</p>
      <Table head={["Retriever", "Right section first", "Right section in top 3"]}
        rows={modes.map((m) => [m, `${d[m].hit_at_1}/${d[m].total}`,
          `${d[m].hit_at_3}/${d[m].total}`])} />
      <h2>Rank of the right section</h2>
      <Table head={["Question", "Expected", ...modes]}
        rows={d[modes[0]].rows.map((r, i) => [r.question, r.expected,
          ...modes.map((m) => d[m].rows[i].rank ?? "miss")])} />
    </>
  );
}
