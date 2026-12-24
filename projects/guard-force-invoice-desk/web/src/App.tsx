import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, getJson, post, postText, save } from "./api";
import Board from "./Board";
import Detail from "./Detail";
import { ContractTab, FilesTab } from "./Inputs";
import LetterTab from "./LetterTab";
import type { Case, Change, Finding, Review } from "./types";
import { changeText, findingAt, hours, longDate, usd, verdict } from "./view";

const fromUrl = () => TABS[Math.max(0, SLUGS.indexOf(location.hash.slice(1)))];
const KEY = "guard-force-invoice-desk";
const TABS = ["Monday review", "Letter to the vendor", "Contract terms", "Your own files"] as const;
const SLUGS = ["review", "letter", "terms", "files"];
const GROUPS: [Finding["kind"], string][] = [["hold", "Ask for proof first"], ["gap", "Not on the invoice"], ["dispute", "Dispute"]];

function stored(): Case | null {
  try { return JSON.parse(localStorage.getItem(KEY) ?? "null"); } catch { return null; }
}
function keep(c: Case) {
  try { localStorage.setItem(KEY, JSON.stringify(c)); } catch { /* private windows may refuse storage; the page still works */ }
}

export default function App() {
  const [now, setNow] = useState<{ case: Case; review: Review } | null>(null);
  const [past, setPast] = useState<{ case: Case; review: Review }[]>([]);
  const [tab, setTab] = useState<(typeof TABS)[number]>(fromUrl);
  const [picked, setPicked] = useState("");
  const [change, setChange] = useState<Change | null>(null);
  const [error, setError] = useState("");
  const [refused, setRefused] = useState("");
  const [busy, setBusy] = useState(false);
  const detail = useRef<HTMLDivElement>(null);
  const banner = useRef<HTMLParagraphElement>(null);

  const show = useCallback((next: { case: Case; review: Review }) => { setNow(next); keep(next.case); }, []);

  useEffect(() => {
    const back = () => { setTab(fromUrl()); setError(""); };
    window.addEventListener("popstate", back);
    return () => window.removeEventListener("popstate", back);
  }, []);
  const open = (t: (typeof TABS)[number]) => {
    if (t !== tab) history.pushState(null, "", `#${SLUGS[TABS.indexOf(t)]}`);
    setTab(t);
    setError("");
  };

  const run = useCallback(async (job: () => Promise<void>, tell = setError) => {
    setBusy(true);
    setError("");
    setRefused("");
    try { await job(); } catch (e) { tell(e instanceof Error ? e.message : String(e)); } finally { setBusy(false); }
  }, []);

  const loadSample = useCallback(async () => {
    const { case: c } = await getJson<{ case: Case }>("/api/sample");
    show({ case: c, review: await post<Review>("/api/review", c) });
    setChange(null);
    setPicked("");
  }, [show]);

  const start = useCallback(() => run(async () => {
    const mine = stored();
    if (mine) {
      try {
        return show({ case: mine, review: await post<Review>("/api/review", mine) });
      } catch (e) {
        if (!(e instanceof ApiError) || e.status !== 422) throw e;
      }
    }
    await loadSample();
  }), [run, show, loadSample]);
  useEffect(() => { start(); }, [start]);

  useEffect(() => { if (change) banner.current?.scrollIntoView({ behavior: "smooth", block: "start" }); }, [change]);

  if (!now) {
    return <main className="wrap"><h1>Guard force invoice desk</h1>
      {error ? <p className="error" role="alert">{error} <button onClick={start}>Try again</button></p> : <p>Checking the week…</p>}</main>;
  }
  const { case: c, review: r } = now;
  const m = r.money;
  const current = r.findings.find((f) => f.id === picked) ?? r.findings[0];

  const holds = r.findings.filter((f) => f.kind === "hold");
  const pick = (f?: Finding, jump = window.innerWidth < 900) => {
    if (!f) return;
    setPicked(f.id);
    setRefused("");
    if (jump) setTimeout(() => detail.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 0);
  };
  const decide = (action: object) => run(async () => {
    const d = await post<{ case: Case; review: Review; change: Change }>("/api/decide", c, action);
    setPast([...past, now]);
    show(d);
    setChange(d.change);
  }, setRefused);
  const apply = async (next: Case) => {
    const review = await post<Review>("/api/review", next);
    setPast([...past, now]);
    show({ case: next, review });
    setChange(null);
    setPicked("");
    open(TABS[0]);
    window.scrollTo(0, 0);
  };
  const undo = () => { setError(""); setRefused(""); show(past[past.length - 1]); setPast(past.slice(0, -1)); setChange(null); };

  return (
    <main className="wrap">
      <header>
        <div>
          <h1>Guard force invoice desk</h1>
          <p className="sub">Invoice {r.invoice || "without a number"}, week from {longDate(r.period_text[0].slice(0, 10))}</p>
          <p className="lead">For the corporate security manager who signs off the guard vendor's weekly invoice. Each billed hour is checked against post orders, clock records and officer credentials.</p>
        </div>
        <div className="row">
          <button onClick={undo} disabled={!past.length || busy}>Undo</button>
          <button onClick={() => run(async () => { await loadSample(); setPast([...past, now]); open(TABS[0]); })} disabled={busy}>Reset sample data</button>
        </div>
      </header>
      <nav>{TABS.map((t) => <button key={t} className={t === tab ? "on" : ""} aria-current={t === tab ? "page" : undefined}
        onClick={() => open(t)}>{t}</button>)}</nav>
      {error && <p className="error" role="alert">{error}</p>}

      {tab === TABS[0] && <>
        {change && <p ref={banner} className="change" role="status"><b>{change.about}.</b> {changeText(change)}</p>}
        <section className="verdict">
          <div className="say">
            <h2>{verdict(r)}</h2>
            <dl className="sum">
              <div><dt>Billed</dt><dd>{usd(m.billed)}</dd></div>
              <div><dt>Disputed</dt><dd>- {usd(m.disputed)}</dd></div>
              <div><dt>Held for proof</dt><dd>- {usd(m.held)}</dd></div>
              <div><dt>Service credit{m.credit_capped ? " (capped)" : ""}</dt><dd>- {usd(m.credit)}</dd></div>
              <div className="total"><dt>Pay now</dt><dd>{usd(m.pay_now)}</dd></div>
            </dl>
            {r.budget !== null && <p className="small">Weekly budget {usd(r.budget)}: as billed {gap(r.budget - m.billed)}, as decided {gap(r.budget - m.pay_now)}.</p>}
            {r.notes.map((n) => <p className="note" key={n}>{n}</p>)}
            <div className="row">
              {holds.length ? <button className="main" onClick={() => pick(holds[0], true)}>Decide on held hours ({holds.length})</button>
                : <button className="main" onClick={() => open(TABS[1])}>Go to the letter</button>}
              <button onClick={() => run(async () => save("payment-decision.csv", await postText("/api/decision.csv", c), "text/csv"))}
              disabled={busy}>Download payment decision</button>
            </div>
          </div>
          <div className={`step ${r.step.code}`}>
            <p className="small">Vendor step under the contract</p>
            <h3>{r.step.title}</h3>
            <ul>{r.step.reasons.map((x) => <li key={x}>{x}</li>)}</ul>
            {m.held > 0 && <p><b>If no proof comes by {longDate(r.decide_by)}:</b> {r.worst.step.title.toLowerCase()}, fill rate {r.worst.fill.toFixed(2)}%, pay {usd(r.worst.pay_now)}.</p>}
          </div>
        </section>

        <Board review={r} onPick={(p, s) => pick(findingAt(r.findings, p, s))} current={current} />

        <section className="work">
          <div className="list">
            {!r.findings.length && <p>Every billed hour matches an order, a clock record and a valid credential.</p>}
            {GROUPS.map(([kind, title]) => {
              const rows = r.findings.filter((f) => f.kind === kind);
              return rows.length > 0 && <div key={kind}>
                <h3>{title} <span className="count">{rows.length}</span></h3>
                {rows.map((f) => <button key={f.id} className={`item ${f.id === current?.id ? "on" : ""}`} onClick={() => pick(f)}>
                  <span><b>{f.title}</b><br />{f.post_name}, {f.when}{f.officer && `, officer ${f.officer}`}</span>
                  <span className="amount">{f.kind === "gap" ? hours(f.minutes) : usd(f.cents)}{f.critical && <small>critical post</small>}</span>
                </button>)}
              </div>;
            })}
          </div>
          <div ref={detail} className="detail">{current && <Detail key={current.id} f={current} busy={busy} error={refused} decide={decide} />}</div>
        </section>
      </>}
      {tab === TABS[1] && <LetterTab key={JSON.stringify(c)} c={c} />}
      <div hidden={tab !== TABS[2]}><ContractTab key={JSON.stringify(c)} c={c} apply={apply} /></div>
      <div hidden={tab !== TABS[3]}><FilesTab key={JSON.stringify(c)} c={c} apply={apply} /></div>
      <footer>The sample data is invented. Your changes stay in this browser; the server keeps nothing.</footer>
    </main>
  );
}

const gap = (cents: number) => (cents >= 0 ? `${usd(cents)} under` : `${usd(-cents)} over`);
