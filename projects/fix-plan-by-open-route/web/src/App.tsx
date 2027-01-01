import { useMemo } from "react";
import { BriefView } from "./Brief";
import { CheckView } from "./Check";
import { checkWork } from "./engine/check";
import { confirm } from "./engine/apply";
import { parseFiles } from "./engine/parse";
import { makePlan, moreHours } from "./engine/plan";
import { FilesView } from "./FilesView";
import { PlanView } from "./Plan";
import { RoutesView } from "./Routes";
import { START, TABS, useModel, useStored, useTab, type Tab } from "./state";

export function App() {
  const [state, change] = useStored();
  const [tab, go] = useTab();
  const { world, model } = useModel(state.files);
  const { plan, more, second } = useMemo(() => {
    const plan = makePlan(world, model, state.hours, state.pins, state.monday);
    return { plan, more: moreHours(world, model, state.hours, state.pins, state.monday, plan), second: confirm(state.files, plan.chosen, state.monday) };
  }, [world, model, state.files, state.hours, state.pins, state.monday]);
  const report = useMemo(() => state.friday && checkWork(parseFiles(state.friday.files), world), [state.friday, world]);
  const sample = state.files === START.files || JSON.stringify(state.files) === JSON.stringify(START.files);

  return (
    <>
      <header>
        <div className="wrap top">
          <div>
            <h1>Fix plan by open route</h1>
            <p>For the head of security: which tickets get this week's few engineer hours, so that no outsider can reach customer data.</p>
          </div>
          <div className="side">
            <span className="tag">{sample ? "Invented company" : "Your files"}</span>
            <button onClick={() => { change(() => START); go("plan"); }}>Reset sample data</button>
          </div>
        </div>
        <nav className="wrap" aria-label="Screens">
          {(Object.keys(TABS) as Tab[]).map((t) => <a key={t} href={`#${t}`} aria-current={t === tab ? "page" : undefined}>{TABS[t]}</a>)}
        </nav>
      </header>
      <main className="wrap">
        {tab === "plan" && <PlanView {...{ world, model, plan, more, second, change }} pins={state.pins} />}
        {tab === "routes" && <RoutesView {...{ world, model, plan }} />}
        {tab === "check" && <CheckView {...{ plan, report, state, change }} />}
        {tab === "brief" && <BriefView {...{ world, model, plan, more, report }} />}
        {tab === "files" && <FilesView {...{ state, change }} />}
      </main>
      <footer className="wrap">The files are read in this browser tab and are not sent anywhere. They are forgotten when the tab is closed.</footer>
    </>
  );
}
export type Change = ReturnType<typeof useStored>[1];
