import { useEffect, useState } from "react";
import { api, type Policy, type PolicyIssue, type Start } from "./api.ts";

type Scope = Policy["tables"][string]["scope"];
type Cls = Policy["tables"][string]["columns"][string];
const NAMES: Record<Cls, string> = { show: "show", token: "token", scrub: "scrub", hide: "hide" };

function scopes(start: Start, table: string): { label: string; scope: Scope }[] {
  const { columns, foreignKeys } = start.catalog.tables[table]!;
  const shipped = start.policy.tables[table]?.scope;
  const options: { label: string; scope: Scope }[] = shipped?.kind === "own" ? [{ label: name(table, shipped), scope: shipped }] : [];
  for (const k of foreignKeys) options.push({ label: name(table, { kind: "via", column: k.column, table: k.table }), scope: { kind: "via", column: k.column, table: k.table } });
  if ("platform_id" in columns && "merchant_id" in columns) {
    const noMerchant: Scope = { kind: "own", platform: "platform_id", merchant: null };
    options.push({ label: name(table, noMerchant), scope: noMerchant });
  }
  options.push({ label: name(table, { kind: "shared" }), scope: { kind: "shared" } });
  return options;
}
function name(table: string, s: Scope): string {
  if (s.kind === "shared") return "shared: the same for every customer";
  if (s.kind === "via") return `through ${s.column} to ${s.table}`;
  return `own columns: ${s.platform}${s.merchant ? ` and ${s.merchant}` : table === "platforms" ? "" : ", merchant ignored"}`;
}

export function PolicyEditor({ start, policy, setPolicy, onBack }: { start: Start; policy: Policy; setPolicy: (p: Policy) => void; onBack: () => void }) {
  const [issues, setIssues] = useState<PolicyIssue[]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    let current = true;
    api.check(policy).then(
      (r) => {
        if (!current) return;
        setIssues(r.issues);
        setError("");
      },
      (e: Error) => current && setError(e.message),
    );
    return () => void (current = false);
  }, [policy]);

  const edit = (f: (p: Policy) => void) => {
    const next = structuredClone(policy);
    f(next);
    setPolicy(next);
  };
  const closed = new Set(issues.filter((i) => i.level === "block").map((i) => i.table));

  return (
    <>
      <section className="setup">
        <h2>What an agent may see, table by table</h2>
        <p>
          The guard reads this policy and nothing else, so a new table or column needs an entry here and no change to the guard. The policy is checked against the keys and
          rights in the database. A mistake closes the table. Your edits stay in this browser.
        </p>
        <button className="go" onClick={onBack}>Run the query with this policy</button>
        {error && <p className="error" role="alert">{error}</p>}
        <p className="small">
          <b>token</b> gives the same person the same code. <b>scrub</b> cuts emails and long numbers out of free text. <b>hide</b> and columns without a class do not exist for the agent.
        </p>
      </section>
      <div className="tables">
        {Object.entries(policy.tables).map(([table, t]) => {
          const options = scopes(start, table);
          const chosen = options.findIndex((o) => JSON.stringify(o.scope) === JSON.stringify(t.scope));
          return (
            <section key={table} className={closed.has(table) ? "closed" : ""}>
              <h3>{table}{closed.has(table) && <em> closed</em>}</h3>
              {issues.filter((i) => i.table === table).map((i) => <p key={i.message} className={i.level}>{i.message}</p>)}
              <label>
                Belongs to a customer
                <select value={chosen} onChange={(e) => edit((p) => (p.tables[table]!.scope = options[Number(e.target.value)]!.scope))}>
                  {options.map((o, i) => <option key={o.label} value={i}>{o.label}</option>)}
                </select>
              </label>
              <dl>
                {Object.entries(start.catalog.tables[table]?.columns ?? {}).map(([column, c]) => (
                  <div key={column}>
                    <dt>{column}</dt>
                    <dd>
                      <select
                        aria-label={`${table}.${column}`}
                        value={t.columns[column] ?? ""}
                        className={t.columns[column] ?? "open"}
                        onChange={(e) =>
                          edit((p) => {
                            if (e.target.value) p.tables[table]!.columns[column] = e.target.value as Cls;
                            else delete p.tables[table]!.columns[column];
                          })
                        }
                      >
                        <option value="">not classified</option>
                        {(Object.keys(NAMES) as Cls[]).map((k) => <option key={k} value={k}>{NAMES[k]}</option>)}
                      </select>
                      {!c.readable && <small>no database right</small>}
                    </dd>
                  </div>
                ))}
              </dl>
            </section>
          );
        })}
      </div>
    </>
  );
}
