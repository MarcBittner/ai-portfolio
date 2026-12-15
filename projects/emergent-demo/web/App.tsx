import { useState } from "react";
import { AppsScreen } from "./AppsScreen";
import { BuildScreen } from "./BuildScreen";
import { GateScreen } from "./GateScreen";
import { useBudgetMeasurement } from "./api";
import { audit } from "./core/audit";
import { useWorkbench } from "./store";

type Screen = "build" | "gate" | "apps";

export const AFFILIATION = "Independent portfolio demo built for Emergent; not affiliated with Emergent and not their product.";

const NAV: Array<{ id: Screen; label: string }> = [
  { id: "build", label: "1. Build session" },
  { id: "gate", label: "2. Publish gate" },
  { id: "apps", label: "3. Apps and versions" },
];

export function App() {
  const [screen, setScreen] = useState<Screen>("build");
  const { page, metrics } = useWorkbench();
  useBudgetMeasurement();
  const open = audit(page, metrics).length;

  return (
    <div className="shell">
      <header>
        <h1>Build session workbench</h1>
        <p className="muted">
          What a user of an agent app builder sees, and the frontend guarantees that make it safe at scale: a streamed component tree renders in a sandboxed preview,
          every change passes design-token, accessibility and performance gates, and a build is published or rolled back. All apps, rows and numbers here are synthetic.
        </p>
        <div className="ai" aria-label="Where AI is used">
          <span className="tier">Rules engine (no model)</span>
          <p>
            No AI model is called on this page. In a real builder a model would write the plan; here a rules engine turns your sentence into component operations.
            Tested code decides everything that matters: the registry validator, the accessibility audit, token drift, the performance budgets and the publish gate.
          </p>
        </div>
        <details className="try" open>
          <summary>Try this (about 3 minutes)</summary>
          <ol>
            <li>The sign-up form is preloaded. In <b>Build session</b>, press <b>Make the button yellow</b>: the plan streams into the step log and the sandboxed preview redraws node by node.</li>
            <li>Press <b>Make the button #ff00ff</b> and <b>Add a carousel of featured items</b>: a raw colour and an unregistered component are rejected, and the step log says why.</li>
            <li>Press <b>Add a products table</b>: 2,000 rows fail the list budget.</li>
            <li>Open <b>Publish gate</b>: contrast and list findings. Publish is disabled. Press <b>Apply fix</b> on each, then <b>Publish</b>.</li>
            <li>Open <b>Apps and versions</b>: scroll a gallery of 5,000 apps, compare v2 with v3, and roll back. Rolling back to v1 brings back a retired design token that the gate flags.</li>
          </ol>
        </details>
        <nav aria-label="Screens" className="row">
          {NAV.map((n) => (
            <button key={n.id} data-tab={n.id} aria-current={screen === n.id ? "page" : undefined} className={screen === n.id ? "tab on" : "tab"} onClick={() => setScreen(n.id)}>
              {n.label}
              {n.id === "gate" && open > 0 ? ` (${open} open)` : ""}
            </button>
          ))}
        </nav>
      </header>
      <main>
        {screen === "build" && <BuildScreen />}
        {screen === "gate" && <GateScreen />}
        {screen === "apps" && <AppsScreen />}
      </main>
      <footer>
        <p>{AFFILIATION}</p>
        <p>All data is synthetic. State is per browser tab and resets when you reload.</p>
      </footer>
    </div>
  );
}
