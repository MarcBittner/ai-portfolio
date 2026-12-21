import { Catalogue } from "./Catalogue";
import { Gate } from "./Gate";
import { Tabs } from "./ds";
import { Pipeline } from "./Pipeline";
import { Vitals } from "./Vitals";

export function App() {
  return (
    <>
      <header>
        <h1>UI component release gate</h1>
        <p>
          A documented component library with accessibility checks built in, the pipeline that gates
          it, live Core Web Vitals with a budget, and a release gate that holds a change that breaks
          a component. Start on the first tab and follow the tabs left to right.
        </p>
      </header>
      <main>
        <Tabs
          label="Sections"
          tabs={[
            { id: "components", label: "1. Components", panel: <Catalogue /> },
            { id: "pipeline", label: "2. Pipeline", panel: <Pipeline /> },
            { id: "vitals", label: "3. Vitals and traces", panel: <Vitals /> },
            { id: "gate", label: "4. Release gate", panel: <Gate /> },
          ]}
        />
      </main>
    </>
  );
}
