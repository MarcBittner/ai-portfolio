import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { call, type Account, type Board, type Broken, type Draft, type Line, type Sample, type Written } from "./api";
import { STATUS, bare, headline, memo, money, month, signed } from "./text";

type Work = {
  csv?: string; extra: Line[]; drafts: Record<string, Draft>; writers: Record<string, Omit<Written, "draft">>;
  answers: Record<string, Record<string, string>>; signed: Record<string, string>; threshold: string; allowed: string;
  account: string;
};
const KEEP = "flux-work";
const EXAMPLE = "Example draft, written by hand to show the usual failure";
const EMPTY: Work = { extra: [], drafts: {}, writers: {}, answers: {}, signed: {}, threshold: "5000", allowed: "1000", account: "" };
const ask = (w: Work) => ({
  csv: w.csv ?? null, extra: w.extra, drafts: w.drafts, answers: w.answers, signed: w.signed, account: w.account,
  threshold: Number(w.threshold), allowed: Number(w.allowed),
});
const MARK: Record<string, string> = { refused: "✕", error: "!", question: "?", ready: "→", signed: "✓", reopened: "↺", todo: "·", quiet: "" };

function restore(): Work | null {
  try { return JSON.parse(sessionStorage.getItem(KEEP) ?? "null"); } catch { return null; }
}

export function App() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [work, setWork] = useState<Work>(EMPTY);
  const [board, setBoard] = useState<Board | null>(null);
  const [drill, setDrill] = useState<Broken[] | null>(null);
  const [own, setOwn] = useState("");
  const [json, setJson] = useState("");
  const [said, setSaid] = useState<Record<string, string>>({});
  const [limits, setLimits] = useState({ threshold: "5000", allowed: "1000" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [copied, setCopied] = useState("");
  const paper = useRef<HTMLElement>(null);
  const running = useRef(false);

  // One job at a time: a second click while one runs does nothing, so no answer can overwrite a newer one.
  const run = useCallback(async (label: string, job: () => Promise<void>) => {
    if (running.current) return;
    running.current = true;
    setBusy(label); setError("");
    try { await job(); } catch (e) { setError((e as Error).message); } finally { running.current = false; setBusy(""); }
  }, []);

  const show = useCallback(async (w: Work) => {
    const b = await call<Board>("board", ask(w));
    setWork(w); setBoard(b); setDrill(null); setCopied(""); setLimits({ threshold: w.threshold, allowed: w.allowed });
    setJson(w.drafts[w.account] ? JSON.stringify(w.drafts[w.account], null, 1) : "");
    setSaid(w.answers[w.account] ?? {});
    try { sessionStorage.setItem(KEEP, JSON.stringify(w)); } catch { /* a large ledger does not fit; it is then lost on reload */ }
    return b;
  }, []);

  const start = useCallback((fresh: boolean) => run("Loading", async () => {
    const s = await call<Sample>("sample");
    setSample(s);
    const first: Work = {
      ...EMPTY, drafts: s.drafts, account: s.open,
      writers: { [s.open]: { by: EXAMPLE, model: false, trail: [] } },
    };
    const old = fresh ? null : restore();
    try { await show(old ?? first); } catch (e) { if (!old) throw e; await show(first); }
  }), [run, show]);
  useEffect(() => { void start(false); }, [start]);

  const accounts = board?.accounts ?? [];
  const now = accounts.find((a) => a.account === work.account);
  const toPaper = () => { if (window.innerWidth < 900) paper.current?.scrollIntoView({ behavior: "smooth" }); };

  const open = (account: string) => run("Opening", async () => { await show({ ...work, account }); toPaper(); });
  const without = (rec: Record<string, string>, key: string) => Object.fromEntries(Object.entries(rec).filter(([k]) => k !== key));
  const written = (w: Work, account: string, r: Written): Work => ({
    ...w, drafts: { ...w.drafts, [account]: r.draft }, signed: without(w.signed, account),
    writers: { ...w.writers, [account]: { by: r.by, model: r.model, trail: r.trail } },
  });
  const write = () => run("The agent is writing", async () => {
    await show(written(work, work.account, await call<Written>("draft", ask(work))));
  });
  const writeAll = () => run("The agent is writing", async () => {
    let w = work;
    const todo = accounts.filter((a) => a.why_needed && ["todo", "refused", "reopened"].includes(a.status));
    for (const [i, a] of todo.entries()) {
      setBusy(`The agent is writing ${i + 1} of ${todo.length}: ${bare(a.account)}`);
      w = written(w, a.account, await call<Written>("draft", { ...ask(w), account: a.account }));
    }
    await show(w);
  });
  const repair = () => run("Posting", async () => { await show({ ...work, extra: [...work.extra, ...now!.entry!.lines] }); });
  const answer = () => run("Saving", async () => { await show({ ...work, answers: { ...work.answers, [work.account]: said } }); });
  const sign = () => run("Signing", async () => { await show({ ...work, signed: { ...work.signed, [work.account]: now!.seal! } }); });
  const late = () => run("Posting", async () => {
    await show({ ...work, extra: [...work.extra, sample!.late_bill], account: sample!.late_bill.account });
    toPaper();
  });
  const breakIt = () => run("Breaking the draft", async () => {
    setDrill(await call<Broken[]>("drill", { ...ask(work), draft: work.drafts[work.account] }));
  });
  const checkJson = () => run("Checking", async () => {
    let draft: Draft;
    try { draft = JSON.parse(json); } catch (e) { throw new Error(`This is not valid JSON: ${(e as Error).message}`); }
    if (typeof draft !== "object" || draft === null || Array.isArray(draft)) throw new Error("A draft is a JSON object with a list called drivers.");
    await show(written(work, work.account, { draft, by: "You, or another agent", model: false, trail: [] }));
    toPaper();
  });
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setCopied("Copied."); }
    catch { setCopied("Your browser did not allow it. Select the text and copy it."); }
  };
  const load = (csv: string) => run("Reading", async () => {
    const w: Work = { ...EMPTY, csv, threshold: work.threshold, allowed: work.allowed };
    const b = await call<Board>("board", ask(w));
    const first = b.accounts.find((a) => a.why_needed) ?? b.accounts[0];
    await show({ ...w, account: first.account });
    window.scrollTo({ top: 0, behavior: "smooth" });
  });
  const file = async (f?: File) => {
    if (!f) return;
    if (f.size > 3_500_000) return setError("The file is larger than 3.5 MB. Send two months only.");
    void load(await f.text());
  };

  // Uncited lines matter only where they leave a movement open; the same fee in both months does not.
  const cut = !!board && board.line_count > board.lines.length;
  const cited = new Set(now?.result?.drivers.flatMap((d) => d.lines));
  const open_ = new Map<string, Set<string>>();
  if (now?.result && !cut) {
    for (const party of new Set(board!.lines.map((x) => x.counterparty))) {
      const rest = board!.lines.filter((x) => x.counterparty === party && !cited.has(x.id));
      if (rest.reduce((sum, x) => sum + (x.date.startsWith(board!.current) ? x.cents : -x.cents), 0) !== 0) open_.set(party, new Set(rest.map((x) => x.id)));
    }
  }
  const count = (s: string) => accounts.filter((a) => a.status === s).length;
  const need = accounts.filter((a) => a.why_needed || a.status === "signed" || a.status === "reopened").length;
  const isLate = work.csv !== undefined || work.extra.some((x) => x.id === sample?.late_bill.id);
  const text = board ? memo(accounts, board.prior, board.current) : "";

  return (
    <main>
      <header>
        <div>
          <h1>Flux explanation tie-out</h1>
          <p>For accountants at month end. An AI agent drafts why each cost changed. Code checks the draft against the
            ledger, and a person signs.</p>
        </div>
      </header>

      {error && <p className="alert" role="alert">{error}</p>}
      {busy && <p className="busy" role="status">{busy}…</p>}

      <div className="split">
        {board && now && (<>
          <nav aria-label="Accounts">
            <h2>{month(board.current)} against {month(board.prior)}</h2>
            <p className="soft">{count("signed")} of {need} signed off{count("error") > 0 && `, ${count("error")} with an error in the books`}</p>
            <div className="accounts">{accounts.map((a) => (
              <button key={a.account} className={`account ${a.account === work.account ? "on" : ""}`} aria-current={a.account === work.account}
                disabled={!!busy} onClick={() => void open(a.account)}>
                <span className="name">{a.account}</span><span className="num">{signed(a.change)}</span>
                <span className={`state ${a.status}`}><i>{MARK[a.status]}</i>{STATUS[a.status]}</span>
              </button>
            ))}</div>
            {work.csv !== undefined && <p className="soft">Your ledger. <b>Reset sample data</b> brings the example back.</p>}
          </nav>

          <article ref={paper}>
            <Paper a={now} board={board} by={work.writers[now.account]} hasDraft={!!work.drafts[now.account]} kinds={sample?.kinds ?? {}} allowed={work.allowed} threshold={work.threshold}
              example={now.status === "refused" && work.csv === undefined && work.writers[now.account]?.by === EXAMPLE}
              action={["todo", "refused", "reopened"].includes(now.status) &&
                <button className="main" disabled={!!busy} onClick={() => void write()}>Have the agent write it</button>} />

            {now.entry && (
              <div className="act error-box">
                <h3>Proposed correcting entry</h3>
                <p>{now.entry.why}</p>
                <table className="entry"><tbody>
                  <tr><td>Debit</td><td>{now.entry.debit}</td><td className="num">{money(now.entry.cents)}</td></tr>
                  <tr><td>Credit</td><td>{now.entry.credit}</td><td className="num">{money(now.entry.cents)}</td></tr>
                </tbody></table>
                <button className="main" disabled={!!busy} onClick={() => void repair()}>Post the correcting entry</button>
              </div>
            )}
            {now.questions.length > 0 && (
              <form className="act" onSubmit={(e) => { e.preventDefault(); void answer(); }}>
                <h3>Only a person knows this</h3>
                {now.questions.map((q) => (
                  <label key={q.party}>{q.question}
                    <input value={said[q.party] ?? ""} maxLength={300} placeholder="Your answer goes into the memo as yours" onChange={(e) => setSaid({ ...said, [q.party]: e.target.value })} />
                  </label>
                ))}
                <button className={now.status === "question" ? "main" : ""} disabled={!!busy}>Save answer</button>
              </form>
            )}
            <div className="row act-row">
              {now.status === "ready" && <button className="main" disabled={!!busy} onClick={() => void sign()}>Sign off</button>}
              {now.result?.ok && <button disabled={!!busy} onClick={() => void breakIt()}>Break this draft on purpose</button>}
            </div>
            {drill && (
              <div className="act">
                <h3>{drill.filter((d) => d.caught).length} of {drill.length} broken drafts stopped</h3>
                <div className="scroll"><table><thead><tr><th>What was broken</th><th>Stopped by</th></tr></thead><tbody>
                  {drill.map((d) => <tr key={d.name}><td>{d.name}</td><td>{d.caught ? d.by.join(". ") : <b className="bad">✕ Not stopped</b>}</td></tr>)}
                </tbody></table></div>
              </div>
            )}

            <h3>Ledger lines</h3>
            {cut && <p className="soft">The first {board.lines.length} of {board.line_count.toLocaleString("en-US")} lines are shown. The checks use all of them.</p>}
            <div className="scroll">
              <table className="lines">
                <thead><tr><th>Line</th><th>Date</th><th>Counterparty</th><th className="num">Amount</th><th>Type</th><th>Bill</th><th>Memo</th></tr></thead>
                <tbody>
                  {board.lines.map((x) => {
                    const loose = open_.get(x.counterparty)?.has(x.id);
                    return (
                      <tr key={x.id} className={loose ? "uncited" : ""}>
                        <td>{x.id}{loose && <em>not cited</em>}</td><td>{x.date}</td><td className="party">{x.counterparty}</td><td className="num">{money(x.cents)}</td>
                        <td>{x.source.toLowerCase()}</td><td>{x.ref}</td><td>{x.memo}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            {now.status !== "quiet" && <details>
              <summary>Edit the draft, or paste one from another agent</summary>
              <p className="soft">Each driver names its kind ({Object.keys(sample?.kinds ?? {}).join(", ")}), its lines, its amount and one sentence. A reason needs a quote from the memo of a cited line.</p>
              <textarea aria-label="Draft as JSON" rows={12} value={json} onChange={(e) => setJson(e.target.value)} spellCheck={false} />
              <button disabled={!!busy} onClick={() => void checkJson()}>Check this draft</button>
            </details>}
          </article>
        </>)}
        <div className="row tools">
          <button disabled={!!busy || !board} onClick={() => void writeAll()}>Run the agent on every open account</button>
          <button disabled={!!busy || !board || isLate} onClick={() => void late()}>Post a late bill</button>
          <button disabled={!!busy} onClick={() => void start(true)}>Reset sample data</button>
        </div>
      </div>

      {board && (
        <section>
          <h2>Flux memo</h2>
          <pre>{text}</pre>
          <button onClick={() => void copy()}>Copy memo</button> <span role="status" className="soft">{copied}</span>
        </section>
      )}

      <section>
        <h2>Your limits and your ledger</h2>
        <form className="row fields" onSubmit={(e) => { e.preventDefault(); void run("Checking", async () => { await show({ ...work, ...limits }); window.scrollTo({ top: 0, behavior: "smooth" }); }); }}>
          <label>Explain changes from, $ <input type="number" min={1} value={limits.threshold} onChange={(e) => setLimits({ ...limits, threshold: e.target.value })} /></label>
          <label>May stay open, $ <input type="number" min={0} value={limits.allowed} onChange={(e) => setLimits({ ...limits, allowed: e.target.value })} /></label>
          <button disabled={!!busy}>Apply limits</button>
        </form>
        <p>A ledger is a CSV with the columns <code>id</code>, <code>date</code>, <code>account</code>, <code>counterparty</code>, <code>source</code>, <code>ref</code>,
          {" "}<code>memo</code> and <code>amount</code>, costs as positive numbers. The two latest months are compared. The server does not keep it.
          {sample?.model && " The lines of an account are sent to the connected model when you have the agent write."} <a href="/api/sample-file">Get the sample as a file</a></p>
        <label className="pick">Ledger file <input type="file" accept=".csv,text/csv" onChange={(e) => { void file(e.target.files?.[0]); e.target.value = ""; }} /></label>
        <textarea aria-label="Or paste ledger lines" placeholder="Or paste the lines here, with the column names first" rows={4} value={own} onChange={(e) => setOwn(e.target.value)} />
        <button disabled={!!busy} onClick={() => void load(own)}>Use pasted ledger</button>
      </section>
      <footer>The company, its suppliers and all amounts are invented. Nothing is posted to a real ledger.</footer>
    </main>
  );
}

function Paper({ a, board, by, hasDraft, kinds, allowed, threshold, example, action }: {
  example: boolean; action: ReactNode;
  a: Account; board: Board; by?: Omit<Written, "draft">; hasDraft: boolean; kinds: Record<string, string>; allowed: string; threshold: string;
}) {
  const r = a.result;
  const failed = r?.checks.filter((c) => !c.ok) ?? [];
  const passed = r?.checks.filter((c) => c.ok) ?? [];
  return (
    <>
      <p className="soft">{a.account}: {money(a.prior)} in {month(board.prior)}, {money(a.current)} in {month(board.current)}</p>
      <h2 className="big">{headline(a)}</h2>
      {a.status === "quiet" && <p>The change is below your limit of {money(Number(threshold) * 100)} and no large movements cancel out.</p>}
      {a.status === "reopened" && <p>The ledger, the draft, an answer or your limits changed after the signature.</p>}
      {example && <p>The draft below sounds right and its total ties, but the lines it cites say something else. Let the agent write a new one.</p>}
      {action}
      {r && (
        <>
          {hasDraft && by && (
            <p className="by"><b>{by.model ? "Written by a model" : "Not written by a model"}:</b> {by.by}{by.model && ", checked by code"}</p>
          )}
          <div className="scroll">
            <table className="drivers">
              <thead><tr><th>The draft says</th><th className="num">Amount in the draft</th><th className="num">Its lines make</th></tr></thead>
              <tbody>
                {r.drivers.map((d, i) => (
                  <tr key={i}>
                    <td>{d.text || "(no text)"}<span className="soft cite">{kinds[d.kind] ?? d.kind}. Cites {d.lines.length ? d.lines.slice(0, 8).join(", ") : "no lines"}{d.lines.length > 8 && ` and ${d.lines.length - 8} more`}</span></td>
                    <td className="num">{d.amount === null ? "not a number" : signed(d.amount)}</td>
                    <td className={`num ${d.amount !== d.change ? "bad" : ""}`}>{d.amount !== d.change && "✕ "}{signed(d.change)}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot><tr><td>Explained, of {signed(a.change)} in all. Still open: {signed(r.unexplained)} ({money(Number(allowed) * 100)} allowed)</td>
                <td className="num">{signed(r.explained)}</td><td /></tr></tfoot>
            </table>
          </div>
          <ul className="checks">
            {failed.map((c) => <li key={c.id} className="fail"><b>✕ Failed: {c.name}</b>{c.problems.map((p) => <span key={p}>{p}</span>)}</li>)}
            <li className="pass"><b>✓ {passed.length} of {r.checks.length} checks passed.</b> <span>{passed.map((c) => c.name).join(". ")}{passed.length > 0 && "."}</span></li>
          </ul>
          {by && by.trail.length > 1 && (
            <ol className="trail">
              {by.trail.map((t) => <li key={t.attempt}>Attempt {t.attempt}, {t.by}: {t.ok ? "passed the checks" : `refused. ${t.problems.slice(0, 3).join(" ")}`}</li>)}
            </ol>
          )}
        </>
      )}
    </>
  );
}
