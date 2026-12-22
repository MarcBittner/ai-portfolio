import { useEffect, useState } from "react";
import type { Account } from "../src/data";
import { type Action, money, openBlocker, type productSignals, type scorecard, type structureDeal } from "../src/rules";

type Score = ReturnType<typeof scorecard>;
type Portfolio = { accounts: Score[]; signals: ReturnType<typeof productSignals> };
type Detail = { account: Account; score: Score; actions: Action[]; forecast: number[]; suggested: number };
type Deal = ReturnType<typeof structureDeal>;
type Brief = { text: string; source: string; checked: string };

const call = async <T,>(path: string, body: unknown): Promise<T> => {
  const res = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error ?? res.statusText);
  return res.json();
};
const pct = (n: number) => `${Math.round(n * 100)}%`;
const tone = (h: string) => (h === "At risk" || h === "Over-committed" ? "bad" : h === "Watch" || h === "Under-committed" ? "warn" : "good");

export function App() {
  const [cleared, setCleared] = useState<string[]>([]);
  const [portfolio, setPortfolio] = useState<Portfolio>();
  const [id, setId] = useState("harbor");
  const [detail, setDetail] = useState<Detail>();
  const [resets, setResets] = useState(0);
  const [error, setError] = useState("");

  useEffect(() => {
    call<Portfolio>("/api/portfolio", { cleared }).then(setPortfolio).catch((e) => setError(e.message));
  }, [cleared]);
  useEffect(() => {
    call<Detail>(`/api/accounts/${id}`, { cleared }).then(setDetail).catch((e) => setError(e.message));
  }, [id, cleared]);

  if (error) return <main><p role="alert">Could not load: {error}</p></main>;
  if (!portfolio) return <main><p>Loading the portfolio…</p></main>;

  const total = portfolio.accounts.reduce((s, a) => s + a.runRate, 0);
  const blocked = portfolio.accounts.reduce((s, a) => s + a.blocked, 0);

  return (
    <main>
      <header>
        <h1>Major account adoption desk</h1>
        <p>Developer platform go-to-market for your largest accounts: who is at risk, what is blocking workloads, and what commit to sign. Accounts and figures are invented.</p>
        <button onClick={() => { setCleared([]); setId("harbor"); setResets((n) => n + 1); }}>Reset</button>
      </header>

      <section className="tiles">
        <div><b>{money(total)}</b><span>yearly run rate</span></div>
        <div><b>{money(blocked)}</b><span>yearly potential blocked</span></div>
        <div><b>{portfolio.accounts.filter((a) => a.health === "At risk").length}</b><span>accounts at risk</span></div>
      </section>

      <section>
        <h2>Portfolio scorecard</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Account</th><th>Health</th><th>Run rate</th><th>3-month growth</th><th>Commit pace</th><th>Blocked</th><th>First next action</th></tr></thead>
            <tbody>
              {portfolio.accounts.map((a) => (
                <tr key={a.id} className={a.id === id ? "on" : ""}>
                  <td><button className="link" onClick={() => setId(a.id)}>{a.name}</button><small>{a.sector}, {a.engineers.toLocaleString("en-US")} engineers</small></td>
                  <td><span className={`tag ${tone(a.health)}`}>{a.health}</span></td>
                  <td>{money(a.runRate)}</td>
                  <td>{a.growth >= 0 ? "+" : ""}{pct(a.growth)}</td>
                  <td>{pct(a.attainment)}</td>
                  <td>{money(a.blocked)}</td>
                  <td className="wide">{a.next}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {detail && detail.account.id === id && (
        <AccountPlan key={`${id}-${resets}`} d={detail} cleared={cleared} clear={(b) => setCleared((c) => [...c, b])} />
      )}

      <section>
        <h2>Signals for Product</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Ask</th><th>Product</th><th>Account</th><th>Yearly spend waiting</th><th>Evidence</th></tr></thead>
            <tbody>
              {portfolio.signals.map((s) => (
                <tr key={s.account + s.product}>
                  <td className="wide">{s.ask}</td><td>{s.product}</td><td>{s.account}</td><td>{money(s.waiting)}</td>
                  <td className="wide">{s.evidence} ({s.daysOpen} days)</td>
                </tr>
              ))}
              {!portfolio.signals.length && <tr><td colSpan={5}>No open asks.</td></tr>}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );
}

function AccountPlan({ d, cleared, clear }: { d: Detail; cleared: string[]; clear: (id: string) => void }) {
  const a = d.account;
  const [years, setYears] = useState(3);
  const [commit, setCommit] = useState(a.annualCommit);
  const [discount, setDiscount] = useState(15);
  const [ramp, setRamp] = useState(true);
  const [deal, setDeal] = useState<Deal>();
  const [dealError, setDealError] = useState("");
  const [brief, setBrief] = useState<Brief | "busy">();

  useEffect(() => {
    call<Deal>(`/api/accounts/${a.id}/deal`, { years, annualCommit: commit, discount, ramp, cleared })
      .then((r) => { setDeal(r); setDealError(""); })
      .catch((e) => { setDeal(undefined); setDealError(e.message); });
  }, [a.id, years, commit, discount, ramp, cleared]);
  useEffect(() => setBrief(undefined), [cleared]);

  return (
    <>
      <section>
        <h2>{a.name}: multi-year account plan</h2>
        <p className="who">Sponsor: {a.sponsor}. Account executive: {a.ae}. Solutions architect: {a.architect}.</p>
        <div className="scroll">
          <table>
            <thead><tr><th>Target workload</th><th>Product</th><th>Stage</th><th>Competes with</th><th>Yearly at scale</th><th>Blocker</th></tr></thead>
            <tbody>
              {a.workloads.map((w) => {
                const b = openBlocker(w, cleared);
                return (
                  <tr key={w.name}>
                    <td>{w.name}</td><td>{w.product}</td><td>{w.stage}</td><td>{w.incumbent}</td><td>{money(w.monthlyAtScale * 12)}</td>
                    <td className="wide">
                      {b ? <>
                        <span className="tag warn">{b.kind}</span> {b.note}. Owner {b.owner}, {b.daysOpen} days.{" "}
                        <button onClick={() => clear(b.id)}>Mark cleared</button>
                      </> : w.blocker ? "Cleared" : "None"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <h3>Next best actions from usage and blockers</h3>
        <ol>
          {d.actions.map((x) => (
            <li key={x.text}><span className={`tag ${x.kind === "Risk" ? "bad" : x.kind === "Expand" ? "good" : "warn"}`}>{x.kind}</span> {x.text} <small>{x.owner}, {money(x.value)} a year</small></li>
          ))}
        </ol>
      </section>

      <section>
        <h2>Structure the commit</h2>
        <div className="form">
          <label>Term
            <select value={years} onChange={(e) => setYears(+e.target.value)}>
              {[1, 2, 3].map((y) => <option key={y} value={y}>{y} year{y > 1 ? "s" : ""}</option>)}
            </select>
          </label>
          <label>Average yearly commit ($)
            <input type="number" min={0} step={50000} value={commit} onChange={(e) => setCommit(+e.target.value)} />
          </label>
          <label>Discount: {discount}%
            <input type="range" min={0} max={40} value={discount} onChange={(e) => setDiscount(+e.target.value)} />
          </label>
          <label className="check"><input type="checkbox" checked={ramp} onChange={(e) => setRamp(e.target.checked)} /> Ramp the commit</label>
          <button onClick={() => { setYears(3); setDiscount(15); setRamp(true); setCommit(d.suggested); }}>Use suggested commit</button>
        </div>
        {dealError && <p role="alert">{dealError}</p>}
        {deal && <>
          <p><span className={`tag ${tone(deal.fit)}`}>{deal.fit}</span> Forecast {money(deal.totalNet)} after discount against {money(deal.totalCommit)} committed{deal.shortfall > 0 ? `, ${money(deal.shortfall)} short` : ""}.</p>
          <div className="scroll">
            <table>
              <thead><tr><th>Year</th><th>Forecast at list</th><th>After discount</th><th>Commit</th><th>Over or short</th></tr></thead>
              <tbody>
                {deal.rows.map((r) => (
                  <tr key={r.year}><td>{r.year}</td><td>{money(r.list)}</td><td>{money(r.net)}</td><td>{money(r.commit)}</td>
                    <td className={r.gap < 0 ? "neg" : ""}>{money(r.gap)}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
          <p>Approvals needed: {deal.approvals.length ? deal.approvals.map((x) => `${x.who} (${x.why})`).join("; ") : "none"}.</p>
        </>}
      </section>

      <section>
        <h2>Executive business review</h2>
        <button disabled={brief === "busy"} onClick={() => {
          setBrief("busy");
          call<Brief>(`/api/accounts/${a.id}/brief`, { cleared }).then(setBrief).catch(() => setBrief(undefined));
        }}>{brief === "busy" ? "Drafting…" : "Draft opening with AI"}</button>
        {brief && brief !== "busy" && <div className="brief"><p>{brief.text}</p><small>Source: {brief.source}. {brief.checked}.</small></div>}
      </section>
    </>
  );
}
