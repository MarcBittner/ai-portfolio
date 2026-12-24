import { StrictMode, useState } from "react";
import { createRoot } from "react-dom/client";
import { Ask } from "./Ask";
import { Customers } from "./Customers";
import { Load } from "./Load";
import "./style.css";

const TABS = ["Customers", "Nightly load", "Ask the documents"] as const;

function App() {
  const [tab, setTab] = useState<(typeof TABS)[number]>("Customers");
  const [load, setLoad] = useState<1 | 2>(1);
  const [role, setRole] = useState<"analyst" | "steward">("analyst");
  const [decisions, setDecisions] = useState<Record<string, boolean>>({});
  return (
    <main>
      <header>
        <h1>Audience match and answer desk</h1>
        <p>A retailer keeps each shopper in Salesforce, HubSpot and Adobe web data. This joins them into one customer,
          checks each nightly load, and answers questions from the project documents. All data is invented.</p>
        <div className="bar">
          <label>Viewing as
            <select value={role} onChange={(e) => setRole(e.target.value as typeof role)}>
              <option value="analyst">Analyst (masked)</option>
              <option value="steward">Data steward (full)</option>
            </select>
          </label>
          <button className={load === 1 ? "primary" : ""} onClick={() => setLoad(load === 1 ? 2 : 1)}>
            {load === 1 ? "Run tonight's load" : "Back to before tonight's load"}
          </button>
          <span className="muted">{load === 1 ? "Showing load 1" : "Showing loads 1 and 2"}</span>
        </div>
        <nav>{TABS.map((t) =>
          <button key={t} className={t === tab ? "on" : ""} onClick={() => setTab(t)}>{t}</button>)}</nav>
      </header>
      {tab === "Customers" && <Customers load={load} role={role} decisions={decisions} setDecisions={setDecisions} />}
      {tab === "Nightly load" && <Load load={load} />}
      {tab === "Ask the documents" && <Ask />}
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
