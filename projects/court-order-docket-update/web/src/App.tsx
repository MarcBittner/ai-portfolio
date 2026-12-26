import { useCallback, useEffect, useRef, useState } from "react";
import { AddDeadline } from "./AddDeadline";
import { ApiError, keep, open, reload, send, start } from "./api";
import { Calendar } from "./Calendar";
import { OrderPanel } from "./OrderPanel";
import { PlanTable } from "./PlanTable";
import type { Plan, Row, Start, Workspace } from "./types";
import { approveLabel } from "./view";

type Reader = "auto" | "wrong";
const CHANGED = "The calendar changed in the meantime, in another tab or after a reset. Here is the plan against the calendar as it is now. Check it again.";

export function App() {
  const [info, setInfo] = useState<Start | null>(null);
  const [work, setWork] = useState<Workspace | null>(null);
  const [text, setText] = useState("");
  const [plan, setPlan] = useState<Plan | null>(null);
  const [label, setLabel] = useState<string | null>(null);
  const [decisions, setDecisions] = useState<Record<string, string>>({});
  const [active, setActive] = useState<Row | null>(null);
  const [busy, setBusy] = useState("");
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const result = useRef<HTMLElement>(null);

  const load = useCallback(async () => {
    setError("");
    try {
      const [s, w] = await Promise.all([start(), open()]);
      setInfo(s);
      setWork(w);
      setText((t) => t || s.orders[0].text);
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);
  useEffect(() => { void load(); }, [load]);

  if (!info || !work) {
    return <main className="page"><p className="lead">{error || "Opening the calendar…"}</p>
      {error && <button className="main" onClick={() => void load()}>Try again</button>}</main>;
  }

  const close = () => { setPlan(null); setDecisions({}); setActive(null); setLabel(null); };

  async function replan(w: Workspace, ops: unknown[] | null, chosen: Record<string, string>) {
    const p = await send<Plan>(w, "/plan", { text, reader: "rules", model_ops: ops, decisions: chosen });
    setPlan(p);
    setActive((a) => p.rows.find((r) => r.id === a?.id) ?? null);
  }

  /** One request at a time. When the calendar changed elsewhere, load it and show the plan again. */
  async function run(what: string, job: () => Promise<void>) {
    if (busy || !work) return;
    setBusy(what);
    setError("");
    setNote("");
    try {
      await job();
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        const was = work.version;
        try {
          const now = await reload(work);
          setWork(now);
          if (now.version === was) setError(e.message);
          else {
            setNote(plan ? CHANGED : "The calendar changed in the meantime. This is how it looks now.");
            if (plan) await replan(now, plan.model_ops, decisions);
          }
        } catch (again) {
          setError((again as Error).message);
        }
      } else setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }

  const read = (reader: Reader) => run("read", async () => {
    const p = await send<Plan>(work, "/plan", { text, reader });
    setPlan(p);
    setLabel(p.label);
    setDecisions({});
    setActive(p.rows.find((r) => r.warnings.length > 0 && r.status === "stays") ?? null);
    if (p.version !== work.version) setWork(await reload(work));
    requestAnimationFrame(() => {
      if (window.innerWidth < 900) result.current?.scrollIntoView({ behavior: "smooth" });
    });
  });

  const decide = (id: string, value: string) => run("decide", async () => {
    const chosen = { ...decisions, [id]: value };
    await replan(work, plan!.model_ops, chosen);
    setDecisions(chosen);
  });

  const change = (path: string, body: object, done = "") => run("save", async () => {
    setWork(keep(await send<Workspace>(work, path, { ...body, version: work.version })));
    setNote(done);
  });

  const approve = () => run("save", async () => {
    const next = keep(await send<Workspace>(work, "/approve", {
      text, model_ops: plan!.model_ops, reader: "rules", decisions, version: plan!.version, fingerprint: plan!.fingerprint,
    }));
    setWork(next);
    close();
    setNote(`${next.history[0].title}. The calendar below holds the new dates.`);
  });

  const reset = () => run("save", async () => {
    setWork(keep(await send<Workspace>(work, "/reset", { version: work.version })));
    close();
    setText(info.orders[0].text);
    setNote("The sample calendar is back.");
  });

  return (
    <main className="page">
      <header className="top">
        <p className="what">Docket control for litigation teams</p>
        <h1>The court moved the trial. Which deadlines move with it?</h1>
        <p className="lead">
          Some deadlines count back from trial and move. Others were set by the court and stay, and missing one can cost the case.
          This page reads the order, counts the days under the federal civil rules, and stops where a person must decide.
        </p>
      </header>

      <div className="matter">
        <span><b>Matter</b> {info.matter}</span>
        <label><b>Today</b> <input type="date" value={work.today} disabled={!!busy || !!plan}
          onChange={(e) => e.target.value && void change("/today", { today: e.target.value })} /></label>
        <button onClick={() => void reset()} disabled={!!busy}>Reset sample data</button>
      </div>

      {(error || note) && <p className={error ? "say bad" : "say"} role="status">
        {error || note}{" "}
        {!error && work.undo && !plan && <button onClick={() => void run("save", async () => {
          setWork(keep(await send<Workspace>(work, "/undo", { version: work.version })));
          setNote("The approval is undone. The old dates are back.");
        })} disabled={!!busy}>Undo</button>}
      </p>}

      <div className="cols">
        <OrderPanel info={info} text={text} plan={plan} label={label} active={active} busy={busy}
          onText={(t) => { setText(t); close(); }} onEdit={close} onRead={read} />

        <section className="panel" ref={result} aria-label="Calendar">
          {plan ? (
            <>
              <h2><span className="step">2</span> What this order does to the calendar</h2>
              <PlanTable plan={plan} today={work.today} active={active} busy={!!busy} onActive={setActive} onDecide={decide} />
              <div className="approve">
                <button className="main" disabled={!plan.ready || !!busy} onClick={() => void approve()}>{approveLabel(plan)}</button>
                <button onClick={close} disabled={!!busy}>Discard this reading</button>
                <span>Nothing is written until you press the button.</span>
              </div>
            </>
          ) : (
            <>
              <h2><span className="step">2</span> The calendar before the order</h2>
              <Calendar work={work} busy={!!busy} onDone={(id, done) => void change(`/deadlines/${encodeURIComponent(id)}/done`, { done })}
                onRemove={(id) => void change(`/deadlines/${encodeURIComponent(id)}/remove`, {})} />
              <AddDeadline work={work} busy={!!busy} onAdd={(b) => change("/deadlines", b, "The deadline is on the calendar.")} />
            </>
          )}
        </section>
      </div>

      {work.history.length > 0 && <section className="panel log">
        <h2>What was changed</h2>
        <ol>{work.history.map((h, i) => <li key={work.history.length - i}>
          <b>{h.title}</b>
          {h.lines.length > 0 && <ul>{h.lines.map((l) => <li key={l}>{l}</li>)}</ul>}
        </li>)}</ol>
      </section>}

      <footer>
        Matter, orders and dates are invented. Counting follows Federal Rule of Civil Procedure 6 with federal holidays. State holidays and local
        court rules are not included. This is a demo, not legal advice.
      </footer>
    </main>
  );
}
