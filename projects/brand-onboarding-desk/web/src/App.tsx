import { useEffect, useState } from "react";
import { usd, type Action, type Judged, type Verdict } from "../../src/domain";

interface Overview {
  connected: { shopify: boolean; ads: boolean };
  drafts: { id: number; audience: number; message: string }[];
  activity: string[];
  store: { orders: number; salesCents: number; untagged: number };
  report: { campaigns: Judged[]; actions: Action[] } | null;
}

const VERDICTS: Record<Verdict, string> = {
  keep: "Earning",
  losing: "Losing money",
  "out-of-stock": "Out of stock",
  untracked: "Not tracked",
  waiting: "Waiting for orders",
  paused: "Paused",
};

export function App() {
  const [data, setData] = useState<Overview | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  const call = async (path: string, method: "GET" | "POST" = "POST") => {
    setBusy(path);
    setError("");
    try {
      const res = await fetch(path, { method });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error);
      setData(method === "GET" ? body : body.overview);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy("");
    }
  };

  useEffect(() => {
    void call("/api/overview", "GET");
  }, []);

  if (!data) return <main><p>{error || "Loading…"}</p></main>;
  const { connected, store, report } = data;
  const off = busy !== "";

  return (
    <main>
      <header>
        <div>
          <h1>Brand onboarding desk</h1>
          <p>Juniper Loft, a home goods brand on Shopify, just joined. Connect its store and ad accounts, then see which campaigns earn their spend and what to do this week.</p>
        </div>
        <button className="quiet" disabled={off} onClick={() => call("/api/reset")}>Start over</button>
      </header>
      {error && <p className="error" role="alert">{error}</p>}

      <section className="steps">
        <div className={connected.shopify ? "step done" : "step"}>
          <h2>1. Shopify store</h2>
          <p>{connected.shopify ? `Connected. ${store.orders} orders in the last 30 days, ${usd(store.salesCents)} in sales.` : "Orders, customers and landing pages."}</p>
          <button disabled={off} onClick={() => call("/api/connect/shopify")}>{connected.shopify ? "Sync Shopify again" : "Import Shopify orders"}</button>
        </div>
        <div className={connected.ads ? "step done" : "step"}>
          <h2>2. Ad accounts</h2>
          <p>{connected.ads ? "Connected. 30 days of spend from social and search ads." : "Daily spend from one social and one search ad platform."}</p>
          <button disabled={off} onClick={() => call("/api/connect/ads")}>{connected.ads ? "Sync ads again" : "Import ad spend"}</button>
        </div>
        <div className={report && !report.actions.length ? "step done" : "step"}>
          <h2>3. Act on it</h2>
          <p>{report ? `${report.actions.length} open action${report.actions.length === 1 ? "" : "s"}.` : "Your report appears when both are connected."}</p>
        </div>
      </section>

      {report && (
        <>
          <section>
            <h2>What to do this week</h2>
            {!report.actions.length && <p>Nothing open. Every running campaign is earning or waiting for orders.</p>}
            <ul className="actions">
              {report.actions.map((a) => (
                <li key={a.id}>
                  <div><strong>{a.title}</strong><span>{a.why}</span></div>
                  <button disabled={off} onClick={() => call(`/api/actions/${a.id}`)}>{a.button}</button>
                </li>
              ))}
            </ul>
            {data.drafts.map((d) => (
              <p className="draft" key={d.id}>Draft campaign, not sent: {d.audience} customers. “{d.message}”</p>
            ))}
          </section>

          <section>
            <h2>Campaign results, last 30 days</h2>
            <div className="scroll">
              <table>
                <thead>
                  <tr><th>Campaign</th><th>Spend</th><th>New customers</th><th>Cost per new customer</th><th>Profit on first order</th><th>Result</th></tr>
                </thead>
                <tbody>
                  {report.campaigns.map((c) => (
                    <tr key={c.id}>
                      <td>{c.name}<small>{c.platform} ads · {c.product}</small></td>
                      <td>{usd(c.spendCents)}</td>
                      <td>{c.newCustomers}</td>
                      <td>{c.costPerNew === null ? "–" : usd(c.costPerNew)}</td>
                      <td>{c.profitPerNew === null ? "–" : usd(c.profitPerNew)}</td>
                      <td><span className={`tag ${c.verdict}`}>{VERDICTS[c.verdict]}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="note">{store.untagged} of {store.orders} orders carry no campaign tag and are credited to no campaign. A customer counts for the campaign on their first order. Profit is that order minus product cost.</p>
          </section>
        </>
      )}

      {data.activity.length > 0 && (
        <section>
          <h2>What happened</h2>
          <ul className="log">{data.activity.map((t, i) => <li key={i}>{t}</li>)}</ul>
        </section>
      )}
      <footer>Invented brand and data. The Shopify and ad platforms are stand-ins inside this app, and nothing is sent or spent.</footer>
    </main>
  );
}
