import { useEffect, useMemo, useRef, useState } from "react";
import { show } from "./dates";
import { type Action, type Desk, type Entry, act, fresh, resultOf, restore, runwayOf, serialise, stageOf, statusNote } from "./desk";
import { Detail } from "./Detail";
import { PROGRAMS, type ProgramId } from "./programs";
import type { Outcome } from "./review";
import { FREQUENCIES, type Settings } from "./sampling";
import { download } from "./download";
import { DateField, NumberField } from "./fields";

const KEY = "itgc-test-review-desk";
const load = () => { try { return restore(localStorage.getItem(KEY)); } catch { return fresh(); } };

export const FOUND: Record<Outcome, string> = { effective: "Holds up", "not-effective": "Control failed", expand: "One exception", unproven: "Not proven", unreadable: "Cannot be read" };
const STAGE = { submitted: "To review", returned: "With preparer", signed: "Signed", lapsed: "Sign-off lapsed" };

export function App() {
  const [desk, setDesk] = useState<Desk>(load);
  const [openId, setOpenId] = useState(location.hash.slice(1));
  const [resets, setResets] = useState(0);
  const [message, setMessage] = useState("");
  const [program, setProgram] = useState<ProgramId>("leavers");
  const detail = useRef<HTMLDivElement>(null);

  useEffect(() => { try { localStorage.setItem(KEY, serialise(desk)); } catch { /* private windows may refuse storage; the desk still works until it is closed */ } }, [desk]);
  useEffect(() => {
    const back = () => { setOpenId(location.hash.slice(1)); setMessage(""); };
    addEventListener("popstate", back);
    return () => removeEventListener("popstate", back);
  }, []);
  useEffect(() => {
    const other = (e: StorageEvent) => {
      if (e.key !== KEY || !e.newValue) return;
      setDesk((mine) => (serialise(mine) === e.newValue ? mine : { ...restore(e.newValue), papers: [...restore(e.newValue).papers, ...mine.papers.filter((p) => p.own)] }));
    };
    addEventListener("storage", other);
    return () => removeEventListener("storage", other);
  }, []);

  const rows = useMemo(() => desk.papers.map((e) => {
    const r = resultOf(desk, e);
    return { e, r, stage: stageOf(desk, e), w: runwayOf(desk, e, r) };
  }), [desk]);
  const current = rows.find((x) => x.e.paper.id === openId) ?? rows[0];

  const run = (a: Action, done = "") => {
    try { setDesk(act(desk, a)); setMessage(done); return true; } catch (e) { setMessage((e as Error).message); return false; }
  };
  const go = (id: string) => {
    if (location.hash !== `#${id}`) history.pushState(null, "", `#${id}`);
    setOpenId(id);
  };
  const open = (id: string, scroll = matchMedia("(max-width: 1099px)").matches) => {
    go(id);
    setMessage("");
    if (scroll) requestAnimationFrame(() => detail.current?.scrollIntoView({ behavior: "smooth" }));
  };
  const reset = () => {
    setDesk({ ...fresh(), papers: [...fresh().papers, ...desk.papers.filter((p) => p.own)] });
    setResets(resets + 1);
    go("cm02");
    setMessage("The sample tests, dates and sampling policy are back to the start.");
  };
  const addOwn = () => {
    const next = act(desk, { type: "own", program });
    setDesk(next);
    open(next.papers[next.papers.length - 1].paper.id);
    setMessage("Three example rows are in place. Paste or upload your own over them under Files.");
  };

  const sample = rows.filter((x) => !x.e.own);
  const claimed = sample.filter((x) => x.e.paper.conclusion === "effective" && x.stage !== "signed");
  const holds = claimed.filter((x) => x.r.outcome === "effective" && x.r.canSign).length;
  const signed = sample.filter((x) => x.stage === "signed").length;
  const urgent = sample.filter((x) => x.w && x.w.daysLeft >= 0 && x.w.state !== "in-time").sort((a, b) => a.w!.daysLeft - b.w!.daysLeft)[0];

  return (
    <>
      <header>
        <div className="bar">
          <p className="name">ITGC test review desk</p>
          <p className="inv">Invented sample client: a food distributor, ERP and payroll systems</p>
          <button className="quiet" onClick={reset}>Reset sample data</button>
        </div>
        <h1>{claimed.length ? <>Your team marked {claimed.length} control test{claimed.length === 1 ? "" : "s"} effective. <em>{holds === 0 ? "None" : holds} hold{holds === 1 ? "s" : ""} up.</em></>
          : <>{signed} of {sample.length} control tests are signed.</>}</h1>
        <p className="lead">For the manager who signs IT general control tests. Each one was done again from its own evidence, before the external auditor does it.
          {rows[0].stage === "submitted" && !rows[0].r.canSign && <> <button className="link" onClick={() => open("cm02", true)}>Start with CM-02</button>: see why it is locked, then press <b>Return to preparer</b>.</>}</p>
        <p className="lead">{urgent && <><button className="link" onClick={() => open(urgent.e.paper.id, true)}>{urgent.e.paper.ref} is the most urgent</button>: its fix must be live by {show(urgent.w!.latest)}, {urgent.w!.daysLeft} days from now, and the client plans {show(urgent.e.fixOn)}.</>}</p>
        <div className="dates">
          <label>Reviewing on <DateField value={desk.today} set={(today) => run({ type: "dates", today })} /></label>
          <label>Client's year end <DateField value={desk.yearEnd} set={(yearEnd) => run({ type: "dates", yearEnd })} /></label>
        </div>
      </header>

      <main>
        <section className="queue" aria-label="Tests waiting for sign-off">
          <h2>Waiting for your sign-off</h2>
          <div className="scroll">
            <table>
              <thead><tr><th>Control test</th><th>Team says</th><th>Evidence says</th></tr></thead>
              <tbody>
                {rows.map(({ e, r, stage, w }) => (
                  <tr key={e.paper.id} className={e === current.e ? "on" : ""} onClick={() => open(e.paper.id)}>
                    <td><button className="row" aria-current={e === current.e}><b>{e.paper.ref}</b> {e.paper.title}</button>
                      <small>{e.paper.system}, {e.paper.preparer}</small></td>
                    <td>{e.paper.conclusion === "effective" ? "Effective" : "Not effective"}<small className={stage}>{STAGE[stage]}</small></td>
                    <td><span className={`mark ${r.outcome}`}>{FOUND[r.outcome]}</span>
                      {w && <small>{w.daysLeft < 0 ? "Too late to fix this year" : `Fix live by ${show(w.latest)}`}</small>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="own">
            <h3>Test your own files</h3>
            <p>They are read in this browser tab only. Nothing is sent or saved.</p>
            <label>Type of control <select value={program} onChange={(e) => setProgram(e.target.value as ProgramId)}>
              {Object.values(PROGRAMS).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
            <button onClick={addOwn}>Add my own test</button>
          </div>
        </section>

        <div ref={detail} className="detail">
          <Detail key={`${current.e.paper.id} ${resets}`} desk={desk} entry={current.e} r={current.r} w={current.w} stage={current.stage} run={run} message={message} />
        </div>
      </main>

      <section className="foot">
        <div>
          <h2>Status note</h2>
          <p>Written from the sample tests above, without your own. It changes when they do.</p>
          <pre>{statusNote(desk)}</pre>
          <button onClick={() => download("status-note.txt", statusNote(desk))}>Download status note</button>
        </div>
        <Policy settings={desk.settings} set={(settings) => run({ type: "settings", settings })} />
      </section>
    </>
  );
}

function Policy({ settings: s, set }: { settings: Settings; set: (s: Settings) => void }) {
  return (
    <div>
      <h2>Sampling policy</h2>
      <p>Common starting values. Put in your own firm's: every verdict and deadline follows, and a sign-off made under other values lapses.</p>
      <div className="scroll">
        <table className="policy">
          <thead><tr><th>Control runs</th><th>Up to, a year</th><th>Normal risk</th><th>Higher risk</th></tr></thead>
          <tbody>{FREQUENCIES.map((f) => (
            <tr key={f.id}><td>{f.label}</td><td>{f.upTo === Infinity ? "more" : f.upTo}</td>
              {([0, 1] as const).map((c) => <td key={c}><NumberField label={`${f.label}, ${c ? "higher" : "normal"} risk`} min={1} max={500} value={s.sizes[f.id][c]}
                set={(n) => set({ ...s, sizes: { ...s.sizes, [f.id]: c ? [s.sizes[f.id][0], n] : [n, s.sizes[f.id][1]] } })} /></td>)}</tr>))}
          </tbody>
        </table>
      </div>
      <div className="knobs">
        <label>Tolerated share of failures, % <NumberField label="Tolerated share of failures" min={1} max={30} value={Math.round(s.tolerable * 100)} set={(n) => set({ ...s, tolerable: n / 100 })} /></label>
        <label>Confidence, % <NumberField label="Confidence" min={50} max={99} value={Math.round(s.confidence * 100)} set={(n) => set({ ...s, confidence: n / 100 })} /></label>
        <label>Shortest run of a fixed control, days <NumberField label="Shortest run of a fixed control" min={1} max={180} value={s.minDays} set={(n) => set({ ...s, minDays: n })} /></label>
      </div>
    </div>
  );
}
