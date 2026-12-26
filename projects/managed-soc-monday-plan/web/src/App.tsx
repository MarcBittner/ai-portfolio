import { useEffect, useMemo, useRef, useState } from "react";
import { DataPage } from "./DataPage.tsx";
import { bestHire, findPlan, proveSteps, stress as runStress } from "./find.ts";
import type { Search, Stress } from "./find.ts";
import { callFirst, clockCause, mondayNote, renewalAtRisk } from "./note.ts";
import { NumberField } from "./NumberField.tsx";
import { readBook, writeClients } from "./parse.ts";
import { checkReplay, count, inline, pct, recorded, usd, Week } from "./plan.ts";
import type { Match, Result } from "./plan.ts";
import { Outcome, PlanPanel } from "./PlanPanel.tsx";
import { breathe, fitPlan, SAMPLE_DESK, useDesk, useRoute, weeksFor } from "./state.ts";
import type { Desk } from "./state.ts";
import { sayDate } from "./time.ts";
import { NO_CHANGE } from "./types.ts";
import type { Book, Client, Plan, Settings } from "./types.ts";
import { WeekGrid } from "./WeekGrid.tsx";

export function App() {
  const [desk, setDesk] = useDesk();
  const [version, setVersion] = useState(0);
  const route = useRoute();
  const book = useMemo(() => readBook(desk.texts).book!, [desk.texts]);
  const reset = () => {
    setDesk(SAMPLE_DESK);
    setVersion(version + 1);
    location.hash = "#plan";
  };
  return (
    <>
      <header className="mast">
        <a className="name" href="#plan">Managed SOC Monday plan</a>
        <nav>
          <a href="#plan" aria-current={route === "plan" ? "page" : undefined}>Plan</a>
          <a href="#data" aria-current={route === "data" ? "page" : undefined}>Your data</a>
          <button type="button" onClick={reset}>Reset sample data</button>
        </nav>
      </header>
      {route === "data" ? (
        <DataPage
          key={version} texts={desk.texts}
          onUse={(texts) => {
            const next = readBook(texts).book!;
            setDesk({ ...desk, texts, own: true, plan: NO_CHANGE, monday: weeksFor(next)[1] });
            setVersion(version + 1);
            location.hash = "#plan";
          }}
        />
      ) : (
        <PlanPage key={version} desk={desk} book={book} onDesk={setDesk} />
      )}
    </>
  );
}

function PlanPage({ desk, book, onDesk }: { desk: Desk; book: Book; onDesk: (d: Desk) => void }) {
  const { settings, monday } = desk;
  const week = useMemo(() => new Week(book, settings, monday), [book, settings, monday]);
  const plan = useMemo(() => fitPlan(desk.plan, book), [desk.plan, book]);
  const now = useMemo(() => week.evaluate(), [week]);
  const chosen = useMemo(() => week.evaluate(plan), [week, plan]);
  const proofs = useMemo(() => proveSteps(week, plan), [week, plan]);
  const match = useMemo(() => checkReplay(book, settings), [book, settings]);
  const usual = useMemo(() => usualAnswers(week), [week]);
  const [found, setFound] = useState<{ week: Week; plan: Plan; search: Search } | null>(null);
  const [searching, setSearching] = useState<number | null>(null);
  const [tested, setTested] = useState<{ week: Week; plan: Plan; stress: Stress } | null>(null);
  const run = useRef(0);
  const changed = week.steps(plan).length > 0;
  const stress = tested?.week === week && tested.plan === plan ? tested.stress : null;
  // A search report belongs to the plan it found; after any other change it would describe something else.
  const search = found?.week === week && found.plan === desk.plan ? found.search : null;

  useEffect(() => {
    // A change of data, week or settings ends a search that is still running on the old ones.
    run.current++;
    setSearching(null);
    return () => {
      run.current++;
    };
  }, [week]);

  useEffect(() => {
    if (!changed) return;
    let live = true;
    void runStress(week, plan, async () => {
      await breathe();
      return live;
    }).then((result) => {
      if (live && result) setTested({ week, plan, stress: result });
    });
    return () => {
      live = false;
    };
  }, [week, plan, changed]);

  const setPlan = (next: Plan) => onDesk({ ...desk, plan: next });
  const find = async () => {
    const mine = ++run.current;
    setSearching(0);
    await breathe();
    const result = await findPlan(week, async (tried) => {
      if (run.current !== mine) return false;
      setSearching(tried);
      await breathe();
      return run.current === mine;
    });
    if (!result || run.current !== mine) return;
    setSearching(null);
    const next = result.best.plan;
    onDesk({ ...desk, plan: next });
    setFound({ week, plan: next, search: result });
  };
  const note = mondayNote({ week, now, chosen, usual, stress, match });

  return (
    <main>
      <Verdict week={week} now={now} chosen={chosen} changed={changed} match={match} own={desk.own} />
      <div className="columns">
        <PlanPanel
          week={week} weeks={weeksFor(book)} result={chosen} proofs={proofs} searching={searching} found={!!search} before={now.late}
          onWeek={(m) => onDesk({ ...desk, monday: m })} onPlan={setPlan} onFind={() => void find()}
        />
        <div className="right">
          <WeekGrid key={monday} week={week} result={chosen} />
          <Outcome
            week={week} result={chosen} stress={stress} search={search} onPlan={setPlan}
            onLater={(p, notice) => {
              const weeks = weeksFor(book);
              onDesk({ ...desk, plan: p, monday: weeks[Math.min(Math.ceil(notice), weeks.length - 1)] });
            }}
          />
        </div>
      </div>
      <Clients
        week={week} now={now} chosen={chosen} changed={changed}
        onClient={(c) => onDesk({ ...desk, texts: { ...desk.texts, clients: writeClients(book.clients.map((x) => (x.name === c.name ? c : x))) } })}
      />
      <Usual week={week} now={now} chosen={chosen} changed={changed} usual={usual} />
      <Note text={note} />
      <Assumptions settings={settings} onChange={(s) => onDesk({ ...desk, settings: s })} />
      <footer>
        {desk.own ? "You are looking at your own data. It stays in this browser tab." : "All clients, alerts, people and prices are invented."}{" "}
        The replay starts each week with an empty queue. It measures pick-up time, not the quality of an investigation.
      </footer>
    </main>
  );
}

function Verdict({ week, now, chosen, changed, match, own }: { week: Week; now: Result; chosen: Result; changed: boolean; match: Match; own: boolean }) {
  const below = chosen.clients.filter((c) => c.below).length;
  const cause = clockCause(week, chosen);
  const cutovers = chosen.clients.filter((c) => c.client.planned).map((c) => c.client.name);
  const credits = chosen.clients.reduce((n, c) => n + c.credit, 0);
  const risk = renewalAtRisk(week.book, week.monday);
  const start = `Week of ${sayDate(week.monday)}`;
  const headline = chosen.passes
    ? `${start}: ${changed ? "with this plan every client gets its contracted pick-up time" : "every client gets its contracted pick-up time as rostered"}`
    : below
      ? `${start}: ${below} of ${count(chosen.clients.length, "client")} will not get their contracted pick-up time${changed ? " with this plan" : ""}`
      : `${start}: contracts hold, but ${inline(chosen.problems[0])}`;
  return (
    <section className={`verdict ${chosen.passes ? "ok" : "bad"}`}>
      <p className="who">For whoever answers for SLA, staffing and margin in a managed SOC.{own ? "" : " Sample data, all invented."}</p>
      <h1>{headline}</h1>
      <p>
        The page replays last week's {count(week.book.alerts.length, "alert")} against the roster{cutovers.length ? `, with ${cutovers.join(" and ")} live` : ""}.{" "}
        {chosen.late ? `${count(chosen.late, "alert")} ${chosen.late === 1 ? "is" : "are"} picked up late, ${chosen.criticalLate} of them Critical.` : "No alert is picked up late."}{changed ? ` Without the plan it is ${now.late}.` : ""}
      </p>
      {cause && <p>{cause}</p>}
      {!changed && !chosen.passes && <p>Press <b>Find the cheapest fix</b> for the smallest monthly cost that keeps every contract.</p>}
      <dl>
        <div><dt>Margin after service credits</dt><dd>{pct(chosen.marginPct)}{changed && <small> was {pct(now.marginPct)}</small>}</dd></div>
        <div><dt>Service credits owed, a month</dt><dd>{usd(credits)}</dd></div>
        <div><dt>Fees renewing in 90 days, below contract last week</dt><dd>{usd(risk)}<small> a month</small></dd></div>
        <div>
          <dt>Can you trust the replay?</dt>
          <dd className="words">
            {match.trusted === null
              ? "Not checked: the log has no pick-up times."
              : `${!match.trusted ? "No, fix the roster table first." : own ? "Yes." : "On the sample, yes."} ${match.recorded} alerts were recorded late last week. The replay finds ${match.both} of them, and ${match.replayed - match.both} that were not.${own ? "" : " The sample was made with a similar queue, so the real test is your own log."}`}
          </dd>
        </div>
      </dl>
    </section>
  );
}

function usualAnswers(week: Week): { label: string; result: Result }[] {
  const hire = bestHire(week);
  const planned = week.book.clients.filter((c) => c.planned).map((c) => c.name);
  return [
    ...(hire ? [{ label: `Hire one more analyst for ${week.book.shifts[hire.plan.hire!].name}`, result: hire }] : []),
    ...(planned.length ? [{ label: `Hold the cutover of ${planned.join(" and ")}`, result: week.evaluate({ ...NO_CHANGE, hold: planned }) }] : []),
  ];
}

function Clients({ week, now, chosen, changed, onClient }: { week: Week; now: Result; chosen: Result; changed: boolean; onClient: (c: Client) => void }) {
  const first = callFirst(week.book)[0]?.client.name;
  const by = (r: Result, name: string) => r.clients.find((c) => c.client.name === name);
  const share = (r: { pct: number } | null | undefined, target: number, absent: string) =>
    r ? <span className={r.pct < target ? "miss" : "hit"}>{pct(r.pct)}</span> : <span className="quiet">{absent}</span>;
  return (
    <section>
      <h2>Client by client</h2>
      <p className="quiet">
        Share of alerts picked up inside the contracted time. Change who may handle a client, or its contract, and the plan is checked again.
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr><th>Client</th><th>Who may handle it</th><th>Contract, %</th><th>Last week</th><th>If nothing changes</th><th>With the plan</th><th>Fee a month</th><th>Renews</th></tr>
          </thead>
          <tbody>
            {week.book.clients.map((c) => (
              <tr key={c.name}>
                <th scope="row">{c.name}{c.name === first && <em>Call first</em>}{c.planned && <em className="calm">Cutover</em>}</th>
                <td data-label="Who may handle it">
                  <select aria-label={`Who may handle ${c.name}`} value={c.usOnly ? "us" : "any"} onChange={(e) => onClient({ ...c, usOnly: e.target.value === "us" })}>
                    <option value="us">US only</option>
                    <option value="any">Any site</option>
                  </select>
                </td>
                <td data-label="Contract, %"><NumberField label={`Contract percent for ${c.name}`} hideLabel value={c.target} low={0} high={100} onChange={(target) => onClient({ ...c, target })} /></td>
                <td data-label="Last week">{share(recorded(week.book, c), c.target, "not live")}</td>
                <td data-label="If nothing changes">{share(by(now, c.name), c.target, "held")}</td>
                <td data-label="With the plan">{changed ? share(by(chosen, c.name), c.target, "held") : <span className="quiet">no plan yet</span>}</td>
                <td data-label="Fee a month">{usd(c.fee)}</td>
                <td data-label="Renews">{c.renewal ? sayDate(c.renewal, true) : ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Usual({ week, now, chosen, changed, usual }: { week: Week; now: Result; chosen: Result; changed: boolean; usual: { label: string; result: Result }[] }) {
  const lines = [{ label: "Change nothing", result: now }, ...usual, ...(changed ? [{ label: "The plan above", result: chosen }] : [])];
  return (
    <section>
      <h2>Against the usual answers</h2>
      <p className="quiet">The hire shown is the one that helps most, as if the person started at once.</p>
      <div className="scroll">
        <table>
          <thead><tr><th>Answer</th><th>Clients below contract</th><th>Late</th><th>Late Critical</th><th>Cost a month</th><th>Margin after credits</th><th>Ready by {sayDate(week.monday)}</th></tr></thead>
          <tbody>
            {lines.map(({ label, result }) => (
              <tr key={label}>
                <th scope="row">{label}</th>
                <td data-label="Clients below contract"><span className={result.clients.some((c) => c.below) ? "miss" : "hit"}>{result.clients.filter((c) => c.below).length} of {result.clients.length}</span></td>
                <td data-label="Late">{result.late}</td>
                <td data-label="Late Critical"><span className={result.criticalLate > week.settings.criticalAllowed ? "miss" : "hit"}>{result.criticalLate}</span></td>
                <td data-label="Cost a month">{usd(result.cost)}</td>
                <td data-label="Margin after credits"><span className={result.marginPct < week.settings.marginFloor ? "miss" : ""}>{pct(result.marginPct)}</span></td>
                <td data-label={`Ready by ${sayDate(week.monday)}`}>{week.late(result.plan).length ? <span className="miss">No, {count(Math.max(...week.late(result.plan).map((s) => s.lead)), "week")}</span> : "Yes"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Note({ text }: { text: string }) {
  const [said, setSaid] = useState("");
  const box = useRef<HTMLPreElement>(null);
  useEffect(() => setSaid(""), [text]);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setSaid("Copied.");
    } catch {
      getSelection()?.selectAllChildren(box.current!);
      setSaid("This browser blocks copying. The text is selected, copy it with your keyboard or menu.");
    }
  };
  return (
    <section>
      <h2>Monday note</h2>
      <p className="quiet">For the SOC director, account management and the executive team. It follows every change above.</p>
      <pre ref={box}>{text}</pre>
      <button type="button" onClick={() => void copy()}>Copy the note</button> <span role="status">{said}</span>
    </section>
  );
}

const FIELDS: { key: keyof Settings; label: string; low: number; high: number }[] = [
  { key: "queueMinutes", label: "Minutes an hour an analyst is on the queue", low: 10, high: 60 },
  { key: "criticalAllowed", label: "Late Critical alerts you accept in a week", low: 0, high: 1000 },
  { key: "marginFloor", label: "Lowest margin you accept, %", low: -100, high: 100 },
  { key: "creditPct", label: "Service credit below contract, % of fee", low: 0, high: 100 },
  { key: "deepCreditPct", label: "Service credit more than 5 points below, % of fee", low: 0, high: 100 },
  { key: "moveAllowance", label: "Allowance for a moved shift, $ per analyst a month", low: 0, high: 100_000 },
  { key: "tuneCost", label: "Upkeep of one grouped rule, $ a month", low: 0, high: 100_000 },
  { key: "onCallRate", label: "On call, $ an hour", low: 0, high: 1000 },
  { key: "onCallDelay", label: "Minutes until on call picks up", low: 0, high: 240 },
  { key: "nightRate", label: "US night analyst, $ an hour", low: 0, high: 1000 },
  { key: "leadMove", label: "Notice to move a shift, weeks", low: 0, high: 52 },
  { key: "leadOnCall", label: "Notice for on call, weeks", low: 0, high: 52 },
  { key: "leadUsHire", label: "Time to hire in the US, weeks", low: 0, high: 52 },
  { key: "leadOtherHire", label: "Time to hire elsewhere, weeks", low: 0, high: 52 },
];

function Assumptions({ settings, onChange }: { settings: Settings; onChange: (s: Settings) => void }) {
  return (
    <section>
      <details>
        <summary>Costs, notice periods and limits</summary>
        <p className="quiet">Invented starting values. Put in your own; the results above follow, and the search uses them the next time you press it.</p>
        <div className="fields">
          {FIELDS.map((f) => <NumberField key={f.key} label={f.label} low={f.low} high={f.high} value={settings[f.key]} onChange={(n) => onChange({ ...settings, [f.key]: n })} />)}
        </div>
        <p className="quiet">Margin is fees less analysts, platform cost per client, service credits and the plan. Overhead is not in it, so it is not EBITDA.</p>
      </details>
    </section>
  );
}
