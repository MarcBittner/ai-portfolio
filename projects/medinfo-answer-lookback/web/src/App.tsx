import { useCallback, useEffect, useRef, useState } from "react";
import { Approved } from "./Approved";
import { Own } from "./Own";
import { LookBackView } from "./LookBack";
import { Queue } from "./Queue";
import { api } from "./api";
import type { Decisions, Desk, Limit } from "./types";
import { EMPTY, counts, load, moment, nextStep, save } from "./view";

const TABS = [["queue", "Review queue"], ["lookback", "Look-back"], ["check", "Check your own"], ["approved", "Approved responses"]];
const read = () => {
  const [tab, ...rest] = location.hash.replace(/^#/, "").split("/");
  let arg = rest.join("/");
  try { arg = decodeURIComponent(arg); } catch { arg = ""; }
  return { tab: TABS.some(([t]) => t === tab) ? tab : "queue", arg };
};

export function App() {
  const [desk, setDesk] = useState<Desk | null>(null);
  const [error, setError] = useState("");
  const [limit, setLimit] = useState<Limit>("business_day");
  const [at, setAt] = useState(read);
  const [d, setD] = useState<Decisions>(load);
  const [wasReset, setWasReset] = useState(0);
  const focus = useRef<string | null>(null);

  const fetchDesk = useCallback(() => {
    setError("");
    api<Desk>(`/api/desk?limit=${limit}`).then(setDesk, (e: Error) => setError(e.message));
  }, [limit]);
  useEffect(fetchDesk, [fetchDesk]);
  useEffect(() => {
    const on = () => setAt(read());
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  useEffect(() => save(d), [d]);

  // A button named by the next-step bar may appear only after its data has loaded.
  const goTo = (hash: string, id: string) => {
    focus.current = id;
    if (location.hash !== hash) location.hash = hash;
    let tries = 0;
    const look = () => {
      const el = document.getElementById(id);
      if (el && focus.current === id) {
        focus.current = null;
        el.scrollIntoView({ block: "center", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
        el.focus({ preventScroll: true });
        el.classList.add("pointed");
        setTimeout(() => el.classList.remove("pointed"), 2400);
      } else if (++tries < 40 && focus.current === id) setTimeout(look, 50);
    };
    setTimeout(look, 50);
  };

  if (!desk) {
    return (
      <main className="loading" role="status">
        {error ? <><p>{error}</p><button className="primary" onClick={fetchDesk}>Try again</button></> : <p>Opening the desk…</p>}
      </main>
    );
  }
  const step = nextStep(desk, d);
  const open = counts(desk, d);
  const left = desk.deviations.filter((x) => !d.closed[x.key]).length;
  const change = (f: (d: Decisions) => Decisions) => setD(f);

  return (
    <>
      <header>
        <div className="title">
          <h1>Medical answer look-back desk</h1>
          <p>
            For the medical information team behind an AI assistant that answers doctors. Find the side effects nobody reported and the
            answers that do not match the approved response. Then trace who else got them.
          </p>
        </div>
        <div className="clock">
          <span>Sample time: {moment(desk.now)} UTC. Invented medicine and data.</span>
          <button onClick={() => { setD(EMPTY); setLimit("business_day"); setWasReset((n) => n + 1); location.hash = "#queue"; scrollTo(0, 0); }}>
            Reset sample data
          </button>
        </div>
      </header>
      <nav aria-label="Screens">
        {TABS.map(([t, name]) => (
          <a key={t} href={`#${t}`} aria-current={at.tab === t ? "page" : undefined}>
            {name}{t === "queue" && open.reports + open.answers > 0 ? <b className="n">{open.reports + open.answers}</b> : null}
          </a>
        ))}
      </nav>
      {error && <p className="error" role="alert">{error} <button onClick={fetchDesk}>Try again</button></p>}
      {(at.tab === "queue" || at.tab === "lookback") && (
        <div className="step" role="status">
          {step ? (
            <><b>Step {step.n} of 5</b><span>{step.text}</span>
              <button className="primary" onClick={() => goTo(step.go, step.focus)}>{step.button}</button></>
          ) : (
            <><b>Closed</b><span>{left ? `The first deviation is closed. ${left} more in the look-back, with a different cause.` : "All deviations are closed."}</span>
              {at.tab !== "lookback" && <a href="#lookback">Open the look-back</a>}</>
          )}
        </div>
      )}
      <main key={wasReset}>
        {at.tab === "queue" && <Queue desk={desk} d={d} change={change} arg={at.arg} limit={limit} setLimit={setLimit} open={open} goTo={goTo} />}
        {at.tab === "lookback" && <LookBackView desk={desk} d={d} change={change} arg={at.arg} />}
        {at.tab === "check" && <Own desk={desk} />}
        {at.tab === "approved" && <Approved desk={desk} />}
      </main>
      <footer>Invented data, not medical advice. Decisions stay in this browser. Nothing is sent to a doctor or an authority.</footer>
    </>
  );
}
