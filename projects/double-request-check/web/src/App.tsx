import { useEffect, useRef, useState } from "react";
import { advise, total, type Row } from "./advice";
import { loadCases, runCheck, runFix, type Case, type CheckResult, type Fix, type Job, type Mode } from "./api";
import { changedLines } from "./diff";
import { headline, Situations, Timeline, worst } from "./Result";

interface Draft { caseId: string; versionId: string; code: string; migration: string; setup: string; rules: string; a: string; b: string }
type Tab = "code" | "setup" | "rules" | "requests";
const TABS: [Tab, string][] = [["code", "Handler"], ["setup", "Tables and rows"], ["rules", "Rules"], ["requests", "Requests"]];
const KEEP = "double-request-check";

const draftOf = (c: Case, versionId = c.versions[0].id): Draft => {
  const v = c.versions.find((x) => x.id === versionId)!;
  return { caseId: c.id, versionId, code: v.code, migration: v.migration ?? "", setup: c.setup, rules: c.rules, a: JSON.stringify(c.a), b: JSON.stringify(c.b) };
};

function kept(): Draft | undefined {
  try {
    const d = JSON.parse(sessionStorage.getItem(KEEP) ?? "null");
    return d && typeof d.code === "string" && typeof d.setup === "string" ? d : undefined;
  } catch {
    return undefined;
  }
}

function jobOf(d: Draft, code = d.code, migration = d.migration): Job {
  const read = (text: string, name: string) => {
    try {
      return JSON.parse(text);
    } catch {
      throw new Error(`Request ${name} is not valid JSON. See the Requests tab.`);
    }
  };
  return { code, setup: migration ? `${d.setup.trimEnd().replace(/;?$/, ";")}\n${migration}` : d.setup, rules: d.rules, a: read(d.a, "A"), b: read(d.b, "B") };
}

export function App() {
  const [cases, setCases] = useState<Case[]>([]);
  const [model, setModel] = useState(false);
  const [draft, setDraft] = useState<Draft>();
  const [tab, setTab] = useState<Tab>("code");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [result, setResult] = useState<CheckResult>();
  const [shown, setShown] = useState<Mode>("alone");
  const [fix, setFix] = useState<Fix & { before: string }>();
  const [rows, setRows] = useState<Row[]>([]);
  const [noMigration, setNoMigration] = useState(false);
  const turn = useRef(0);
  const resultBox = useRef<HTMLElement>(null);

  const current = cases.find((c) => c.id === draft?.caseId);

  const show = (r: CheckResult) => { setResult(r); setShown(worst(r)); };

  /** One action at a time: a newer one makes the answer of an older one worthless. */
  async function act(label: string, work: (mine: () => boolean) => Promise<void>) {
    const id = ++turn.current;
    const mine = () => id === turn.current;
    setBusy(label);
    setError("");
    try {
      await work(mine);
    } catch (e) {
      if (mine()) setError((e as Error).message);
    } finally {
      if (mine()) setBusy("");
    }
  }

  const alone = (d: Draft) => act("alone", async (mine) => {
    const r = await runCheck({ ...jobOf(d), modes: ["alone"] });
    if (mine()) show(r);
  });

  function open(d: Draft, sameCase = false) {
    setDraft(d);
    setTab("code");
    setResult(undefined);
    setFix(undefined);
    if (!sameCase) setRows([]);
    void alone(d);
  }

  function edit(change: Partial<Draft>) {
    turn.current++;
    setBusy("");
    setError("");
    setDraft((d) => d && { ...d, ...change, versionId: "code" in change ? "own" : d.versionId });
    setResult(undefined);
    setFix(undefined);
    setRows([]);
  }

  const load = () => act("load", async () => {
    const data = await loadCases();
    setCases(data.cases);
    setModel(data.model);
    const old = kept();
    const known = old && data.cases.some((c) => c.id === old.caseId);
    open(known ? old : draftOf(data.cases[0]));
  });
  useEffect(() => { void load(); }, []);
  useEffect(() => {
    try { if (draft) sessionStorage.setItem(KEEP, JSON.stringify(draft)); } catch { /* a browser without storage only loses the text on reload */ }
  }, [draft]);

  if (!draft || !current) {
    return <main><p className="notice" role="status">{error || "Loading the sample endpoints."}</p>{error && <button className="primary" onClick={load}>Try again</button>}</main>;
  }

  /** On a phone the result is below the editor, and so are its errors. */
  const goToResult = () => { if (window.innerWidth < 960) requestAnimationFrame(() => resultBox.current?.scrollIntoView({ behavior: "smooth" })); };

  const check = () => act("check", async (mine) => {
    goToResult();
    setFix(undefined);
    const r = await runCheck(jobOf(draft));
    if (!mine()) return;
    show(r);
    goToResult();
  });

  const suggest = () => act("fix", async (mine) => {
    goToResult();
    const f = await runFix(jobOf(draft));
    if (!mine()) return;
    setFix({ ...f, before: draft.code });
    setDraft({ ...draft, versionId: "own", code: f.code, migration: [draft.migration, f.migration].filter(Boolean).join("\n") });
    setTab("code");
    show(f.check);
    goToResult();
  });

  const compare = () => act("compare", async (mine) => {
    const list = current.versions.map((v) => ({ name: v.name, code: v.code, migration: v.migration ?? "" }));
    if (draft.versionId === "own") list.push({ name: "Your version", code: draft.code, migration: draft.migration });
    setRows([]);
    for (const v of list) {
      const r = await runCheck(jobOf(draft, v.code, v.migration)).catch((e) => {
        if (mine()) goToResult();
        throw new Error(`${v.name}: ${e.message}`);
      });
      if (!mine()) return;
      setRows((old) => [...old, { name: v.name, needsMigration: Boolean(v.migration), result: r }]);
    }
  });

  const version = current.versions.find((v) => v.id === draft.versionId);
  const head = result && headline(result);
  const versions = current.versions.length + (draft.versionId === "own" ? 1 : 0);
  const advice = rows.length === versions && busy !== "compare" ? advise(rows, noMigration) : undefined;
  const canFix = result && (result.verdict === "broken" || result.verdict === "errors") && result.modes.together.orders > 0;

  return (
    <main>
      <header>
        <p className="brand"><i className="a" /><i className="b" />Double Request Check</p>
        <h1>The agent's test sends one request. Production sends two.</h1>
        <p className="lead">For engineers who approve backend code written by an AI agent. This runs the code twice on a real PostgreSQL, in each order the two requests can take, and shows the order that breaks.</p>
      </header>

      <div className="pickers">
        <div role="group" aria-label="Endpoint" className="cases">
          {cases.map((c) => (
            <button key={c.id} aria-pressed={c.id === current.id} onClick={() => open(draftOf(c))}><b>{c.name}</b><span>{c.story}</span></button>
          ))}
        </div>
      </div>

      <div className="columns">
        <section className="editor" aria-label="Handler under review">
          <div className="versions" role="group" aria-label="Version of the handler">
            {current.versions.map((v) => (
              <button key={v.id} className="chip" aria-pressed={v.id === draft.versionId}
                onClick={() => open({ ...draft, versionId: v.id, code: v.code, migration: v.migration ?? "" }, true)}>{v.name}</button>
            ))}
            {draft.versionId === "own" && <span className="chip own">Your version</span>}
          </div>
          <p className="idea">{version?.idea ?? (fix ? "The suggested fix is in the editor. Change it as you like and check again." : "Edited text. Press Check every order to run it.")}</p>
          <div className="actions">
            <button className="primary" disabled={!!busy && busy !== "alone"} onClick={check}>{busy === "check" ? "Running the orders..." : "Check every order"}</button>
            <button onClick={() => open(draftOf(current))}>Reset sample data</button>
          </div>
          <div className="tabs" role="tablist">
            {TABS.map(([id, name]) => <button key={id} role="tab" aria-selected={tab === id} onClick={() => setTab(id)}>{name}</button>)}
          </div>
          {tab === "code" && <textarea aria-label="Handler" className="tall" spellCheck={false} value={draft.code} onChange={(e) => edit({ code: e.target.value })} />}
          {tab === "setup" && <textarea aria-label="Tables and rows" className="tall" spellCheck={false} value={draft.setup} onChange={(e) => edit({ setup: e.target.value })} />}
          {tab === "rules" && <>
            <textarea aria-label="Rules" className="tall" spellCheck={false} value={draft.rules} onChange={(e) => edit({ rules: e.target.value })} />
            <p className="hint">Each SELECT returns the rows that must not exist. The comment above it is its name. The table <code>answers</code> holds what each caller was told, <code>outside_calls</code> what cannot be undone.</p>
          </>}
          {tab === "requests" && <div className="requests">
            <label>Request A<textarea spellCheck={false} value={draft.a} onChange={(e) => edit({ a: e.target.value })} /></label>
            <label>Request B<textarea spellCheck={false} value={draft.b} onChange={(e) => edit({ b: e.target.value })} /></label>
          </div>}
          {tab === "code" && draft.migration && <div className="migration"><b>Database change this version needs first</b><code>{draft.migration}</code></div>}
          {tab === "code" && <p className="hint">Paste your own: export one <code>handle(db, input, outside)</code>. <code>db.query</code> and <code>db.transaction</code> answer like TypeORM does. No imports.</p>}
        </section>

      <section className="compare" aria-label="Compare the versions">
          <div className="compare-head">
            <div><h2>Which version do you approve?</h2><p className="hint">Runs each version on your tables, rules and requests, then recommends one.</p></div>
            <label className="check"><input type="checkbox" checked={noMigration} onChange={(e) => setNoMigration(e.target.checked)} /> No database change in this release</label>
            <button className="primary" disabled={!!busy && busy !== "alone"} onClick={compare}>{busy === "compare" ? `Checking ${rows.length + 1} of ${versions}...` : "Compare all versions"}</button>
          </div>
          {advice && <p className={`advice ${advice.pick ? "good" : "bad"}`} role="status"><b>{advice.pick ? `Approve: ${advice.pick}` : "Approve none"}</b> {advice.reason}</p>}
          {rows.length > 0 && <div className="scroll"><table>
            <thead><tr><th>Version</th><th className="num">Orders tried</th><th className="num">Break a rule</th><th className="num">Someone waits</th><th className="num">Caller gets an error</th><th className="num">Steps</th></tr></thead>
            <tbody>{rows.map((r) => (
              <tr key={r.name} className={advice?.pick === r.name ? "on" : ""}>
                <td><b>{r.name}</b>{r.needsMigration && <small>needs a database change first</small>}</td>
                <td className="num">{total(r.result, "orders")}</td>
                <td className={`num ${total(r.result, "broken") ? "red" : ""}`}>{total(r.result, "broken")}</td>
                <td className="num">{total(r.result, "waits")}</td>
                <td className={`num ${total(r.result, "errors") ? "amber" : ""}`}>{total(r.result, "errors")}</td>
                <td className="num">{r.result.steps}</td>
              </tr>
            ))}</tbody>
          </table></div>}
        </section>

        <section className="result" ref={resultBox} aria-live="polite" aria-label="Result">
          {error && <p className="notice error" role="alert">{error}</p>}
          {busy === "check" && <p className="notice" role="status">Two connections are taking turns on PostgreSQL. Most handlers take a few seconds. One with hundreds of orders can take half a minute.</p>}
          {busy === "fix" && <p className="notice" role="status">Writing a fix and running it through the same orders. This can take a minute.</p>}
          {result && head && busy !== "check" && busy !== "fix" && <>
            <div className={`verdict ${head.tone}`}><h2>{head.title}</h2><p>{head.text}</p></div>
            {fix && <div className="fix">
              <p><b>{fix.by === "model" ? "Written by a model" : "Written by plain rules"}:</b> {fix.name}. {fix.why}</p>
              <details><summary>What was tried, and what changed</summary>
                <ul>{fix.tried.map((t, i) => <li key={i}>{t.name}: {t.outcome}</li>)}</ul>
                <pre>{changedLines(fix.before, fix.code).map((l, i) => <span key={i} className={l.mark === "+" ? "add" : l.mark === "-" ? "del" : ""}>{l.mark} {l.text}</span>)}</pre>
              </details>
            </div>}
            <Situations result={result} shown={shown} onShow={setShown} />
            {canFix && <p className="suggest"><button disabled={!!busy} onClick={suggest}>Suggest a fix</button> <span className="hint">{model ? "Your text goes to a model, which writes it. The same check decides if it is shown." : "No model is connected: plain rules write it, the same check tests it."}</span></p>}
            {result.modes[shown].example && <Timeline mode={shown} example={result.modes[shown].example} />}
          </>}
          {!result && !busy && !error && <p className="notice">The text has changed. Press <b>Check every order</b> to run it.</p>}
        </section>
      </div>

      <footer>The endpoints, members and payments are invented. Your text is run and then forgotten. Only this browser tab keeps it.</footer>
    </main>
  );
}
