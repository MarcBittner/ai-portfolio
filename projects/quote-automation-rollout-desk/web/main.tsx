import { PGlite } from "@electric-sql/pglite";
import { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { makeData } from "./data.ts";
import { BREAKPOINTS, load, QUERIES, saveDecisions } from "./db.ts";
import { answerAsk, ASKS, COVERAGE_GATE, EVERYTHING, goLive, PROPOSED, replay, type Rules, type Score } from "./rules.ts";

const data = makeData();
const TABS = ["Map", "Rules", "Customer asks", "SQL", "Go-live note"] as const;
type Tab = (typeof TABS)[number];
type Row = Record<string, unknown>;

const TOUR: { tab: Tab; text: string }[] = [
  { tab: "Map", text: "A made-up parts distributor wants quoting automated. First look at where a request waits: the bars come from a SQL query over 240 past lines." },
  { tab: "Rules", text: "The rules start as the customer asked: send everything. Each past line is replayed and compared with what the buyer really did. Look at the wrong quotes." },
  { tab: "Rules", text: "Turn the checks on and tighten the sliders until no quote is wrong. The gate opens when that holds and enough lines still go out by themselves. One button shows a set that passes." },
  { tab: "Customer asks", text: "An executive asks for a shortcut. Press Test: you get a yes or a no with the numbers behind it." },
  { tab: "SQL", text: "The same data sits in a real Postgres running in your browser. Run a ready query or write your own." },
  { tab: "Go-live note", text: "The note for the customer and for the next engineer is written from the current rules. Copy it and you are done." },
];

const money = (n: number) => `$${n.toLocaleString("en-US")}`;

function Table({ rows }: { rows: Row[] }) {
  if (!rows.length) return <p className="note">No rows.</p>;
  const cols = Object.keys(rows[0]);
  return (
    <div className="scroll">
      <table>
        <thead><tr>{cols.map((c) => <th key={c}>{c.replaceAll("_", " ")}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i}>{cols.map((c) => <td key={c}>{String(r[c] ?? "—")}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

function Result({ s }: { s: Score }) {
  const open = goLive(s);
  return (
    <section className="card" aria-live="polite">
      <h2>Replay of {s.lines} past lines</h2>
      <div className="stats">
        <div className="stat">Sent with no buyer<b>{s.coveragePct}%</b>{s.auto} lines</div>
        <div className="stat">Wrong quotes<b className={s.wrong ? "bad" : "good"}>{s.wrong}</b>{money(s.dollarsAtRisk)} quoted</div>
        <div className="stat">Waiting hours removed<b>{s.hoursSaved.toLocaleString("en-US")}</b>on right quotes</div>
      </div>
      <p className={`gate ${open ? "good" : "bad"}`}>
        {open ? "Go-live gate: OPEN. No wrong quote in the replay." : `Go-live gate: CLOSED. It needs 0 wrong quotes and at least ${COVERAGE_GATE}% sent by themselves.`}
      </p>
      {s.byWrong.map(([k, n]) => <p key={k} className="bad">{n} × {k}</p>)}
      {s.byReason.length > 0 && <p className="note">To a buyer: {s.byReason.map(([k, n]) => `${k.toLowerCase()} ${n}`).join(", ")}.</p>}
    </section>
  );
}

function RuleForm({ rules, set }: { rules: Rules; set: (r: Rules) => void }) {
  const slider = (key: "maxPriceAgeDays" | "minMarginPct" | "tierADiscountPct" | "maxLineValue", label: string, min: number, max: number, step: number, show: (n: number) => string) => (
    <label className="row">
      {label}: <b>{show(rules[key])}</b>
      <input type="range" min={min} max={max} step={step} value={rules[key]} onChange={(e) => set({ ...rules, [key]: Number(e.target.value) })} />
    </label>
  );
  const check = (key: "requireCert" | "holdExport" | "requireStock", label: string) => (
    <label className="check"><input type="checkbox" checked={rules[key]} onChange={(e) => set({ ...rules, [key]: e.target.checked })} />{label}</label>
  );
  return (
    <section className="card">
      <h2>Automation rules</h2>
      {check("holdExport", "Hold export-controlled parts for customers with no licence")}
      {check("requireCert", "Hold parts with no traceability certificate")}
      {check("requireStock", "Hold lines larger than stock")}
      {slider("maxPriceAgeDays", "Reuse a price no older than", 30, 730, 30, (n) => `${n} days`)}
      {slider("minMarginPct", "Margin floor", 0, 30, 1, (n) => `${n}%`)}
      {slider("tierADiscountPct", "Discount for top-tier customers", 0, 10, 1, (n) => `${n}%`)}
      {slider("maxLineValue", "A buyer takes lines over", 5000, 100000, 5000, (n) => money(n))}
      <nav><button onClick={() => set(PROPOSED)}>Show a set that passes</button><button onClick={() => set(EVERYTHING)}>Back to “send everything”</button></nav>
    </section>
  );
}

function note(rules: Rules, s: Score): string {
  const checks = [rules.holdExport && "export hold", rules.requireCert && "certificate check", rules.requireStock && "stock check"].filter(Boolean).join(", ") || "none";
  const next = s.byWrong.length
    ? s.byWrong.map(([k, n]) => `- Fix before go-live: ${n} × ${k.toLowerCase()}`)
    : s.byReason.map(([k, n]) => `- Next to automate: "${k.toLowerCase()}", ${n} lines still reach a buyer`);
  return [
    "ROLLOUT NOTE: quote automation (made-up customer)",
    "",
    `Decision: ${goLive(s) ? "go live" : "do not go live yet"}.`,
    `Replay: ${s.lines} past lines, ${s.auto} sent with no buyer (${s.coveragePct}%), ${s.wrong} wrong, ${s.hoursSaved} waiting hours removed.`,
    `Rules: price age up to ${rules.maxPriceAgeDays} days, margin floor ${rules.minMarginPct}%, top-tier discount ${rules.tierADiscountPct}%, buyer over ${money(rules.maxLineValue)}. Checks on: ${checks}.`,
    "",
    "For the next engineer on this account:",
    ...next,
    "- Check after week one: every auto quote a buyer changed, and why.",
  ].join("\n");
}

function App() {
  const [db, setDb] = useState<PGlite | null>(null);
  const [failed, setFailed] = useState("");
  const [tab, setTab] = useState<Tab>("Map");
  const [tour, setTour] = useState<number | null>(0);
  const [rules, setRules] = useState<Rules>(EVERYTHING);
  const [stages, setStages] = useState<Row[]>([]);
  const [sql, setSql] = useState(QUERIES[1][1]);
  const [rows, setRows] = useState<Row[] | null>(null);
  const [sqlError, setSqlError] = useState("");
  const [asked, setAsked] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const score = useMemo(() => replay(data, rules), [rules]);

  useEffect(() => {
    (async () => {
      const p = new PGlite();
      await load(p, data);
      setStages((await p.query<Row>(BREAKPOINTS)).rows);
      setDb(p);
    })().catch((e) => setFailed(String(e)));
  }, []);

  const run = async (q: string) => {
    if (!db) return;
    setSqlError("");
    try {
      await saveDecisions(db, score.decisions);
      // A transaction that is always rolled back keeps the visitor's SQL from changing the data.
      await db.transaction(async (tx) => {
        const out = await tx.exec(q);
        setRows((out.at(-1)?.rows ?? []).slice(0, 100) as Row[]);
        await tx.rollback();
      });
    } catch (e) {
      setRows(null);
      setSqlError(e instanceof Error ? e.message : String(e));
    }
  };

  const go = (i: number | null) => {
    setTour(i);
    if (i !== null) { setTab(TOUR[i].tab); window.scrollTo(0, 0); }
  };
  const max = Math.max(1, ...stages.map((s) => Number(s.avg_hours)));
  const text = note(rules, score);

  return (
    <main>
      <h1>Quote automation rollout desk</h1>
      <p className="note">Prove the automation on a distributor’s past quote requests before turning it on. Every company, part and price here is made up.</p>
      <nav>
        {TABS.map((t) => <button key={t} className={t === tab ? "on" : ""} onClick={() => setTab(t)}>{t}</button>)}
        <button onClick={() => go(0)}>Guided tour</button>
      </nav>

      {tab === "Map" && (
        <>
          <section className="card">
            <h2>Where a quote request waits (average hours per line)</h2>
            {failed && <p className="bad">The database did not start: {failed}</p>}
            {!failed && !stages.length && <p>Starting Postgres in your browser (a few seconds the first time)…</p>}
            {stages.map((s) => (
              <div key={String(s.stage)}>
                <p>{String(s.stage)}: <b>{String(s.avg_hours)} h</b> <span className="note">({String(s.lines_over_a_shift)} lines over 8 h)</span></p>
                <div className="bar" style={{ width: `${(Number(s.avg_hours) / max) * 100}%` }} />
              </div>
            ))}
          </section>
          <section className="card">
            <h2>Past lines, and what the buyer did</h2>
            <Table rows={data.lines.slice(0, 20).map((l) => ({ line: l.id, part: l.part, qty: l.qty, price_age_days: l.priceAgeDays, buyer: l.buyerAction, note: l.buyerNote }))} />
          </section>
        </>
      )}

      {tab === "Rules" && <div className="two"><Result s={score} /><RuleForm rules={rules} set={setRules} /></div>}

      {tab === "Customer asks" && ASKS.map((a) => {
        const r = asked === a.id ? answerAsk(data, rules, a) : null;
        return (
          <section className="card" key={a.id}>
            <h2>{a.from}</h2>
            <p>“{a.says}”</p>
            <button className="primary" onClick={() => setAsked(a.id)}>Test this ask</button>
            {r && <p className={`gate ${r.verdict === "no" ? "bad" : "good"}`}>{r.text}</p>}
          </section>
        );
      })}

      {tab === "SQL" && (
        <section className="card">
          <h2>Ask the data</h2>
          <p className="note">Tables: customer, part, rfq_line, decision (from your current rules). Changes are rolled back.</p>
          <nav>{QUERIES.map(([name, q]) => <button key={name} disabled={!db} onClick={() => { setSql(q); void run(q); }}>{name}</button>)}</nav>
          <textarea aria-label="SQL" rows={7} value={sql} onChange={(e) => setSql(e.target.value)} />
          <button className="primary" disabled={!db} onClick={() => void run(sql)}>{db ? "Run SQL" : "Starting Postgres…"}</button>
          {sqlError && <p className="bad">{sqlError}</p>}
          {rows && <><p className="note">Rows: {rows.length}</p><Table rows={rows} /></>}
        </section>
      )}

      {tab === "Go-live note" && (
        <section className="card">
          <h2>Go-live note</h2>
          <pre>{text}</pre>
          <button className="primary" onClick={() => navigator.clipboard?.writeText(text).then(() => setCopied(true))}>{copied ? "Copied" : "Copy the note"}</button>
        </section>
      )}

      {tour !== null && (
        <aside className="tour" aria-label="Guided tour">
          <p><b>Step {tour + 1} of {TOUR.length}.</b> {TOUR[tour].text}</p>
          {tour > 0 && <button onClick={() => go(tour - 1)}>Back</button>}
          {tour < TOUR.length - 1 && <button onClick={() => go(tour + 1)}>Next</button>}
          <button onClick={() => go(null)}>Close tour</button>
        </aside>
      )}
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
