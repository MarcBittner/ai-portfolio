import { useEffect, useState } from "react";

import { call } from "./api";
import Ask from "./Ask";
import Routing from "./Routing";
import Stack from "./Stack";
import type { Audit, Rules, Run } from "./types";

const START: Rules = {
  mql_score: 60, sla_tier1: 1, sla_tier2: 4, sla_tier3: 24,
  tier1_to_owner: false, partner_to_manager: false, skip_away_reps: false, escalate_missed: false,
};
const TABS = ["Tool stack", "Lead routing and SLAs", "Ask the data"] as const;

export default function App() {
  const [tab, setTab] = useState<(typeof TABS)[number]>(TABS[0]);
  const [overrides, setOverrides] = useState<Record<string, string>>({});
  const [rules, setRules] = useState<Rules>(START);
  const [audit, setAudit] = useState<Audit>();
  const [run, setRun] = useState<Run>();
  const [error, setError] = useState("");

  useEffect(() => { call<Audit>("/api/stack", { overrides }).then(setAudit).catch((e) => setError(e.message)); }, [overrides]);
  useEffect(() => { call<Run>("/api/routing", rules).then(setRun).catch((e) => setError(e.message)); }, [rules]);

  return (
    <main>
      <h1>GTM operations desk</h1>
      <p className="lede">Which sales and marketing tools to keep or cut, and why inbound leads wait too long. All data is invented.</p>
      <nav>
        {TABS.map((t) => <button key={t} className={t === tab ? "on" : ""} onClick={() => setTab(t)}>{t}</button>)}
      </nav>
      {error && <p className="bad">{error}</p>}
      {tab === "Tool stack" && audit && <Stack audit={audit} overrides={overrides} setOverrides={setOverrides} />}
      {tab === "Lead routing and SLAs" && run && <Routing run={run} rules={rules} setRules={setRules} start={START} />}
      {tab === "Ask the data" && <Ask rules={rules} overrides={overrides} />}
    </main>
  );
}
