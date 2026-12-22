import { useCallback, useEffect, useState } from "react";
import { Overview, get, post, signIn, when } from "./api";
import { ClaimPanel } from "./ClaimPanel";
import { Audit, Certified, Feeds } from "./Tabs";
import { Worklist } from "./Worklist";

const TABS = ["Worklist", "Data feeds", "Certified data", "Audit history"] as const;
const USERS = [
  { id: "analyst", label: "A. Rivera, analyst" },
  { id: "lead", label: "J. Chen, lead" },
  { id: "auditor", label: "M. Okafor, auditor" },
];

export function App() {
  const [userId, setUserId] = useState("analyst");
  const [tab, setTab] = useState<(typeof TABS)[number]>("Worklist");
  const [data, setData] = useState<Overview | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [version, setVersion] = useState(0);

  const load = useCallback(async () => {
    setData(await get<Overview>("overview"));
    setVersion((v) => v + 1);
  }, []);

  useEffect(() => {
    setError("");
    signIn(userId).then(load).catch((e) => setError(e.message));
  }, [userId, load]);

  const run = async (work: () => Promise<unknown>) => {
    setError("");
    try {
      await work();
    } catch (e) {
      setError((e as Error).message);
    }
    await load().catch((e) => setError(e.message));
  };

  return (
    <main>
      <header>
        <div>
          <h1>Revenue cycle follow-up desk</h1>
          <p>Unpaid, denied and short-paid claims from the data platform, with every action on record. All data is invented.</p>
        </div>
        <div className="row">
          <label>
            Signed in as{" "}
            <select value={userId} onChange={(e) => setUserId(e.target.value)}>
              {USERS.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.label}
                </option>
              ))}
            </select>
          </label>
          <button
            className="quiet"
            onClick={() =>
              run(async () => {
                await post("reset", {});
                setSelected(null);
              })
            }
          >
            Reset sample data
          </button>
        </div>
      </header>

      {data?.feeds.map((f) =>
        f.refused ? (
          <div key={f.feed} className="banner bad" role="alert">
            <b>Latest {f.feed} delivery refused.</b> Showing data as of {f.asOf ? when(f.asOf) : "never"}. {f.refused.join(" ")}
          </div>
        ) : null,
      )}
      {data && (
        <div className="freshness">
          {data.feeds.map((f) => (
            <span key={f.feed} className={f.fresh && !f.refused ? "pill good" : "pill bad"}>
              {f.feed} as of {f.asOf ? when(f.asOf) : "never"} · {f.refused ? "newer delivery refused" : f.fresh ? "within 24 h" : "stale"}
            </span>
          ))}
        </div>
      )}

      <nav>
        {TABS.map((t) => (
          <button key={t} className={t === tab ? "tab on" : "tab"} onClick={() => setTab(t)}>
            {t}
          </button>
        ))}
      </nav>
      {error && (
        <div className="banner bad" role="alert">
          {error}
        </div>
      )}
      {!data && !error && <p>Loading…</p>}

      {data && tab === "Worklist" && (
        <>
          {selected && <ClaimPanel key={selected} claimNo={selected} version={version} onClose={() => setSelected(null)} run={run} />}
          <Worklist claims={data.claims} selected={selected} onSelect={setSelected} />
        </>
      )}
      {data && tab === "Data feeds" && <Feeds data={data} run={run} />}
      {data && tab === "Certified data" && <Certified data={data} run={run} />}
      {data && tab === "Audit history" && <Audit version={version} />}
    </main>
  );
}
