import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { Gallery } from "./Gallery";
import { MonitorList } from "./MonitorList";
import { MonitorDetail } from "./MonitorDetail";
import type { FeedbackSummary, Monitor } from "./types";

type View = { name: "list" } | { name: "detail"; table: string; metric: string } | { name: "gallery" };

export function App() {
  const [view, setView] = useState<View>({ name: "list" });
  const [monitors, setMonitors] = useState<Monitor[]>([]);
  const [fb, setFb] = useState<FeedbackSummary>({ expected: 0, issue: 0, hint: null });
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const r = await api.monitors();
      setMonitors(r.monitors);
      setFb(r.feedback);
      setError("");
    } catch (e) {
      setError(String(e));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const open = monitors.reduce((n, m) => n + m.open, 0);

  return (
    <div className="shell">
      <header className="top">
        <h1>Table health</h1>
        <nav>
          <button className={view.name !== "gallery" ? "tab on" : "tab"} onClick={() => setView({ name: "list" })}>
            Monitors{open ? ` (${open} open)` : ""}
          </button>
          <button className={view.name === "gallery" ? "tab on" : "tab"} onClick={() => setView({ name: "gallery" })}>
            Components
          </button>
        </nav>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      {view.name === "list" && (
        <MonitorList
          monitors={monitors}
          feedback={fb}
          onOpen={(t, m) => setView({ name: "detail", table: t, metric: m })}
          onReset={async () => {
            await api.reset();
            await load();
          }}
        />
      )}
      {view.name === "detail" && (
        <MonitorDetail
          key={`${view.table}.${view.metric}`}
          table={view.table}
          metric={view.metric}
          onBack={() => setView({ name: "list" })}
          onChanged={load}
        />
      )}
      {view.name === "gallery" && <Gallery />}
    </div>
  );
}
