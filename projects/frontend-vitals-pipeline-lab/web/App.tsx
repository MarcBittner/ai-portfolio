import { Catalogue } from "./Catalogue";
import { Tabs } from "./ds";
import { Pipeline } from "./Pipeline";
import { Vitals } from "./Vitals";

export function App() {
  return (
    <>
      <header>
        <h1>Frontend vitals and pipeline lab</h1>
        <p>
          A small design system with built-in accessibility checks, the build pipeline that gates
          it, and live Core Web Vitals collection with a budget. Start on the first tab, then follow
          the tabs left to right.
        </p>
      </header>
      <main>
        <Tabs
          label="Sections"
          tabs={[
            { id: "components", label: "1. Components", panel: <Catalogue /> },
            { id: "pipeline", label: "2. Pipeline", panel: <Pipeline /> },
            { id: "vitals", label: "3. Vitals and traces", panel: <Vitals /> },
          ]}
        />
      </main>
    </>
  );
}
