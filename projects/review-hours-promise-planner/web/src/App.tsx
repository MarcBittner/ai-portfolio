import { useEffect, useMemo, useRef, useState } from "react";
import { AdvicePanel } from "./AdvicePanel";
import { advise, type Advice, bottleneck, candidates } from "./advise";
import { Changes, Team } from "./Edit";
import { DAY_NAMES, hours, type Move, moveKey, type Plan } from "./model";
import { describe, joined, productNote } from "./note";
import { OneOnOnes } from "./OneOnOnes";
import { OwnData } from "./OwnData";
import { Promises } from "./Promises";
import { simulate } from "./simulate";
import { fresh, KEY, liveMoves, liveRules, restore, save, type State } from "./state";
import { Section } from "./ui";
import { Week } from "./Week";

const stored = (): string | null => { try { return localStorage.getItem(KEY); } catch { return null; } };

export function App() {
  const [state, setState] = useState<State>(() => restore(stored()));
  const [advice, setAdvice] = useState<Advice | null>(null);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState("");
  const { plan, applied } = state;
  const ruledOut = useMemo(() => liveRules(plan, state.ruledOut), [plan, state.ruledOut]);
  const searching = useRef<ReturnType<typeof setTimeout>>();
  useEffect(() => { try { localStorage.setItem(KEY, save(state)); } catch { /* private window: the plan lives as long as the tab */ } }, [state]);

  const result = useMemo(() => simulate(plan, applied), [plan, applied]);
  const tight = useMemo(() => bottleneck(plan, applied), [plan, applied]);
  const note = useMemo(() => productNote(plan, applied), [plan, applied]);
  const missed = result.promises.filter((p) => !p.kept).length;

  const change = (next: State) => {
    // A search started on the week as it was must not answer for the week as it is now.
    clearTimeout(searching.current); setBusy(false);
    setState(next); setAdvice(null); setCopied("");
  };
  const edit = (f: (p: Plan) => void) => {
    const next = structuredClone(plan);
    f(next);
    change({ ...state, plan: next, applied: liveMoves(next, applied) });
  };
  const search = (rules: string[]) => {
    clearTimeout(searching.current); setBusy(true);
    // Lets the button repaint before the search takes the thread.
    searching.current = setTimeout(() => { setAdvice(advise(plan, new Set(rules), applied)); setBusy(false); }, 30);
  };
  const setRules = (rules: string[]) => { setState({ ...state, ruledOut: rules }); search(rules); };
  const label = (key: string) => {
    const m: Move | undefined = candidates(plan).find((x) => moveKey(x) === key);
    return m ? describe(plan, m).what : key;
  };
  const name = (id: string) => plan.people.find((p) => p.id === id)!.name;
  const top = () => window.scrollTo({ top: 0 });
  const verdict = !plan.promises.length ? "No promises to check yet." : missed ? plan.promises.length === 1 ? "The promise misses its date." : `${missed} of ${plan.promises.length} promises ${missed === 1 ? "misses its" : "miss their"} date.` : plan.promises.length === 1 ? "The promise holds." : `All ${plan.promises.length} promises hold.`;
  const copy = async () => {
    try { await navigator.clipboard.writeText(note); setCopied("Copied."); } catch { setCopied("Copying is blocked here. Select the text instead."); }
  };

  return (
    <>
      <header>
        <div><h1>Monday review plan</h1><p>For the engineering manager of a team whose agents write the code: which promises hold when every change gets a careful review, and what to change when they do not.</p></div>
        <div className="row"><span className="tag">{state.own ? "your data, in this browser only" : "invented team"}</span>
          <button onClick={() => { change(fresh()); top(); }}>Reset sample data</button></div>
      </header>
      <main>
        <div className={`headline ${missed ? "no" : "ok"}`} role="status">
          <p className="big">{verdict}</p>
          {tight && missed > 0 && <p>Only {name(tight.person)} may approve the promised work in {joined(tight.areas)}. By {DAY_NAMES[tight.day]} that is {joined([`${hours(tight.reading)} of reading`, ...(tight.repairs ? [`${hours(tight.repairs)} on a flaky test`] : []), ...(tight.pairing ? [`${hours(tight.pairing)} of pairing`] : [])])}: <b>{hours(tight.need)}</b> in all. {name(tight.person)} has <b>{hours(tight.have)}</b>.</p>}
          {!tight && missed > 0 && <p>No single person is short of hours for the promised work. The reasons are next to each promise.</p>}
        </div>
        <div className="top">
          <section id="promises" aria-label="Promises"><h2>Promises</h2><Promises plan={plan} moves={applied} result={result} edit={edit} /></section>
          <aside id="plan" aria-label="Advice">
            <AdvicePanel plan={plan} advice={advice} applied={applied} ruledOut={ruledOut} busy={busy} anyLate={missed > 0} label={label}
              find={() => search(ruledOut)} undo={() => change({ ...state, applied: [] })}
              apply={() => { if (advice) { change({ ...state, applied: advice.moves }); top(); } }}
              ruleOut={(k) => setRules([...ruledOut, k])} allow={(k) => setRules(ruledOut.filter((x) => x !== k))} />
          </aside>
        </div>
        <Section id="week" title="Who reads what, day by day" lead="Hours are review hours, after meetings and own work. Set someone away and the dates above move.">
          <p className="now">{verdict} <a href="#plan">Back to the plan</a></p>
          <Week plan={plan} result={result} edit={edit} />
        </Section>
        <Section id="changes" title="Open changes" lead="If a plan, tests or proof that it was run is missing, the change is read a second time unless it goes back first.">
          <Changes plan={plan} result={result} edit={edit} />
        </Section>
        <Section id="note" title="Note for product" lead="What to say in planning, written from the plan as it stands.">
          <pre>{note}</pre><div className="row"><button onClick={copy}>Copy note</button><span role="status">{copied}</span></div>
        </Section>
        <Section id="talks" title="Worth asking in one-on-ones" lead="A number shows where to look. It does not say what happened.">
          <OneOnOnes plan={plan} />
        </Section>
        <Section id="team" title="Team, promises and the bar" lead="Change any of it. The dates follow at once.">
          <Team plan={plan} edit={edit} />
        </Section>
        <Section id="own" title="Use your own queue" lead="Replace the invented team with the changes your team has open today.">
          <OwnData plan={plan} load={(p) => change({ plan: p, applied: liveMoves(p, applied), ruledOut: [], own: true })} />
        </Section>
      </main>
    </>
  );
}
