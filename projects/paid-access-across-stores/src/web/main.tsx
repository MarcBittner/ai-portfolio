import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { CURRENT_RULES, STORE_NAMES, type Plan, type Rules } from "../shared/entitlement";
import type { ReleaseCheck } from "../shared/release";
import type { customerView } from "../server/app";
import { ProfileScreen } from "./ProfileScreen";
import "./style.css";

type View = NonNullable<ReturnType<typeof customerView>>;

const get = <T,>(path: string): Promise<T> =>
  fetch(path).then((r) => (r.ok ? (r.json() as Promise<T>) : Promise.reject(new Error(`${r.status}`))));

const Badge = ({ plan }: { plan: Plan }) => <span className={`badge ${plan}`}>{plan}</span>;

function Customers() {
  const [list, setList] = useState<{ id: string; story: string }[]>([]);
  const [id, setId] = useState("C-101");
  const [delivery, setDelivery] = useState("as_received");
  const [view, setView] = useState<View | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    get<typeof list>("/api/customers").then(setList, () => setError("Could not load customers. Reload the page."));
  }, []);
  useEffect(() => {
    let current = true;
    get<View>(`/api/customers/${id}?delivery=${delivery}`).then(
      (v) => current && (setView(v), setError("")),
      () => current && setError("Could not load this customer. Reload the page."),
    );
    return () => {
      current = false;
    };
  }, [id, delivery]);

  return (
    <section>
      <label>
        Customer
        <select value={id} onChange={(e) => (setId(e.target.value), setDelivery("as_received"))}>
          {list.map((c) => (
            <option key={c.id} value={c.id}>
              {c.id}: {c.story}
            </option>
          ))}
        </select>
      </label>
      {error && <p role="alert">{error}</p>}
      {view && (
        <>
          <p className="answer" data-testid="answer">
            <Badge plan={view.entitlement.plan} /> {view.entitlement.reason}
          </p>
          <div className="columns">
            <div className="grow">
              <h2>What each screen shows</h2>
              <div className="scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Screen</th>
                      <th>Before: own check</th>
                      <th>After: one answer</th>
                    </tr>
                  </thead>
                  <tbody>
                    {view.surfaces.map((s) => (
                      <tr key={s.surface} className={s.surface === view.opensOn ? "here" : ""}>
                        <td>
                          {s.surface}
                          {s.surface === view.opensOn && <em> (customer is here)</em>}
                        </td>
                        <td>
                          <Badge plan={s.before} />
                          {s.before !== s.after && <b className="wrong"> wrong</b>}
                        </td>
                        <td>
                          <Badge plan={s.after} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <h2>Store messages, in the order they arrived</h2>
              <div className="buttons">
                {[
                  ["as_received", "As received"],
                  ["duplicated", "Deliver twice"],
                  ["reversed", "Deliver in reverse"],
                ].map(([value, text]) => (
                  <button key={value} aria-pressed={delivery === value} onClick={() => setDelivery(value)}>
                    {text}
                  </button>
                ))}
              </div>
              <div className="scroll">
                <table>
                  <thead>
                    <tr>
                      <th>#</th>
                      <th>Store</th>
                      <th>Message</th>
                      <th>Happened</th>
                      <th>Period ends</th>
                    </tr>
                  </thead>
                  <tbody>
                    {view.events.map((e, i) => (
                      <tr key={i}>
                        <td>{i + 1}</td>
                        <td>{STORE_NAMES[e.store]}</td>
                        <td>{e.kind.replace("_", " ")}</td>
                        <td>{e.occurredAt.slice(0, 10)}</td>
                        <td>{e.periodEnd}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
            <ProfileScreen customerId={view.id} entitlement={view.entitlement} />
          </div>
        </>
      )}
    </section>
  );
}

function Release() {
  const [rules, setRules] = useState<Rules>(CURRENT_RULES);
  const [result, setResult] = useState<ReleaseCheck | null>(null);
  const [error, setError] = useState("");
  const change = (patch: Partial<Rules>) => (setRules({ ...rules, ...patch }), setResult(null));

  const run = () => {
    const q = new URLSearchParams(Object.entries(rules).map(([k, v]) => [k, String(v)]));
    get<ReleaseCheck>(`/api/release-check?${q}`).then(
      (r) => (setResult(r), setError("")),
      () => setError("The check did not run. Try again."),
    );
  };

  return (
    <section>
      <p>Change a billing rule, then see who it would affect before it ships.</p>
      <label>
        Days of access during a card retry
        <select value={rules.graceDays} onChange={(e) => change({ graceDays: Number(e.target.value) })}>
          {[0, 3, 16, 30].map((d) => (
            <option key={d} value={d}>
              {d}
            </option>
          ))}
        </select>
      </label>
      <label className="check">
        <input type="checkbox" checked={rules.honorDeviceBundle} onChange={(e) => change({ honorDeviceBundle: e.target.checked })} />
        Count months that came with a tap card
      </label>
      <label className="check">
        <input type="checkbox" checked={rules.keepPaidTimeAfterCancel} onChange={(e) => change({ keepPaidTimeAfterCancel: e.target.checked })} />
        Canceled plans keep the time already paid for
      </label>
      <button className="primary" onClick={run}>
        Run release check
      </button>
      {error && <p role="alert">{error}</p>}
      {result && (
        <>
          <p className={`verdict ${result.verdict}`} data-testid="verdict">
            {result.verdict === "hold"
              ? `Hold the release: ${result.lose.length} of ${result.checked} customers would lose access they paid for.`
              : `Safe to release: none of ${result.checked} customers would lose access.`}
            {result.gain.length > 0 && ` ${result.gain.length} would gain access.`}
          </p>
          {result.lose.length + result.gain.length > 0 && (
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th>Customer</th>
                    <th>Today</th>
                    <th>After release</th>
                    <th>Why</th>
                  </tr>
                </thead>
                <tbody>
                  {[...result.lose, ...result.gain].map((c) => (
                    <tr key={c.customerId}>
                      <td>{c.customerId}</td>
                      <td>
                        <Badge plan={c.from} />
                      </td>
                      <td>
                        <Badge plan={c.to} />
                      </td>
                      <td>{c.why}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  );
}

function App() {
  const [tab, setTab] = useState<"customers" | "release">("customers");
  return (
    <main>
      <h1>They paid. Why is the app locked?</h1>
      <p>
        A digital profile sold with a tap card can be paid for in an app store, on the web, in the online shop or by an employer. One shared
        TypeScript rule gives the iPhone app, Android app, web dashboard and tapped profile the same answer. Sample data is invented; today
        is 15 June 2026.
      </p>
      <nav>
        <button aria-pressed={tab === "customers"} onClick={() => setTab("customers")}>
          Customer access
        </button>
        <button aria-pressed={tab === "release"} onClick={() => setTab("release")}>
          Release check
        </button>
      </nav>
      {tab === "customers" ? <Customers /> : <Release />}
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
