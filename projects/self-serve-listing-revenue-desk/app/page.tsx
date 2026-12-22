"use client";

import { FormEvent, useEffect, useState } from "react";
import { JOBS, JOB_BY_ID, JobId, ONE_TIME_PRICE, PRODUCTS } from "@/lib/catalog";
import { MONTHS, TOWNS } from "@/lib/data";
import type { Snapshot } from "@/lib/store";

const usd = (n: number) => `$${n.toLocaleString("en-US")}`;
const cents = (n: number) => `${n < 0 ? "-" : ""}$${Math.abs(n).toFixed(2)}`;
const pct = (n: number | null) => (n === null ? "n/a" : `${Math.round(n * 100)}%`);
const TABS = ["Revenue by job", "Holdout proof", "Self-serve checkout"] as const;

export default function Page() {
  const [data, setData] = useState<Snapshot | null>(null);
  const [tab, setTab] = useState<(typeof TABS)[number]>(TABS[0]);
  const [job, setJob] = useState<JobId>("announce");
  const [segment, setSegment] = useState<JobId | "all">("all");

  useEffect(() => {
    fetch("/api/state").then((r) => r.json()).then(setData);
  }, []);

  if (!data) return <main>Loading...</main>;
  const all = data.readouts.all;

  return (
    <main>
      <h1>Self-serve SMB revenue, by the job the buyer hired it for</h1>
      <p className="muted">
        Promoted events ({usd(PRODUCTS["promoted-event"].monthly)}/month) and featured business listings ({usd(PRODUCTS["featured-listing"].monthly)}/month). Which
        jobs keep paying, which cancel, and how much new revenue a product change can actually prove. All data is invented.
      </p>
      <div className="tiles">
        <div className="tile">Monthly recurring revenue<b data-testid="mrr">{usd(data.totals.mrr)}</b></div>
        <div className="tile">Paying subscriptions<b>{data.totals.active}</b></div>
        <div className="tile">Still paying in month 2<b>{pct(data.totals.month2)}</b></div>
        <div className="tile">Cancelled this month<b>{pct(data.totals.churn)}</b></div>
        <div className="tile">Revenue proven by holdout<b>{usd(all.provenRevenue)}</b></div>
      </div>
      <nav>
        {TABS.map((t) => (
          <button key={t} className={t === tab ? "on" : ""} onClick={() => setTab(t)}>{t}</button>
        ))}
        <button onClick={() => fetch("/api/reset", { method: "POST" }).then((r) => r.json()).then(setData)}>Reset sample data</button>
      </nav>
      {tab === "Revenue by job" && <Jobs data={data} job={job} onJob={setJob} />}
      {tab === "Holdout proof" && <Proof data={data} segment={segment} onSegment={setSegment} />}
      {tab === "Self-serve checkout" && <Checkout onData={setData} />}
    </main>
  );
}

function Jobs({ data, job, onJob }: { data: Snapshot; job: JobId; onJob: (j: JobId) => void }) {
  const j = JOB_BY_ID[job];
  const peak = Math.max(...data.series.map((s) => s.mrr));
  return (
    <>
      <section>
        <h2>Which jobs renew</h2>
        <div className="scroll">
          <table>
            <thead>
              <tr><th>Job to be done</th><th>Paying</th><th>MRR</th><th>One-time (Dec)</th><th>Month 2</th><th>Month 4</th></tr>
            </thead>
            <tbody>
              {data.jobs.map((r) => (
                <tr key={r.job} className={r.job === job ? "sel" : ""}>
                  <td><button className="link" onClick={() => onJob(r.job)}>{JOB_BY_ID[r.job].short}</button></td>
                  <td>{r.active}</td>
                  <td>{usd(r.mrr)}</td>
                  <td>{usd(r.oneTime)}</td>
                  <td className={(r.month2 ?? 1) < 0.6 ? "bad" : ""}>{pct(r.month2)}</td>
                  <td className={(r.month4 ?? 1) < 0.3 ? "bad" : ""}>{pct(r.month4)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <h3>Monthly recurring revenue</h3>
        <div className="bars">
          {data.series.map((s) => (
            <div key={s.month}><i style={{ height: Math.round((s.mrr / peak) * 80) }} />{s.month}<br />{usd(s.mrr)}</div>
          ))}
        </div>
      </section>
      <section>
        <h2>{j.short}</h2>
        <p>{j.statement}</p>
        <p className={j.recurringNeed ? "good" : "bad"}>{j.recurringNeed ? "The need comes back: a subscription fits." : "The need happens once: a subscription gets cancelled."}</p>
        <div className="forces">
          <div><strong>Push</strong><br />{j.push}</div>
          <div><strong>Pull</strong><br />{j.pull}</div>
          <div><strong>Habit</strong><br />{j.habit}</div>
          <div><strong>Anxiety</strong><br />{j.anxiety}</div>
        </div>
        <blockquote>&ldquo;{j.quote}&rdquo; <span className="muted">(invented interview)</span></blockquote>
        <h3>Next bet</h3>
        <p><strong>{j.bet.change}.</strong> Owner: {j.bet.owner}. Measure: {j.bet.measure}. Stop if: {j.bet.stopIf}.</p>
        <h3>Latest orders and cancellations</h3>
        <div className="scroll">
          <table>
            <thead><tr><th>Order</th><th>Business</th><th>Town</th><th>Plan</th><th>Started</th><th>Status</th></tr></thead>
            <tbody>
              {data.recent[job].map((s) => (
                <tr key={s.id}>
                  <td>{s.id}</td><td>{s.business}</td><td>{s.town}</td><td>{s.plan}</td><td>{MONTHS[s.start]}</td>
                  <td>{s.plan === "one-time" ? "Paid once" : s.end === null ? "Active" : `Cancelled ${MONTHS[s.end]}`}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

function Proof({ data, segment, onSegment }: { data: Snapshot; segment: JobId | "all"; onSegment: (s: JobId | "all") => void }) {
  const r = data.readouts[segment];
  return (
    <section>
      <h2>Ask the job first: did it earn money?</h2>
      <p>
        Half of checkout visitors were asked what job they needed done, and one-off jobs were offered {usd(ONE_TIME_PRICE)} once instead of a subscription. The other half saw the
        old checkout. Only the gap between the halves is credited to the change.
      </p>
      <label className="form">
        Segment
        <select value={segment} onChange={(e) => onSegment(e.target.value as JobId | "all")}>
          <option value="all">All visitors</option>
          {JOBS.map((j) => <option key={j.id} value={j.id}>{j.short}</option>)}
        </select>
      </label>
      <div className="scroll">
        <table>
          <thead><tr><th>Checkout</th><th>Visitors</th><th>Bought</th><th>90-day revenue per visitor</th></tr></thead>
          <tbody>
            <tr><td>Old checkout (holdout)</td><td>{r.control.n}</td><td>{(r.control.conversion * 100).toFixed(1)}%</td><td>{cents(r.control.perVisitor)}</td></tr>
            <tr><td>Job asked first</td><td>{r.variant.n}</td><td>{(r.variant.conversion * 100).toFixed(1)}%</td><td>{cents(r.variant.perVisitor)}</td></tr>
          </tbody>
        </table>
      </div>
      <p className={`verdict ${r.verdict === "Ship it" ? "good" : r.verdict === "Stop" ? "bad" : ""}`} data-testid="verdict">{r.verdict}</p>
      <p>Lift {cents(r.lift)} per visitor. 95% interval {cents(r.low)} to {cents(r.high)}. Revenue credited to the change: {usd(r.provenRevenue)}.</p>
      <p className="muted">A change is credited only when the whole interval is above zero. A small segment can look good and still not be proven.</p>
    </section>
  );
}

function Checkout({ onData }: { onData: (d: Snapshot) => void }) {
  const [business, setBusiness] = useState("Juniper Street Bakery");
  const [town, setTown] = useState(TOWNS[0]);
  const [job, setJob] = useState<JobId>("fill-a-date");
  const [plan, setPlan] = useState<"monthly" | "one-time">("monthly");
  const [message, setMessage] = useState("");
  const j = JOB_BY_ID[job];
  const product = PRODUCTS[j.product];
  const chosen = j.recurringNeed ? "monthly" : plan;

  async function buy(e: FormEvent) {
    e.preventDefault();
    const res = await fetch("/api/order", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ business, town, job, plan: chosen }) });
    const out = await res.json();
    if (!res.ok) return setMessage(out.error);
    onData(out.snapshot);
    setMessage(`Order ${out.sub.id} placed: ${out.sub.business}, ${product.name}, ${chosen === "monthly" ? `${usd(product.monthly)} a month` : `${usd(ONE_TIME_PRICE)} once`}.`);
  }

  return (
    <section>
      <h2>Buy in under a minute, no sales call</h2>
      <form className="form" onSubmit={buy}>
        <label>
          What do you need done?
          <select value={job} onChange={(e) => { const next = e.target.value as JobId; setJob(next); setPlan(JOB_BY_ID[next].recurringNeed ? "monthly" : "one-time"); setMessage(""); }}>
            {JOBS.map((x) => <option key={x.id} value={x.id}>{x.short}</option>)}
          </select>
        </label>
        <label>Business name<input value={business} maxLength={60} onChange={(e) => setBusiness(e.target.value)} /></label>
        <label>
          Town
          <select value={town} onChange={(e) => setTown(e.target.value)}>{TOWNS.map((t) => <option key={t}>{t}</option>)}</select>
        </label>
        <label>
          Plan
          <select value={chosen} onChange={(e) => setPlan(e.target.value as "monthly" | "one-time")}>
            {!j.recurringNeed && <option value="one-time">{usd(ONE_TIME_PRICE)} once</option>}
            <option value="monthly">{usd(product.monthly)} a month, cancel any time</option>
          </select>
        </label>
        <p>Recommended: <strong>{product.name}</strong></p>
        <button className="primary" type="submit">Place test order</button>
        <p className="muted">Test checkout. No card is asked for and nothing is charged.</p>
      </form>
      <p role="status" className="good">{message}</p>
    </section>
  );
}
