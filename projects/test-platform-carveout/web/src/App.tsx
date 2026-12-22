import { useState } from "react";
import { Boundaries } from "./Boundaries.js";
import { Cutover } from "./Cutover.js";
import { Triage } from "./Triage.js";

const TABS = [["Service boundaries", Boundaries], ["Safe cutover", Cutover], ["AI bug triage", Triage]] as const;

export function App() {
  const [tab, setTab] = useState(0);
  return (
    <main>
      <h1>Split the testing platform without breaking a release</h1>
      <p className="lead">Test cycles, testers, devices, bug reports and payouts share one application and one database. Decide the service boundaries, move bug reports out safely, then add AI triage that fails in a known way. All data is invented.</p>
      <nav>{TABS.map(([name], i) => <button key={name} aria-pressed={tab === i} onClick={() => setTab(i)}>{i + 1}. {name}</button>)}</nav>
      {TABS.map(([name, Panel], i) => <section key={name} hidden={tab !== i}><Panel /></section>)}
    </main>
  );
}
