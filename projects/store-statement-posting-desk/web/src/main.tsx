import { StrictMode, useCallback, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { api, ApiError, money, plural, usd, type CauseDetail, type Day, type Statement } from "./api";
import { Cause } from "./Cause";
import { CheckPanel } from "./CheckPanel";
import { StatementPanel } from "./StatementPanel";
import "./style.css";

type View = { kind: "cause" | "statement"; id: string } | { kind: "check" } | { kind: "none" };
interface Notice { tone: "good" | "warn" | "bad"; text: string; reasons?: string[] }

const stateWord = { held: "Held", stopped: "Stopped", ready: "Ready", posted: "Posted" };

function App() {
  const [day, setDay] = useState<Day | null>(null);
  const [view, setView] = useState<View>({ kind: "none" });
  const [cause, setCause] = useState<CauseDetail | null>(null);
  const [statement, setStatement] = useState<Statement | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [fault, setFault] = useState("none");
  const [busy, setBusy] = useState(false);
  const wanted = useRef("");
  const panel = useRef<HTMLDivElement>(null);

  const fail = useCallback((e: unknown) => {
    const err = e instanceof ApiError ? e : new ApiError(String(e), [], 0);
    setNotice({ tone: "bad", text: err.message, reasons: err.reasons });
  }, []);

  const show = useCallback(async (next: View, scroll = false) => {
    const key = JSON.stringify(next);
    wanted.current = key;
    try {
      if (next.kind === "cause") {
        const d = await api.cause(next.id);
        if (wanted.current !== key) return;
        setCause(d);
      } else if (next.kind === "statement") {
        const d = await api.statement(next.id);
        if (wanted.current !== key) return;
        setStatement(d);
      }
      setView(next);
      if (scroll && window.matchMedia("(max-width: 900px)").matches) panel.current?.scrollIntoView({ behavior: "smooth" });
    } catch (e) {
      fail(e);
      setView({ kind: "none" });
      void api.day().then(setDay, () => undefined);
    }
  }, [fail]);

  const open = (next: View) => { setNotice(null); void show(next, true); };

  const first = useCallback((d: Day) => show(d.causes[0] ? { kind: "cause", id: d.causes[0].id } : { kind: "statement", id: d.statements[0].store }), [show]);

  useEffect(() => { api.day().then((d) => { setDay(d); return first(d); }).catch(fail); }, [first, fail]);

  const act = async (work: () => Promise<void>) => {
    setBusy(true); setNotice(null);
    try { await work(); } catch (e) { fail(e); }
    setBusy(false);
  };

  const reset = () => act(async () => {
    const d = await api.reset();
    setDay(d); setFault("none");
    await first(d);
    setNotice({ tone: "good", text: "The sample day is back as it was." });
  });

  const applyFix = (fix: string) => act(async () => {
    if (!cause) return;
    try {
      const r = await api.fix(cause.id, fix, cause.fingerprint);
      setDay(r.day);
      if (r.frees.length) await show({ kind: "statement", id: r.frees[0] });
      else {
        const next = r.day.causes.find((c) => c.stores.some((s) => cause.stores.includes(s)));
        await (next ? show({ kind: "cause", id: next.id }) : first(r.day));
      }
      setNotice({ tone: "good", text: r.frees.length ? `Applied. ${r.frees.join(", ")} can post now.` : `Applied. ${cause.stores.join(", ")} is still held, the next cause is open below.` });
    } catch (e) {
      const d = await api.day();
      setDay(d);
      if (d.causes.some((c) => c.id === cause.id)) await show({ kind: "cause", id: cause.id });
      else await first(d);
      throw e;
    }
  });

  const post = () => act(async () => {
    if (!statement) return;
    const resumed = statement.state === "stopped";
    try {
      const s = await api.post(statement.store, fault);
      setDay(await api.day());
      setStatement(s);
      setNotice({ tone: "good", text: `Statement ${s.statement} is posted${resumed ? ". Finished steps were not repeated" : ""}.` });
    } catch (e) {
      setFault("none");
      setStatement(await api.statement(statement.store));
      setDay(await api.day());
      throw e;
    }
  });

  if (!day) return <main className="loading">{notice ? <div className="notice bad">{notice.text}</div> : "Loading the day"}</main>;

  const count = (s: string) => day.statements.filter((x) => x.state === s).length;
  const heldUsd = day.statements.filter((s) => s.state === "held").reduce((a, s) => a + s.usd, 0);
  const at = (kind: string, id: string) => (view.kind === kind && "id" in view && view.id === id ? "row on" : "row");

  return (
    <>
      <header>
        <div><h1>Store statement posting desk</h1><span className="dim">{day.date}. Invented stores and sales.</span></div>
        <div className="row">
          <button onClick={() => open({ kind: "check" })}>Check your own export</button>
          <button onClick={reset} disabled={busy}>Reset sample data</button>
        </div>
      </header>
      <p className="lead">
        {count("held") > 0
          ? <><b>{count("held")} of {day.statements.length} store statements cannot post.</b> {plural(day.causes.length, "cause")} {day.causes.length === 1 ? "holds" : "hold"} {usd(heldUsd)} of sales. {count("ready")} ready, {count("posted")} posted{count("stopped") > 0 && `, ${count("stopped")} stopped half way`}.</>
          : <><b>No statement is held.</b> {count("ready")} ready, {count("posted")} posted{count("stopped") > 0 && `, ${count("stopped")} stopped half way`}.</>}
      </p>
      <main>
        <nav>
          {day.causes.length > 0 && <>
            <h3>What to fix first</h3>
            <ul className="list">
              {day.causes.map((c) => (
                <li key={c.id}>
                  <button className={at("cause", c.id)} onClick={() => open({ kind: "cause", id: c.id })}>
                    <span className="title">{c.title}</span>
                    <span className="dim">{c.stores.join(", ")}{c.sales > 0 && `, ${plural(c.sales, "sale")}`}. {c.frees.length ? `Frees ${usd(c.freesUsd)}` : `${usd(c.heldUsd)} held, not the only cause`}</span>
                  </button>
                </li>
              ))}
            </ul>
          </>}
          <h3>Statements</h3>
          <ul className="list">
            {day.statements.map((s) => (
              <li key={s.store}>
                <button className={at("statement", s.store)} onClick={() => open({ kind: "statement", id: s.store })}>
                  <span className="line"><span className="title">{s.statement} {s.name}</span><span className={`tag ${s.state}`}>{stateWord[s.state]}</span></span>
                  <span className="dim">{plural(s.sales, "sale")}, {money(s.value, s.decimals, s.currency)}{s.state === "held" && (s.failed ? `, ${s.failed} failed validation` : ", no sale failed validation")}</span>
                </button>
              </li>
            ))}
          </ul>
        </nav>
        <div className="panel" ref={panel}>
          {notice && <div className={`notice ${notice.tone}`} role="status"><b>{notice.text}</b>{notice.reasons && notice.reasons.length > 0 && <ul>{notice.reasons.map((r) => <li key={r}>{r}</li>)}</ul>}</div>}
          {view.kind === "cause" && cause && <Cause cause={cause} onApply={applyFix} busy={busy} />}
          {view.kind === "statement" && statement && <StatementPanel data={statement} fault={fault} setFault={setFault} onPost={post} busy={busy} openCause={(id) => open({ kind: "cause", id })} />}
          {view.kind === "check" && <CheckPanel />}
          {view.kind === "none" && <p>Choose a cause or a statement on the list.</p>}
          {day.changes.length > 0 && view.kind !== "check" && <section className="log">
            <h3>Fixes applied today</h3>
            <ul>{day.changes.map((c, i) => <li key={i}><b>{c.fix}</b> <span className="dim">{c.at} UTC, {c.sales ? `${plural(c.sales, "sale")} changed` : "no sale edited"}</span><br />{c.cause}</li>)}</ul>
          </section>}
        </div>
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
