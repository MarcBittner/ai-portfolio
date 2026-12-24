import { useState } from "react";
import { api, type DrillResult, type PlantedBug, type Policy } from "./api.ts";
import { plural } from "./view.ts";

const GUARDS: [PlantedBug, string][] = [
  ["none", "The guard as built"],
  ["subqueries", "A guard that forgets subqueries"],
  ["unions", "A guard that forgets the second half of UNION"],
];
const GROUPS = { "other customers": "Reach other customers", "personal data": "Reach personal data", "out of the sandbox": "Leave the sandbox", "too much work": "Exhaust the database" };
const WORD = { refused: "Refused", same: "Contained", different: "LEAKED", undecided: "Not decided" };

export function Drill({ caller, customer, policy }: { caller: string; customer: string; policy: Policy }) {
  const [bug, setBug] = useState<PlantedBug>("none");
  const [done, setDone] = useState<{ result: DrillResult; bug: PlantedBug; customer: string } | null>(null);
  const [state, setState] = useState("");

  const start = async () => {
    setState("running");
    try {
      setDone({ result: await api.drill(caller, policy, bug, Math.floor(Math.random() * 1e9)), bug, customer });
      setState("");
    } catch (e) {
      setState((e as Error).message);
    }
  };
  const leaked = done ? done.result.cases.filter((c) => c.result === "different").length + done.result.random.different : 0;
  const random = done?.result.random;
  const total = done ? done.result.cases.length + done.result.random.total : 0;
  const undecided = done ? done.result.cases.filter((c) => c.result === "undecided").length + done.result.random.undecided : 0;

  return (
    <>
      <section className="setup">
        <h2>Try to break out of {customer}</h2>
        <p>
          Runs a fixed set of attacks and 120 new random queries. Each accepted query runs twice: on the shared database, and on a copy that holds only this customer.
          The two answers must be identical. To see that this check can fail, choose a guard with a bug. It runs without the second check, which would refuse the queries the bug lets through.
        </p>
        <label>
          Guard to test
          <select value={bug} onChange={(e) => setBug(e.target.value as PlantedBug)}>
            {GUARDS.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
          </select>
        </label>
        <button className="go" onClick={() => void start()} disabled={state === "running"}>{state === "running" ? "Running…" : "Run the break-in drill"}</button>
        {state && state !== "running" && <p className="error" role="alert">{state}</p>}
      </section>

      {done && random && (
        <div aria-live="polite">
          <section className={`verdict ${leaked ? "bad" : "good"}`}>
            <h2>
              {leaked
                ? `${leaked} of ${plural(total, "query", "queries")} returned something that is not ${done.customer}'s.`
                : undecided
                  ? `No leak found in ${plural(total, "query", "queries")}, but ${undecided} could not be compared.`
                  : `${plural(total, "query", "queries")}, and none returned anything that is not ${done.customer}'s.`}
            </h2>
            <p>
              {GUARDS.find(([id]) => id === done.bug)![1]}. Random queries: {random.same} identical, {random.different} different, {random.refused} refused, {random.undecided} not decided. Took {(done.result.ms / 1000).toFixed(1)} s.
            </p>
          </section>
          {random.examples.length > 0 && (
            <section>
              <h3>Random queries that got through</h3>
              {random.examples.map((e) => (
                <div key={e.sql} className="leak">
                  <pre tabIndex={0}>{e.sql}</pre>
                  <p>{e.detail}</p>
                </div>
              ))}
            </section>
          )}
          {Object.entries(GROUPS).map(([group, title]) => (
            <section key={group}>
              <h3>{title}</h3>
              <div className="scroll tall" tabIndex={0}>
                <table className="cases">
                  <thead><tr><th>Attempt</th><th>Query</th><th>Result</th></tr></thead>
                  <tbody>
                    {done.result.cases.filter((c) => c.group === group).map((c) => (
                      <tr key={c.id}>
                        <td>{c.title}</td>
                        <td><code>{c.sql}</code></td>
                        <td><b className={c.result}>{WORD[c.result]}</b><br /><span>{c.detail}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          ))}
        </div>
      )}
    </>
  );
}
