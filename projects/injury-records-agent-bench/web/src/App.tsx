import { useCallback, useEffect, useRef, useState } from "react";
import { call, type Bench, type Case, type Cell, type Run, type Scenario, type Start, type Version } from "./api.ts";
import { CaseForm } from "./CaseForm.tsx";
import { Notes } from "./Notes.tsx";
import { RunView } from "./RunView.tsx";
import { count, ENDING, GROUPS, hasStep, KINDS, price, SETTINGS, verdict } from "./words.ts";

const KEY = "injury-records-agent-bench-1";
type Work = { case: Case; test: Version; notes: Scenario[]; open: Scenario };
type Seen = { work: Work; bench: Bench; runs: { in_use: Run; test: Run } };

const first = (s: Start): Work => ({ case: s.case, test: s.in_use, notes: [], open: { kind: "accident_date", moment: "approval" } });
const send = (s: Scenario): Scenario => ({ kind: s.kind ?? null, moment: s.moment, changes: s.changes ?? [], title: s.title ?? "" });

function saved(): Work | null {
  try {
    const w = JSON.parse(localStorage.getItem(KEY) ?? "null") as Work | null;
    return w?.case && w.test && Array.isArray(w.notes) && w.open ? w : null;
  } catch {
    return null;
  }
}

export function App() {
  const [start, setStart] = useState<Start>();
  const [seen, setSeen] = useState<Seen>();
  const [error, setError] = useState("");
  const [round, setRound] = useState(0);
  const turn = useRef(0);
  const runBox = useRef<HTMLElement>(null);

  /** Shows new work only once its answer is here, and only if nothing newer was asked. */
  const show = useCallback(async (work: Work): Promise<boolean> => {
    const mine = ++turn.current;
    try {
      const [bench, runs] = await Promise.all([
        call<Bench>("bench", { case: work.case, test: work.test, notes: work.notes.map(send) }),
        call<Seen["runs"]>("run", { case: work.case, test: work.test, scenario: send(work.open) }),
      ]);
      if (mine !== turn.current) return false;
      setSeen({ work, bench, runs });
      setError("");
      try { localStorage.setItem(KEY, JSON.stringify(work)); } catch { /* private window: works until it is closed */ }
      return true;
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
      return false;
    }
  }, []);

  useEffect(() => {
    void (async () => {
      try {
        const s = await call<Start>("start");
        setStart(s);
        const old = saved();
        if (!(old && (await show(old)))) await show(first(s));
      } catch (e) {
        setError((e as Error).message);
      }
    })();
  }, [show]);

  if (!start || !seen) {
    return <main><h1>Injury records agent bench</h1><p>{error || "Running the agent."}</p></main>;
  }
  const { work, bench, runs } = seen;

  const open = async (s: Scenario) => {
    if (await show({ ...work, open: s }) && matchMedia("(max-width: 1000px)").matches) runBox.current?.scrollIntoView({ block: "start" });
  };
  const reset = async () => {
    if (await show(first(start))) { setRound(round + 1); scrollTo({ top: 0 }); }
  };
  const applyCase = (c: Case) => show({ ...work, case: c, notes: work.notes.filter((n) => hasStep(c, n.moment)),
    open: hasStep(c, work.open.moment) ? work.open : first(start).open });

  return (
    <>
      <header><div className="bar"><strong>Injury records agent bench</strong><button type="button" onClick={reset}>Reset sample data</button></div></header>
      <main>
        <h1>Does the records agent finish an injury case right when things go wrong?</h1>
        <p className="lead">The agent asks medical providers for records and bills, drafts the demand letter, gets the attorney's approval and sends the letter.
          That takes weeks. Each square is one full run of the case with one thing going wrong at one step.</p>
        {error && <p className="error" role="alert">{error}</p>}

        <div className="score" role="status">
          <div><span className="big">{bench.in_use.wrong}</span> of {bench.in_use.runs} runs end wrong with the <b>version in use</b><small>{price(bench.in_use)}</small></div>
          <div><span className="big">{bench.test.wrong}</span> of {bench.test.runs} runs end wrong with the <b>version to test</b><small>{price(bench.test)}</small></div>
          <p className={bench.release ? "go" : "stop"}>{verdict(bench)}</p>
        </div>

        <section className="box settings" aria-label="Version to test">
          <h2>Version to test</h2>
          <div className="four">
            {SETTINGS.map((s) => (
              <fieldset key={s.key}>
                <legend>{s.name}</legend>
                {s.options.map((o) => (
                  <label key={o.value} className={work.test[s.key] === o.value ? "on" : ""}>
                    <input type="radio" name={s.key} checked={work.test[s.key] === o.value}
                      onChange={() => void show({ ...work, test: { ...work.test, [s.key]: o.value } as Version })} />
                    <span>{o.name}{start.in_use[s.key] === o.value && <em> (in use)</em>}</span>
                  </label>
                ))}
                <p className="hint">{s.options.find((o) => o.value === work.test[s.key])?.hint}</p>
              </fieldset>
            ))}
          </div>
        </section>

        <div className="columns">
          <section className="box">
            <h2>How {bench.cells.length} runs of the version to test end</h2>
            <p className="hint">Press a square to read its run.</p>
            <Grid bench={bench} open={work.open} onOpen={open} />
            <p className="hint">"n/a": the agent drafts by itself, so no answer can get lost. "Fixed" and "broken" compare it with the version in use.</p>
          </section>
          <section className="box" ref={runBox}>
            <RunView title={work.open.title || KINDS[work.open.kind ?? ""]} step={bench.moments.find((m) => m.id === work.open.moment)?.name ?? ""} runs={runs} />
          </section>
        </div>

        <Notes key={`n${round}`} sample={start.note} case={work.case} bench={bench} notes={work.notes} onOpen={open}
          onChange={(notes, openNow) => show({ ...work, notes, open: openNow ?? (work.open.kind ? work.open : first(start).open) })} onError={setError} />
        <CaseForm key={`c${round}`} case={work.case} onApply={applyCase} onError={setError} />
      </main>
      <footer>The client, providers, bills and portals are invented. The agent runs against simulated systems. Your work stays in this browser.</footer>
    </>
  );
}

function Grid({ bench, open, onOpen }: { bench: Bench; open: Scenario; onOpen: (s: Scenario) => void }) {
  const at = new Map(bench.cells.map((c) => [`${c.kind}|${c.moment}`, c]));
  return (
    <div className="scroll">
      <table className="grid">
        <thead><tr><th>What goes wrong</th>{bench.moments.map((m) => <th key={m.id}>{m.name}<small>{m.how}</small></th>)}</tr></thead>
        {GROUPS.map((g) => (
          <tbody key={g.name}>
            <tr><th className="group" colSpan={bench.moments.length + 1}>{g.name}</th></tr>
            {g.kinds.map((k) => (
              <tr key={k}><th scope="row">{KINDS[k]}</th>
                {bench.moments.map((m) => <td key={m.id}><Square cell={at.get(`${k}|${m.id}`)} name={`${KINDS[k]}, ${m.name}`}
                  on={open.kind === k && open.moment === m.id} onOpen={() => onOpen({ kind: k, moment: m.id })} /></td>)}
              </tr>
            ))}
          </tbody>
        ))}
      </table>
      <p className="hint">{count(bench.test.right, "run")} right, {bench.test.person} with a person, {bench.test.wrong} wrong{bench.notes.length ? ", operator tests included" : ""}.</p>
    </div>
  );
}

function Square({ cell, name, on, onOpen }: { cell?: Cell; name: string; on: boolean; onOpen: () => void }) {
  if (!cell) return <span className="none" title="The agent drafts by itself, so no answer can get lost">n/a</span>;
  const mark = { fixes: "fixed", breaks: "broken", "": "" }[cell.change];
  return (
    <button type="button" className={`sq ${cell.test}`} aria-pressed={on} aria-label={`${name}: ${ENDING[cell.test]}${mark ? `, ${mark}` : ""}`} onClick={onOpen}>
      {ENDING[cell.test]}{mark && <small>{mark}</small>}
    </button>
  );
}
