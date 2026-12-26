import { useMemo, useState } from "react";
import { Board } from "./Board.tsx";
import { CrewLoad } from "./CrewLoad.tsx";
import { DataPage } from "./DataPage.tsx";
import type { Draft } from "./DataPage.tsx";
import { say } from "./dates.ts";
import { NotePanel } from "./NotePanel.tsx";
import { read } from "./parse.ts";
import { asFiled, find, firm, judge, outcome, signed } from "./plan.ts";
import type { Outcome } from "./plan.ts";
import { PlanPanel } from "./PlanPanel.tsx";
import { SAMPLE_DESK, useDesk, useRoute } from "./state.ts";
import type { Expected, Plan, Studio } from "./types.ts";
import { agreeText, count, listed, samePlan } from "./words.ts";

/** What is wrong this week, in the order a delivery lead needs it. */
function Brief({ s, plan, o, expected }: { s: Studio; plan: Plan; o: Outcome; expected: Expected }) {
  const jobs = signed(s);
  const bad = jobs.filter((j) => !o.runs[j.name].launch || o.runs[j.name].late);
  const kinds = bad.map((j) => ({ j, v: judge(s, plan, o, j.name, expected) }));
  const of = (kind: string) => kinds.filter((x) => x.v.kind === kind).map((x) => x.j.name);
  const green = bad.filter((j) => j.says === "green").length;
  const [stuck, people, time] = [of("stuck"), of("people"), of("time")];
  return (
    <>
      <h1>
        {bad.length ? `${bad.length} of ${jobs.length} launch dates will not hold.` : `All ${count(jobs.length, "launch date")} hold.`}
        {bad.length > 0 && green > 0 && (
          <span> {green === bad.length ? (green === 1 ? "It is" : green === 2 ? "Both are" : `All ${green} are`) : `${green} of them ${green === 1 ? "is" : "are"}`} reported green.</span>
        )}
      </h1>
      <p className="lead">
        {stuck.length > 0 && <><b>More people will not help {listed(stuck)}:</b> a part of the work has stopped improving fast enough in testing. </>}
        {people.length > 0 && <><b>{listed(people)} {people.length === 1 ? "is" : "are"} short of people:</b> the crew cannot serve every launch at once. </>}
        {time.length > 0 && <><b>{listed(time)} {time.length === 1 ? "needs" : "need"} less scope or more time,</b> even with the whole studio on it. </>}
        {!bad.length && "Each part is on pace to reach its agreed test result, with the people you have."}
      </p>
    </>
  );
}

function PlanBrief({ s, plan, o }: { s: Studio; plan: Plan; o: Outcome }) {
  const jobs = signed(s);
  const lost = jobs.filter((j) => o.runs[j.name].broken);
  const moved = jobs.filter((j) => !o.runs[j.name].broken && o.runs[j.name].late);
  const agree = agreeText(s, plan);
  const kept = jobs.length - lost.length - moved.length;
  return (
    <>
      <h1>
        With this plan {kept === jobs.length ? `all ${jobs.length}` : `${kept} of ${jobs.length}`} dates hold
        {moved.length > 0 && <>, {moved.length} {moved.length === 1 ? "moves" : "move"}</>}
        {lost.length > 0 && <span>, {lost.length} {lost.length === 1 ? "is" : "are"} lost</span>}.
      </h1>
      <p className="lead">
        {lost.length > 0 && <><b>{listed(lost.map((j) => j.name))}:</b> {lost.length === 1 ? "it misses its" : "they miss their"} date or cannot launch. Tell the client now, not in the last week. </>}
        {moved.length > 0 && <><b>{listed(moved.map((j) => `${j.name} to ${say(o.runs[j.name].launch!)}`))}:</b> the client has to agree. </>}
        {agree.length > 0 && <><b>Clients who must also say yes:</b> {agree.join("; ")}. </>}
        {o.shortOfReviewers && <><b>There are not enough reviewers</b> to check that much output by hand. </>}
        {!lost.length && !moved.length && !agree.length && !o.shortOfReviewers && "Nobody has to be told about a new date."}
      </p>
    </>
  );
}

export function App() {
  const [desk, setDesk] = useDesk();
  const route = useRoute();
  const [busy, setBusy] = useState(false);
  /** Tables typed on the data page and not used yet. Kept here, so that a look at the week does not lose them. */
  const [draft, setDraft] = useState<Draft | null>(null);
  const { studio: given } = useMemo(() => read(desk.texts, desk.monday), [desk.texts, desk.monday]);
  const s = useMemo(() => firm(given!, desk.refused), [given, desk.refused]);
  const filed = useMemo(() => asFiled(s), [s]);
  const plan = desk.plan ?? filed;
  const before = useMemo(() => outcome(given!, filed, desk.expected), [given, filed, desk.expected]);
  const now = useMemo(() => outcome(s, plan, desk.expected), [s, plan, desk.expected]);

  const search = (refused: string[], expected = desk.expected) => {
    if (busy) return;
    setBusy(true);
    // Lets the button show that it works before the search takes the thread.
    setTimeout(() => {
      const f = find(given!, expected, refused);
      setDesk((d) => (d.texts === desk.texts ? { ...d, refused, expected, plan: f.plan, found: true, complete: f.complete } : d));
      setBusy(false);
    }, 30);
  };
  const edit = (next: Plan) =>
    setDesk((d) => ({ ...d, plan: samePlan(s, next) && !d.refused.length ? null : next, found: false }));
  const clear = () => setDesk((d) => ({ ...d, plan: null, found: false, refused: [] }));
  const reset = () => {
    setDraft(null);
    setDesk(SAMPLE_DESK);
    window.scrollTo(0, 0);
  };

  return (
    <>
      <header className="top">
        <a className="mark" href="#week">Monday launch call</a>
        <nav>
          <a href="#week" aria-current={route === "week" ? "page" : undefined}>This week</a>
          <a href="#data" aria-current={route === "data" ? "page" : undefined}>Your data</a>
          <button className="plain" onClick={reset}>Reset sample data</button>
        </nav>
      </header>
      {route === "data" ? (
        <DataPage draft={draft ?? desk} onDraft={(change) => setDraft((d) => ({ ...(d ?? desk), ...change(d ?? desk) }))} onUse={(texts, monday, own) => {
          setDraft(null);
          setDesk({ ...SAMPLE_DESK, texts, monday, own });
          location.hash = "#week";
        }} />
      ) : (
        <main>
          <section className="brief">
            <p className="who">
              Monday {say(s.monday)}, for the head of delivery in an AI studio. Which launch dates will hold, going by test
              results and crew days. {desk.own ? "Your data." : "Sample data, all invented."}
            </p>
            {desk.plan ? <PlanBrief s={s} plan={plan} o={now} /> : <Brief s={s} plan={plan} o={now} expected={desk.expected} />}
            <div className="actions">
              {!desk.found && (
                <button className="main" disabled={busy} onClick={() => search(desk.refused)}>{busy ? "Weighing plans..." : "Find the cheapest plan"}</button>
              )}
              {desk.plan && <button onClick={clear}>Back to how it stands</button>}
              {!desk.plan && <span className="hint">It loses the fewest launches, then costs least. Or press a launch to see why.</span>}
            </div>
          </section>
          {desk.plan && (
            <PlanPanel s={s} plan={plan} o={now} given={given!} found={desk.found} complete={desk.complete} expected={desk.expected} refused={desk.refused} busy={busy}
              onRefuse={(key) => search([...desk.refused, key])}
              onAllow={(key) => search(desk.refused.filter((x) => x !== key))} />
          )}
          <Board s={s} plan={plan} o={now} before={desk.plan ? before : null} expected={desk.expected}
            onPlan={edit}
            onExpected={(key, n) => setDesk((d) => {
              const { [key]: _, ...rest } = d.expected;
              return { ...d, found: false, expected: n === null ? rest : { ...rest, [key]: n } };
            })} />
          <CrewLoad s={s} plan={plan} expected={desk.expected} />
          <NotePanel s={s} plan={plan} o={now} expected={desk.expected} />
          <footer>
            <h2>How a date is worked out</h2>
            <p>
              Each part of a launch has an agreed bar: the share of test cases it must pass. Failures shrink by a steady share from
              round to round, taken from the last two steps. That gives the rounds still to go; more than six counts as stuck.
              Rounds need people, and people go to launches in the order you set. After the last round come preparation and client
              approval. A stuck launch keeps its people until you decide. A day off or a public holiday is not counted.
            </p>
          </footer>
        </main>
      )}
    </>
  );
}
