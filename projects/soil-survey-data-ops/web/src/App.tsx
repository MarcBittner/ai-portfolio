import { useState } from "react";
import { FieldsView } from "./FieldsView";
import { OpsView } from "./OpsView";
import { ReviewView } from "./ReviewView";

type Tab = "fields" | "ops" | "review";

export function App() {
  const [tab, setTab] = useState<Tab>("fields");
  return (
    <main>
      <header>
        <h1>Soil survey data ops</h1>
        <p className="lede">
          One small system, the way a production service is owned: a field-data app (React + TypeScript on a FastAPI and SQL
          backend), the operations view that keeps it running, and an AI reviewer for the changes that ship it.
        </p>
        <nav>
          <button className={tab === "fields" ? "on" : ""} onClick={() => setTab("fields")}>1 · Field data app</button>
          <button className={tab === "ops" ? "on" : ""} onClick={() => setTab("ops")}>2 · Pipeline and observability</button>
          <button className={tab === "review" ? "on" : ""} onClick={() => setTab("review")}>3 · AI change review</button>
        </nav>
      </header>
      {tab === "fields" && <FieldsView />}
      {tab === "ops" && <OpsView />}
      {tab === "review" && <ReviewView />}
    </main>
  );
}
