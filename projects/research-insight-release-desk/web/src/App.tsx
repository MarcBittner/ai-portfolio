import { useEffect, useState } from "react";
import { api, type Study } from "./api";
import Ask from "./Ask";
import Release from "./Release";
import Monitor from "./Monitor";
import Mcp from "./Mcp";

const TABS = ["Release check", "Ask the study", "Traces and alerts", "MCP tools"] as const;

export default function App() {
  const [tab, setTab] = useState<(typeof TABS)[number]>("Release check");
  const [study, setStudy] = useState<Study>();
  const [error, setError] = useState("");
  useEffect(() => {
    api<Study>("/api/study").then(setStudy).catch((e) => setError(e.message));
  }, []);
  return (
    <main>
      <header>
        <h1>Research insight release desk</h1>
        <p>
          A feature answers questions about a user research study and cites participant responses. Before a new version
          ships, check that it finds the evidence, cites it, admits what the study cannot say, and leaks nothing.
        </p>
        {study && <p className="muted">Study: {study.study.name} ({study.study.methods}). All data is invented.</p>}
      </header>
      <nav>
        {TABS.map((t) => (
          <button key={t} className={t === tab ? "on" : ""} onClick={() => setTab(t)}>{t}</button>
        ))}
      </nav>
      {error && <p className="bad">{error}</p>}
      {study && (
        <>
          <div hidden={tab !== "Release check"}><Release /></div>
          <div hidden={tab !== "Ask the study"}><Ask study={study} /></div>
          {tab === "Traces and alerts" && <Monitor study={study} />}
          <div hidden={tab !== "MCP tools"}><Mcp /></div>
        </>
      )}
    </main>
  );
}
