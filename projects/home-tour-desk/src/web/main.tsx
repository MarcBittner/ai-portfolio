import { useState } from "react";
import { createRoot } from "react-dom/client";
import { api } from "./api";
import { Homes } from "./Homes";
import { Operations } from "./Operations";
import { Tours } from "./Tours";
import "./style.css";

const TABS = ["Find a home", "Booked tours", "Operations"] as const;

function App() {
  const [tab, setTab] = useState<(typeof TABS)[number]>("Find a home");
  const [generation, setGeneration] = useState(0);
  return (
    <>
      <header>
        <h1>Home Tour Desk</h1>
        <p>Search homes by what they cost each month and book a tour. No agent is booked twice, and a booking is kept when the agent calendar fails.</p>
      </header>
      <main>
        <nav>
          {TABS.map((t) => (
            <button key={t} className={t === tab ? "on" : ""} onClick={() => setTab(t)}>
              {t}
            </button>
          ))}
          <button
            onClick={async () => {
              await api("/api/reset", {});
              setGeneration(generation + 1);
            }}
          >
            Reset sample data
          </button>
        </nav>
        <div key={generation}>
          {tab === "Find a home" && <Homes />}
          {tab === "Booked tours" && <Tours />}
          {tab === "Operations" && <Operations />}
        </div>
        <p className="note">All homes, agents and prices are invented. Use a made-up name and email.</p>
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
