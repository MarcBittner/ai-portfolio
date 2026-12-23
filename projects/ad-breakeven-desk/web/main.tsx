import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import type { Offer } from "../src/offer.ts";
import type { Problem } from "../src/check.ts";
import type { Result, Verdict } from "../src/test.ts";
import type { Ad, Angle } from "../src/write.ts";

interface Econ { orderValue: number; front: number; upsell: number; breakevenCpa: number }
interface Start { product: { name: string }; facts: string[]; offer: Offer; economics: Econ; angles: Record<Angle, string>; ads: Ad[] }

async function call<T>(path: string, payload?: unknown): Promise<T> {
  const res = await fetch(path, payload ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(payload) } : undefined);
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error ?? `Request failed (${res.status}).`);
  return res.json();
}

const FIELDS: [keyof Offer, string, number][] = [
  ["price", "Price ($)", 1], ["cogs", "Product cost ($)", 1], ["shipping", "Shipping ($)", 1],
  ["upsellPrice", "Upsell price ($)", 1], ["upsellTake", "Upsell take rate (%)", 100],
];

const money = (n: number) => `${n < 0 ? "-" : ""}$${Math.abs(n).toLocaleString("en-US", { minimumFractionDigits: Number.isInteger(n) ? 0 : 2, maximumFractionDigits: 2 })}`;

function App() {
  const [start, setStart] = useState<Start>();
  const [offer, setOffer] = useState<Offer>();
  const [econ, setEcon] = useState<Econ>();
  const [ads, setAds] = useState<Ad[]>([]);
  const [results, setResults] = useState<Result[]>([]);
  const [verdicts, setVerdicts] = useState<Record<string, Verdict>>({});
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [own, setOwn] = useState({ headline: "Cures insomnia in 7 days", text: "Doctor approved. 70% off today." });
  const [ownProblems, setOwnProblems] = useState<Problem[]>();

  async function act(fn: () => Promise<void>) {
    setBusy(true);
    try { await fn(); } catch (e) { setNote((e as Error).message); }
    setBusy(false);
  }

  const reset = () => act(async () => {
    const s = await call<Start>("/api/start");
    setStart(s); setOffer(s.offer); setEcon(s.economics); setAds(s.ads); setResults([]); setVerdicts({}); setOwnProblems(undefined);
    setNote(`${s.ads.filter((a) => a.problems.length).length} drafts are blocked and will not spend.`);
  });
  useEffect(() => { reset(); }, []);

  if (!start || !offer || !econ) return <main><p>{note || "Loading…"}</p></main>;

  const change = (key: keyof Offer, value: number) => {
    const next = { ...offer, [key]: value };
    setOffer(next);
    act(async () => {
      const out = await call<{ economics: Econ; verdicts: Record<string, Verdict> }>("/api/score", { offer: next, results });
      setEcon(out.economics); setVerdicts(out.verdicts);
    });
  };

  const run = (days: number) => act(async () => {
    let r = results;
    let out!: { results: Result[]; verdicts: Record<string, Verdict> };
    for (let i = 0; i < days; i++) {
      out = await call("/api/day", { offer, ads, results: r });
      r = out.results;
    }
    setResults(r); setVerdicts(out.verdicts);
    const count = (c: string) => Object.values(out.verdicts).filter((v) => v.call === c).length;
    setNote(`Ran ${days} day${days > 1 ? "s" : ""}. Scale ${count("Scale")}, stop ${count("Stop")}, keep testing ${count("Keep testing")}.`);
  });

  const repairAll = () => act(async () => {
    const out = await call<{ ads: Ad[] }>("/api/repair", { ads });
    setAds(out.ads);
    setNote("Blocked drafts were rewritten from the product sheet and checked again.");
  });

  const next = () => act(async () => {
    const out = await call<{ ads: Ad[]; added: number }>("/api/next", { offer, ads, results });
    setAds(out.ads);
    setNote(out.added ? `New ads written from the winning angles: ${out.added}. Run more days to test them.` : "Nothing new to write: no winner yet, or its lines are already on test.");
  });

  const byId = new Map(results.map((r) => [r.id, r]));
  const blocked = ads.filter((a) => a.problems.length).length;
  const spend = results.reduce((s, r) => s + r.spend, 0);
  const profit = Object.values(verdicts).reduce((s, v) => s + v.profit, 0);

  return (
    <main>
      <h1>Ad breakeven desk</h1>
      <p>Which of today's ads make money after the product, shipping and card fees, and which should stop spending?</p>
      <p className="muted">{start.product.name} is an invented product. Ad results come from a simulator, not a live ad account.</p>

      <section>
        <h2>Offer</h2>
        <div className="row">
          {FIELDS.map(([key, label, scale]) => (
            <label key={key}>{label}
              <input type="number" min={0} value={Math.round(offer[key] * scale * 100) / 100}
                onChange={(e) => change(key, Number(e.target.value) / scale)} />
            </label>
          ))}
        </div>
        <p>Breakeven cost per order: <span className="big" data-testid="breakeven">{money(econ.breakevenCpa)}</span></p>
        <p className="muted">{money(econ.front)} margin on the first tub plus {money(econ.upsell)} expected from the upsell. Average order {money(econ.orderValue)}.</p>
      </section>

      <section>
        <h2>Ads on test</h2>
        <div className="row">
          <button onClick={() => run(1)} disabled={busy}>Run 1 day</button>
          <button onClick={() => run(5)} disabled={busy}>Run 5 days</button>
          <button className="plain" onClick={repairAll} disabled={busy || !blocked}>Rewrite blocked drafts</button>
          <button className="plain" onClick={next} disabled={busy || !results.length}>Write next batch from winners</button>
          <button className="plain" onClick={reset} disabled={busy}>Reset</button>
        </div>
        <p role="status">{note}</p>
        <p>Spent <b>{money(spend)}</b>. Profit after ad cost <b data-testid="profit">{money(profit)}</b>.</p>
        <div className="scroll">
          <table>
            <thead><tr><th>Ad</th><th>Copy</th><th>Spend</th><th>Orders</th><th>Cost per order</th><th>Profit</th><th>Call</th></tr></thead>
            <tbody>
              {ads.map((a) => {
                const r = byId.get(a.id);
                const v = verdicts[a.id];
                return (
                  <tr key={a.id}>
                    <td>{a.id}<div className="muted">{start.angles[a.angle]}<br />batch {a.batch}</div></td>
                    <td className="copy">
                      <b>{a.headline}</b><div>{a.text}</div>
                      {a.repaired && <div className="muted">Rewritten after the check.</div>}
                      {a.problems.map((p, i) => <div className="bad" key={i}>{p.rule}: "{p.found}". {p.why}</div>)}
                    </td>
                    <td>{r ? money(r.spend) : "-"}</td>
                    <td>{r ? r.orders : "-"}</td>
                    <td>{v?.cpa != null ? money(v.cpa) : "-"}{v && <div className="muted">range {money(v.low)} to {v.high == null ? "no limit" : money(v.high)}</div>}</td>
                    <td>{v ? money(v.profit) : "-"}</td>
                    <td>
                      {a.problems.length ? <span className="tag Blocked">Blocked</span>
                        : v ? <><span className={`tag ${v.call.split(" ")[0]}`}>{v.call}</span><div className="muted">{v.why}</div></>
                        : <span className="tag">Ready</span>}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2>Check your own line</h2>
        <div className="row">
          <label className="wide">Headline<input value={own.headline} onChange={(e) => setOwn({ ...own, headline: e.target.value })} /></label>
          <label className="wide">Ad text<input value={own.text} onChange={(e) => setOwn({ ...own, text: e.target.value })} /></label>
          <button disabled={busy} onClick={() => act(async () => setOwnProblems((await call<{ problems: Problem[] }>("/api/check", own)).problems))}>Check line</button>
        </div>
        {ownProblems && (ownProblems.length
          ? <ul>{ownProblems.map((p, i) => <li className="bad" key={i}>{p.rule}: "{p.found}". {p.why}</li>)}</ul>
          : <p><span className="tag Scale">Passes the check</span></p>)}
        <p className="muted">Product sheet: {start.facts.join(" · ")}</p>
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
