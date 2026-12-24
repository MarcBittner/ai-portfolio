import { useEffect, useState } from "react";
import type { Proposal, Task, TeamId, Txn, View } from "../src/types";

const ACCOUNT: Record<string, string> = { "1400": "Prepaid expenses", "2100": "Accrued liabilities", "6100": "Cloud hosting", "6200": "Software", "6300": "Professional services", "6400": "Facilities", "6500": "Marketing", "6600": "Freight" };
const SOURCE: Record<Txn["source"], string> = { "ledger-a": "ERP export", "ledger-b": "Second ledger", card: "Card feed" };
const usd = (c: number) => (c < 0 ? "-$" : "$") + (Math.abs(c) / 100).toLocaleString("en-US", { minimumFractionDigits: c % 100 ? 2 : 0, maximumFractionDigits: 2 });
const month = (p: string) => (p === "2026-11" ? "November" : "December");
const STATUS = { waiting: "Needs you", posted: "Posted", skipped: "Not accrued", clear: "Nothing to do" };
const TABS = ["Close", "Source records", "Team process", "Journal and FP&A", "Activity"] as const;

export function App() {
  const [team, setTeam] = useState<TeamId>("harbor");
  const [view, setView] = useState<View>();
  const [tab, setTab] = useState<(typeof TABS)[number]>("Close");
  const [open, setOpen] = useState<string>("");
  const [error, setError] = useState("");

  async function call(path: string, body?: object) {
    setError("");
    try {
      const res = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ team, ...body }) } : undefined);
      const data = await res.json();
      if (!res.ok) { setError(data.error ?? "That did not work."); return undefined; }
      return data;
    } catch {
      setError("The server did not answer. Try again.");
      return undefined;
    }
  }
  const act = async (path: string, body: object = {}) => {
    const data = await call(path, body);
    if (data) setView(data as View);
  };

  useEffect(() => { setOpen(""); void call(`/api/view?team=${team}`).then((d) => d && setView(d as View)); }, [team]);

  if (!view) return <main><p>{error || "Loading the books..."}</p></main>;
  const waiting = view.tasks.filter((t) => t.status === "waiting");
  const posted = view.tasks.filter((t) => t.status === "posted");

  return (
    <main>
      <header>
        <div>
          <h1>Month-end accrual agent</h1>
          <p>It reads both ledgers and the card feed, books the expense it can prove, and asks you about the rest.</p>
        </div>
        <div className="controls">
          <label>Team
            <select value={team} onChange={(e) => setTeam(e.target.value as TeamId)}>
              <option value="harbor">Harbor Robotics</option>
              <option value="cedar">Cedar Freight</option>
            </select>
          </label>
          <button className="quiet" onClick={() => void act("/api/reset")}>Start over</button>
        </div>
      </header>
      <p className="blurb">{view.teamBlurb} All companies and figures are invented.</p>

      <section className="summary">
        <div><strong>{month(view.period)} 2026</strong><span>close period</span></div>
        <div><strong>{view.txns.length}</strong><span>source records</span></div>
        <div><strong>{view.ran ? posted.length : "-"}</strong><span>posted</span></div>
        <div className={waiting.length ? "alert" : ""}><strong>{view.ran ? waiting.length : "-"}</strong><span>waiting for you</span></div>
        <div className="actions">
          {!view.ran && <button onClick={() => void act("/api/run")}>Run {month(view.period)} close</button>}
          {view.ran && view.period === "2026-11" && <button disabled={waiting.length > 0} onClick={() => { setOpen(""); setTab("Close"); void act("/api/next-month"); }}>Close November, open December</button>}
          {view.ran && view.period === "2026-12" && <span>{waiting.length ? "December has open questions" : "December is ready for review"}</span>}
        </div>
      </section>

      <nav>{TABS.map((t) => <button key={t} className={t === tab ? "on" : ""} onClick={() => setTab(t)}>{t}</button>)}</nav>
      {error && <p className="error" role="alert">{error}</p>}

      {tab === "Close" && (
        <section>
          {!view.ran && <p className="empty">Press <b>Run {month(view.period)} close</b>. The agent checks every vendor against the books, the contracts and six months of history.</p>}
          {view.tasks.map((t) => <TaskCard key={view.period + t.id} task={t} open={open === t.id || (!open && t === waiting[0])} onOpen={() => setOpen(open === t.id ? "-" : t.id)} act={act} />)}
        </section>
      )}
      {tab === "Source records" && <Records view={view} />}
      {tab === "Team process" && <Process view={view} act={act} call={call} />}
      {tab === "Journal and FP&A" && <Journal key={view.team + view.period + view.entries.map((e) => e.id + e.lines[0].debitCents).join()} view={view} call={call} />}
      {tab === "Activity" && <section><h2>Who did what</h2>{view.log.length ? <ol>{view.log.map((l, i) => <li key={view.log.length - i}>{l}</li>)}</ol> : <p>Nothing yet.</p>}</section>}
    </main>
  );
}

type Act = (path: string, body?: object) => Promise<void>;
type Call = (path: string, body?: object) => Promise<any>;

function TaskCard({ task, open, onOpen, act }: { task: Task; open: boolean; onOpen: () => void; act: Act }) {
  const [remember, setRemember] = useState(true);
  const [amount, setAmount] = useState("");
  const send = (optionId: string) => void act("/api/answer", { taskId: task.id, optionId, amount, remember });
  return (
    <article className={`task ${task.status}`}>
      <button className="head" onClick={onOpen} aria-expanded={open}>
        <span className="chip">{STATUS[task.status]}</span>
        <span className="title">{task.title}</span>
        <span className="outcome">{task.outcome}</span>
      </button>
      {open && (
        <div className="body">
          {task.usedRule && <p className="rule">Followed your team's rule: {task.usedRule}</p>}
          <ul className="checks">{task.checks.map((c) => <li key={c.label} className={c.ok ? "ok" : "no"}><b>{c.ok ? "Yes" : "No"}</b> {c.label}<small>{c.detail}</small></li>)}</ul>
          {task.evidence.length > 0 && <Rows rows={task.evidence} />}
          {task.question && (
            <div className="ask">
              <p>{task.question}</p>
              <div className="choices">{task.options?.map((o) => <button key={o.id} onClick={() => send(o.id)}>{o.label}</button>)}</div>
              {task.allowAmount && (
                <div className="choices">
                  <input inputMode="decimal" placeholder="Another amount" aria-label="Another amount in dollars" value={amount} onChange={(e) => setAmount(e.target.value)} />
                  <button className="quiet" onClick={() => send("amount")}>Accrue this amount</button>
                </div>
              )}
              <label className="remember"><input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} /> Remember this for next month</label>
            </div>
          )}
          {task.answered && task.status !== "waiting" && <button className="quiet" onClick={() => void act("/api/reopen", { taskId: task.id })}>Reopen this answer</button>}
        </div>
      )}
    </article>
  );
}

function Rows({ rows, vendor }: { rows: (Txn & { vendor?: string | null })[]; vendor?: boolean }) {
  return (
    <div className="scroll">
      <table>
        <thead><tr><th>Source</th><th>Name as written</th>{vendor && <th>Read as</th>}<th>Date</th><th>For</th><th>Account</th><th>Memo</th><th>Number</th><th className="num">Amount</th></tr></thead>
        <tbody>{rows.map((r) => (
          <tr key={r.id}><td>{SOURCE[r.source]}</td><td>{r.rawName}</td>{vendor && <td className={r.vendor ? "" : "bad"}>{r.vendor ?? "Not recognised"}</td>}<td>{r.date}</td><td>{r.service}</td><td>{r.account} {ACCOUNT[r.account]}</td><td>{r.memo}</td><td>{r.doc}</td><td className="num">{usd(r.cents)}</td></tr>
        ))}</tbody>
      </table>
    </div>
  );
}

function Records({ view }: { view: View }) {
  return (
    <section>
      <h2>{month(view.period)} records from three places</h2>
      <p>The two ledgers write dates, amounts, accounts and vendor names differently. They are read into one shape before anything is decided.</p>
      <Rows rows={view.txns} vendor />
    </section>
  );
}

function Process({ view, act, call }: { view: View; act: Act; call: Call }) {
  const [text, setText] = useState("");
  const [proposal, setProposal] = useState<Proposal>();
  const [busy, setBusy] = useState(false);
  useEffect(() => setProposal(undefined), [view.team]);
  const name = (id: string) => view.vendors.find((v) => v.id === id)?.name ?? id;
  return (
    <section>
      <h2>How {view.teamName} closes</h2>
      <dl>
        <div><dt>Posts on its own up to</dt><dd>{usd(view.policy.limitCents)}</dd></div>
        <div><dt>A cost is steady within</dt><dd>{view.policy.tolerancePct}%</dd></div>
        <div><dt>Annual bills</dt><dd>{view.policy.annualAsPrepaid ? "Spread over 12 months" : "Expensed when billed"}</dd></div>
        <div><dt>Always ask about</dt><dd>{view.policy.alwaysAsk.map(name).join(", ") || "No one"}</dd></div>
      </dl>
      {view.policy.alwaysAsk.length > 0 && <button className="quiet" onClick={() => void act("/api/policy", { changes: { alwaysAsk: [] }, replaceList: true })}>Clear the always-ask list</button>}

      <h3>Change it in your own words</h3>
      <form onSubmit={async (e) => { e.preventDefault(); setBusy(true); setProposal(await call("/api/propose", { text })); setBusy(false); }}>
        <input className="wide" maxLength={200} value={text} onChange={(e) => setText(e.target.value)} placeholder="Ask me about anything over $500" aria-label="Instruction" />
        <button disabled={busy}>{busy ? "Reading..." : "Read it"}</button>
      </form>
      {proposal && (
        <div className="proposal">
          {proposal.summary.length ? <ul>{proposal.summary.map((s) => <li key={s}>{s}</li>)}</ul> : <p>Nothing in that sentence maps to a setting. Try an amount, a percentage, a vendor name or "annual bills".</p>}
          <small>Read by: {proposal.by}</small>
          {proposal.summary.length > 0 && <button onClick={() => { void act("/api/policy", { changes: proposal.changes }); setProposal(undefined); setText(""); }}>Apply</button>}
        </div>
      )}

      <h3>Rules learned from your answers</h3>
      {view.rules.length ? (
        <ul className="rules">{view.rules.map((r) => <li key={r.id}><span>{r.text} <small>from {month(r.from)}</small></span><button className="quiet" onClick={() => void act("/api/forget", { ruleId: r.id })}>Forget</button></li>)}</ul>
      ) : <p>None yet. Answer a question with "Remember this" ticked.</p>}
    </section>
  );
}

function Journal({ view, call }: { view: View; call: Call }) {
  const [note, setNote] = useState<string>();
  const [busy, setBusy] = useState(false);
  const total = (side: "debitCents" | "creditCents") => view.entries.reduce((n, e) => n + e.lines.reduce((m, l) => m + l[side], 0), 0);
  if (!view.ran) return <section><p className="empty">Run the close to see entries.</p></section>;
  return (
    <section>
      <h2>{month(view.period)} journal entries</h2>
      <p>Debits {usd(total("debitCents"))}, credits {usd(total("creditCents"))}. <a href={`/api/journal-export?team=${view.team}`}>Download as CSV</a></p>
      <div className="scroll">
        <table>
          <thead><tr><th>Entry</th><th>Account</th><th className="num">Debit</th><th className="num">Credit</th><th>Posted by</th></tr></thead>
          <tbody>{view.entries.flatMap((e) => e.lines.map((l, i) => (
            <tr key={e.id + i} className={i ? "" : "first"}><td>{i ? "" : e.memo}</td><td>{l.account} {ACCOUNT[l.account]}</td><td className="num">{l.debitCents ? usd(l.debitCents) : ""}</td><td className="num">{l.creditCents ? usd(l.creditCents) : ""}</td><td>{i ? "" : e.by === "agent" ? "Agent" : "You"}</td></tr>
          )))}</tbody>
        </table>
      </div>
      {view.trueUps.length > 0 && (
        <>
          <h3>How close were November's accruals?</h3>
          <div className="scroll"><table><thead><tr><th>Vendor</th><th className="num">Accrued</th><th className="num">Billed</th><th className="num">Difference</th></tr></thead>
            <tbody>{view.trueUps.map((t) => <tr key={t.vendor}><td>{t.vendor}</td><td className="num">{usd(t.accruedCents)}</td><td className="num">{usd(t.billedCents)}</td><td className="num">{usd(t.billedCents - t.accruedCents)}</td></tr>)}</tbody></table></div>
        </>
      )}
      <h3>Expense against budget</h3>
      {view.tasks.some((t) => t.status === "waiting") && <p className="rule">Open questions are not in these figures yet.</p>}
      <div className="scroll"><table><thead><tr><th>Account</th><th className="num">Actual</th><th className="num">Budget</th><th className="num">Over or under</th></tr></thead>
        <tbody>{view.variance.map((r) => <tr key={r.account}><td>{ACCOUNT[r.account]}</td><td className="num">{usd(r.actualCents)}</td><td className="num">{usd(r.budgetCents)}</td><td className="num">{usd(r.actualCents - r.budgetCents)}</td></tr>)}</tbody></table></div>
      <button disabled={busy} onClick={async () => { setBusy(true); setNote((await call(`/api/commentary?team=${view.team}`))?.text); setBusy(false); }}>{busy ? "Writing..." : "Write the CFO note"}</button>
      {note && <blockquote>{note}</blockquote>}
    </section>
  );
}
