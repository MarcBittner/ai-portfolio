import { useEffect, useRef, useState } from "react";
import { countKeys, loadSample, runBench, type Bench, type Counted, type QueryIn, type Sample, type Setup, type Spread, type Step } from "./api";
import { gb, million, reasons, spreadStory, times, whole } from "./view";

const KEEP = "synapse-hash-key-bench";
const EXAMPLE = "customer_key,rows\n-1,31400000\n20417,8200\n9921,7900\n77310,7450\n4402,7100\n18836,6900\n60215,6650\n31,6500";

function kept(): Setup | undefined {
  try {
    const s = JSON.parse(sessionStorage.getItem(KEEP) ?? "null");
    return s?.designs && Array.isArray(s.queries) ? s : undefined;
  } catch {
    return undefined;
  }
}
const setupOf = ({ designs, loads, queries, guests, move_factor }: Setup): Setup => ({ designs, loads, queries, guests, move_factor });
const columnOf = (design: string) => design.match(/HASH\((\w+)/)?.[1] ?? "";

function Bars({ spread, column, label }: { spread: Spread; column: string; label: string }) {
  const most = Math.max(...spread.rows);
  const average = spread.rows.reduce((a, b) => a + b, 0) / spread.rows.length;
  const story = spreadStory(spread, column);
  return (
    <figure className="bars">
      <svg viewBox="0 0 600 150" preserveAspectRatio="none" role="img" aria-label={`${label}. ${story.text}`}>
        {spread.rows.map((n, i) => {
          const h = most ? (n / most) * 146 : 0;
          return <rect key={i} x={i * 10 + 1} y={150 - h} width={8} height={h} className={story.hot && n > average * 1.5 ? "hot" : ""}><title>{`Distribution ${i + 1}: ${whole(n)} rows`}</title></rect>;
        })}
        <line x1="0" x2="600" y1={150 - (average / (most || 1)) * 146} y2={150 - (average / (most || 1)) * 146} />
      </svg>
      <div className="axis"><span>1</span><span>dashed line: an even share, {million(average)} rows</span><span>60</span></div>
      <figcaption className={story.hot ? "red" : ""}>{story.text}</figcaption>
    </figure>
  );
}

const Steps = ({ steps }: { steps: Step[] }) => (
  <ol className="steps">{steps.map((s, i) => (
    <li key={i} className={s.kind.endsWith("Move") ? "move" : ""}><b>{s.kind}</b><span>{s.text}</span><i>{gb(s.gb)}</i></li>
  ))}</ol>
);

export function App() {
  const [sample, setSample] = useState<Sample>();
  const [setup, setSetup] = useState<Setup>();
  const [bench, setBench] = useState<Bench>();
  const [table, setTable] = useState("fact_order_line");
  const [rung, setRung] = useState(0);
  const [open, setOpen] = useState<number>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [pasted, setPasted] = useState(EXAMPLE);
  const [counted, setCounted] = useState<Counted>();
  const [countError, setCountError] = useState("");
  const turn = useRef(0);

  const load = () => {
    setError("");
    loadSample().then((s) => { setSample(s); setSetup(kept() ?? setupOf(s)); }, (e: Error) => setError(e.message));
  };
  useEffect(load, []);
  useEffect(() => {
    if (!setup) return;
    try { sessionStorage.setItem(KEEP, JSON.stringify(setup)); } catch { /* without storage a reload starts from the sample */ }
    const id = ++turn.current;
    setBusy(true);
    const wait = setTimeout(() => {
      runBench(setup).then(
        (b) => { if (id === turn.current) { setBench(b); setError(""); setRung((r) => Math.min(r, b.rungs.length - 1)); } },
        (e: Error) => { if (id === turn.current) setError(e.message); },
      ).finally(() => { if (id === turn.current) setBusy(false); });
    }, 250);
    return () => clearTimeout(wait);
  }, [setup]);

  if (!sample || !setup || !bench) {
    return <main><h1>Synapse Hash Key Bench</h1><p className={error ? "notice bad" : "notice"} role="status">{error || "Counting the sample rows."}</p>
      {error && <button className="primary" onClick={() => { if (sample) setSetup(setupOf(sample)); else load(); }}>{sample ? "Reset sample data" : "Try again"}</button>}</main>;
  }

  const change = (part: Partial<Setup>) => { setNote(""); setSetup({ ...setup, ...part }); };
  const changeQuery = (i: number, part: Partial<QueryIn>) => change({ queries: setup.queries.map((q, k) => (k === i ? { ...q, ...part } : q)) });
  const today = bench.rungs[0];
  const chosen = bench.rungs[rung] ?? today;
  const info = sample.tables.find((t) => t.name === table)!;
  const after = rung > 0 ? chosen.tables[table] : undefined;
  const reset = () => { setSetup(setupOf(sample)); setTable("fact_order_line"); setRung(0); setOpen(undefined); setNote("The sample is back."); };
  const use = () => {
    setNote(`${chosen.changed.join(", ")} now ${chosen.changed.length > 1 ? "have" : "has"} the new design. ${gb(today.cost)} GB a week became ${gb(chosen.cost)} GB.`);
    setSetup({ ...setup, designs: chosen.designs });
    setRung(0);
  };
  const copy = () => navigator.clipboard.writeText(chosen.script).then(() => setNote("The script is copied."), () => setNote("The browser did not allow copying. Select the text and copy it."));
  const count = () => { setCountError(""); countKeys(pasted).then(setCounted, (e: Error) => { setCounted(undefined); setCountError(e.message); }); };

  return (
    <main>
      <header>
        <p className="brand">Synapse Hash Key Bench</p>
        <h1>A query is as slow as the fullest of its 60 distributions.</h1>
        <p className="lead">For the data engineer who owns a Synapse dedicated SQL pool. It counts where your rows land for each hash key, works out which queries have to move data, and tells you which tables are worth rebuilding first.</p>
      </header>

      <div className="columns">
        <section aria-label="Tables today">
          <h2>1. Tables today</h2>
          <div className="scroll"><table>
            <thead><tr><th>Table</th><th className="num">Rows</th><th>Distribution</th><th className="num">Fullest</th></tr></thead>
            <tbody>{sample.tables.map((t) => {
              const s = bench.tables[t.name];
              return (
                <tr key={t.name} className={t.name === table ? "on" : ""}>
                  <td><button className="link" aria-pressed={t.name === table} onClick={() => setTable(t.name)}>{t.name}</button></td>
                  <td className="num">{million(t.rows)}</td>
                  <td><select aria-label={`Distribution of ${t.name}`} value={setup.designs[t.name]} onChange={(e) => { setTable(t.name); change({ designs: { ...setup.designs, [t.name]: e.target.value } }); }}>
                    {t.options.map((o) => <option key={o}>{o}</option>)}
                  </select></td>
                  <td className={`num ${s.skew >= 1.5 ? "red" : ""}`}>{times(s.skew)}</td>
                </tr>
              );
            })}</tbody>
          </table></div>
          <h3>{table} on its 60 distributions, {setup.designs[table]}</h3>
          <Bars spread={bench.tables[table]} column={columnOf(setup.designs[table])} label={`${table} today`} />
          <p className="hint">{info.columns.map((c) => `${c.name} ${c.type}`).join(", ")}</p>
          <div className="knobs">
            <label>Orders without an account
              <select value={setup.guests} onChange={(e) => change({ guests: Number(e.target.value) })}>{sample.shares.map((s) => <option key={s} value={s}>{s}%</option>)}</select>
            </label>
            <label>Moving 1 GB costs as much as reading
              <select value={setup.move_factor} onChange={(e) => change({ move_factor: Number(e.target.value) })}>{[1, 2, 4, 8].map((s) => <option key={s} value={s}>{s} GB</option>)}</select>
            </label>
            <button onClick={reset}>Reset sample data</button>
          </div>
        </section>

        <section aria-label="What to rebuild" aria-busy={busy}>
          <h2>2. What to rebuild first</h2>
          {error && <p className="notice bad" role="alert">{error} The numbers below are from before this change.</p>}
          <p className="total"><b>{gb(today.cost)} GB</b> a week go through the busiest distribution today{busy ? ", counting again..." : "."}</p>
          {bench.rungs.length === 1
            ? <p className="notice good">No rebuild saves 1% of the week. Keep these designs.</p>
            : <div className="ladder" role="group" aria-label="Number of rebuilds">
              {bench.rungs.map((r, i) => (
                <button key={i} aria-pressed={i === rung} onClick={() => { setRung(i); if (i && !r.changed.includes(table)) setTable(r.changed[0]); }}>
                  <b>{i === 0 ? "No rebuild" : i === 1 ? "Rebuild 1 table" : `Rebuild ${i} tables`}</b>
                  <span className="meter"><i style={{ width: `${(r.cost / today.cost) * 100}%` }} /></span>
                  <span>{gb(r.cost)} GB{i ? `, saves ${gb(bench.rungs[i - 1].cost - r.cost)} more` : ""}</span>
                </button>
              ))}
            </div>}
          {rung > 0 && <>
            <ul className="reasons">{reasons(bench, chosen, setup.queries).map((r) => <li key={r}>{r}</li>)}
              {chosen.copying > 0.005 && <li>Copies of replicated tables have to be built again after each load: {gb(chosen.copying)} GB a week, already counted.</li>}</ul>
            {after && <><h3>{table} after the rebuild, {chosen.designs[table]}</h3><Bars spread={after} column={columnOf(chosen.designs[table])} label={`${table} after the rebuild`} /></>}
            <div className="row"><button className="primary" onClick={use}>Use this design</button><button onClick={copy}>Copy the script</button></div>
            <details><summary>Show the change script</summary><pre>{chosen.script}</pre></details>
          </>}
          {note && <p className="notice good" role="status">{note}</p>}
          <p className="hint">A further rebuild is listed only when it saves at least 1% of today's week. The cost of a step is the GB that the busiest distribution reads, joins or receives.</p>
        </section>
      </div>

      <section aria-label="Workload">
        <h2>3. The week's queries</h2>
        <div className="scroll"><table className="queries">
          <thead><tr><th>Query</th><th className="num">Runs a week</th><th className="num">One run, GB read</th><th className="num">GB moved</th><th className="num">Week today</th>{rung > 0 && <th className="num">After the rebuild</th>}</tr></thead>
          <tbody>{setup.queries.map((q, i) => {
            const cost = today.queries.find((c) => c.index === i), next = chosen.queries.find((c) => c.index === i);
            const wrong = bench.problems[i];
            return [
              <tr key={i} className={open === i ? "on" : ""}>
                <td><button className="link" aria-expanded={open === i} onClick={() => setOpen(open === i ? undefined : i)}>{q.name}</button>{wrong && <small className="red">{wrong} It is left out of the totals.</small>}</td>
                <td className="num"><input type="number" min={0} max={100000} aria-label={`Runs a week of ${q.name}`} value={q.runs} onChange={(e) => changeQuery(i, { runs: Math.min(100000, Math.max(0, Math.round(Number(e.target.value) || 0))) })} /></td>
                <td className="num">{cost ? gb(cost.read) : "–"}</td>
                <td className={`num ${cost && cost.moved > 0.05 ? "red" : ""}`}>{cost ? gb(cost.moved) : "–"}</td>
                <td className="num"><b>{cost ? gb(cost.week) : "–"}</b></td>
                {rung > 0 && <td className="num green"><b>{next ? gb(next.week) : "–"}</b></td>}
              </tr>,
              open === i && <tr key={`${i}o`} className="detail"><td colSpan={rung > 0 ? 6 : 5}>
                <div className="plan">
                  <label>SQL, yours if you like<textarea spellCheck={false} value={q.sql} onChange={(e) => changeQuery(i, { sql: e.target.value })} /></label>
                  {cost && <div><h3>Steps today</h3><Steps steps={cost.steps} /></div>}
                  {rung > 0 && next && <div><h3>Steps after the rebuild</h3><Steps steps={next.steps} /></div>}
                </div>
                <button disabled={setup.queries.length === 1} onClick={() => { setOpen(undefined); change({ queries: setup.queries.filter((_, k) => k !== i) }); }}>Remove this query</button>
              </td></tr>,
            ];
          })}</tbody>
        </table></div>
        <p className="row"><button disabled={setup.queries.length >= 12} onClick={() => { setOpen(setup.queries.length); change({ queries: [...setup.queries, { name: `My query ${setup.queries.length + 1}`, runs: 50, sql: "SELECT o.payment_type, COUNT(*) AS orders\nFROM fact_order o\nJOIN dim_customer c ON c.customer_key = o.customer_key\nGROUP BY o.payment_type" }] }); }}>Add a query</button>
          <span className="hint">Open a query to see its steps and edit its SQL. It is parsed and counted on {whole(300000)} sample order lines. One sample row of the large tables stands for {sample.scale} rows.</span></p>
      </section>

      <section aria-label="Your own key">
        <h2>4. Check a key from your own pool</h2>
        <p className="hint">Run this on your pool and paste the result: <code>SELECT TOP 20000 my_key, COUNT_BIG(*) FROM dbo.my_table GROUP BY my_key ORDER BY COUNT_BIG(*) DESC</code></p>
        <div className="own">
          <div><textarea aria-label="Keys and their number of rows" spellCheck={false} value={pasted} onChange={(e) => setPasted(e.target.value)} /><button className="primary" onClick={count}>Spread these keys</button></div>
          <div>{countError && <p className="notice bad" role="alert">{countError}</p>}
            {counted && <><Bars spread={counted} column="the key" label="Your key" />
              <p>{counted.largest_key_skew >= 1.5
                ? `The largest key alone is ${times(counted.largest_key_skew)} an even share. No hash function can split one key. Take another column, or give these rows a key of their own.`
                : counted.keys < 600 ? `Only ${whole(counted.keys)} keys: ${counted.empty} distributions stay empty. Paste more keys or take a column with more values.` : "No single key is too large. This column can work if your joins use it."}</p></>}
            {!counted && !countError && <p className="notice">Press <b>Spread these keys</b> to see the pasted keys on 60 distributions.</p>}
          </div>
        </div>
      </section>
      <footer>The store, its orders and its customers are invented. This page is no Microsoft product and does not connect to a pool. DuckDB's hash stands in for the pool's own, so your hot distribution will have another number.</footer>
    </main>
  );
}
