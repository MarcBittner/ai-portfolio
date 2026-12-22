import { useEffect, useState } from "react";
import { Delivery, describe, money } from "./format";

interface Item { id: number; kind: string; title: string; detail: string; amountCents: number; suggestion: string | null; status: string; resolution: string | null }
interface Payout { id: string; date: string; location: string; grossCents: number; feeCents: number; bankId: string | null; bankDate: string | null; bankCents: number | null; state: string }
interface Entry { id: number; date: string; source: string; ref: string; memo: string; lines: { account: string; amountCents: number }[] }
interface State {
  month: string; asOf: string; closed: boolean; lateDepositPending: boolean; trialBalanceCents: number;
  feeds: { records: number; deliveries: number };
  accounts: { code: string; name: string; kind: string; balanceCents: number }[];
  exceptions: Item[]; payouts: Payout[]; entries: Entry[]; categories: string[];
  accuracy: { account: string; tested: number; suggested: number; correct: number; autoPost: boolean }[];
}

const tabs = ["To close", "Payouts", "Ledger", "Categories", "For other teams"] as const;
type Tab = (typeof tabs)[number];

async function call<T>(path: string, body?: unknown, method = "POST"): Promise<{ status: number; data: T }> {
  const res = await fetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json();
  return { status: res.status, data };
}

export function App() {
  const [state, setState] = useState<State | null>(null);
  const [tab, setTab] = useState<Tab>("To close");
  const [notice, setNotice] = useState<{ text: string; bad: boolean } | null>(null);
  const [busy, setBusy] = useState(false);
  const [picked, setPicked] = useState<Record<number, string>>({});
  const [apiResult, setApiResult] = useState("");

  const load = async () => setState((await call<State>("/api/state", undefined, "GET")).data);

  useEffect(() => {
    load().catch(() => setNotice({ text: "Could not reach the server. Reload the page.", bad: true }));
  }, []);

  async function act(path: string, body: unknown, message?: (data: any) => string) {
    setBusy(true);
    try {
      const { status, data } = await call<any>(path, body);
      if (status >= 400) setNotice({ text: data.error, bad: true });
      else setNotice(message ? { text: message(data), bad: false } : null);
      await load();
    } catch {
      setNotice({ text: "The request failed. Try again.", bad: true });
    } finally {
      setBusy(false);
    }
  }

  if (!state) return <main><p>{notice?.text ?? "Loading the books..."}</p></main>;

  const open = state.exceptions.filter((e) => e.status === "open");
  const done = state.exceptions.filter((e) => e.status !== "open");
  const nameOf = (code: string) => state.accounts.find((a) => a.code === code)?.name ?? code;
  const balance = (code: string) => state.accounts.find((a) => a.code === code)?.balanceCents ?? 0;

  async function postAs(ref: string, debit: number, credit: number) {
    const body = {
      source: "gift-cards", sourceRef: ref, date: "2026-12-01", memo: "Gift card redeemed",
      lines: [{ account: "card_clearing", amountCents: debit }, { account: "sales", amountCents: -credit }],
    };
    const { status, data } = await call<any>("/api/ledger/entries", body);
    setApiResult(`POST /api/ledger/entries\n${JSON.stringify(body)}\n\n${status} ${JSON.stringify(data)}`);
    await load();
  }

  return (
    <main>
      <header>
        <div>
          <h1>Copper Ladle Kitchen: {state.month} close</h1>
          <p>Two restaurants. Sales, card payouts, payroll and bank activity in one set of books. All data is invented.</p>
        </div>
        <button className="quiet" disabled={busy} onClick={() => act("/api/reset", undefined, () => "Started over with the first delivery of the month.")}>Start over</button>
      </header>

      <section className="status">
        <div className={state.closed ? "card good" : open.length ? "card warn" : "card good"}>
          <span>{state.month}</span>
          <strong>{state.closed ? "Closed" : open.length ? `${open.length} ${open.length === 1 ? "thing" : "things"} to settle` : "Ready to close"}</strong>
        </div>
        <div className="card"><span>Bank balance in the books</span><strong>{money(balance("bank"))}</strong></div>
        <div className="card"><span>Payouts not yet at the bank</span><strong>{money(balance("in_transit"))}</strong></div>
        <div className="card"><span>Debits minus credits</span><strong>{money(state.trialBalanceCents)}</strong></div>
      </section>

      <section className="feeds">
        <span>{state.feeds.records} records from feeds, delivered {state.feeds.deliveries} times in total.</span>
        <button disabled={busy} onClick={() => act("/api/feeds/replay", undefined, (d: Delivery) => describe(d))}>Send every feed again</button>
        <button disabled={busy || !state.lateDepositPending} onClick={() => act("/api/feeds/late-deposit", undefined, (d: Delivery) => describe(d))}>Deliver the late bank deposit</button>
        <button className="primary" disabled={busy || state.closed} onClick={() => act("/api/close", undefined, () => `${state.month} is closed.`)}>Close the month</button>
      </section>

      {notice && <p role="status" className={notice.bad ? "notice bad" : "notice"}>{notice.text}</p>}

      <nav>
        {tabs.map((t) => (
          <button key={t} className={t === tab ? "tab on" : "tab"} onClick={() => setTab(t)}>{t}{t === "To close" && open.length ? ` (${open.length})` : ""}</button>
        ))}
      </nav>

      {tab === "To close" && (
        <section>
          {open.length === 0 && <p>Nothing is open.{state.closed ? "" : " Press Close the month."}</p>}
          {open.map((e) => (
            <article key={e.id} className="item">
              <div>
                <h3>{e.title}</h3>
                <p>{e.detail}</p>
              </div>
              <strong>{e.amountCents ? money(e.amountCents) : ""}</strong>
              <div className="actions">
                {e.kind === "duplicate" && (
                  <>
                    <button disabled={busy} onClick={() => act(`/api/exceptions/${e.id}`, { action: "ignore" })}>Same charge, keep one</button>
                    <button className="quiet" disabled={busy} onClick={() => act(`/api/exceptions/${e.id}`, { action: "post" })}>Two real charges</button>
                  </>
                )}
                {e.kind === "short" && <button disabled={busy} onClick={() => act(`/api/exceptions/${e.id}`, { action: "chargeback" })}>Book as chargeback</button>}
                {e.kind === "changed" && <button disabled={busy} onClick={() => act(`/api/exceptions/${e.id}`, { action: "keep" })}>Keep the first version</button>}
                {e.kind === "category" && (
                  <>
                    <select aria-label="Category" value={picked[e.id] ?? e.suggestion ?? ""} onChange={(ev) => setPicked({ ...picked, [e.id]: ev.target.value })}>
                      <option value="">Choose a category</option>
                      {state.categories.map((c) => <option key={c} value={c}>{nameOf(c)}</option>)}
                    </select>
                    <button disabled={busy} onClick={() => act(`/api/exceptions/${e.id}`, { action: "categorize", account: picked[e.id] ?? e.suggestion })}>Approve category</button>
                  </>
                )}
                {(e.kind === "late" || e.kind === "unknown") && <span className="hint">Clears by itself when the matching record arrives.</span>}
              </div>
            </article>
          ))}
          {done.length > 0 && (
            <>
              <h2>Settled</h2>
              <ul>{done.map((e) => <li key={e.id}><b>{e.title}.</b> {e.resolution}</li>)}</ul>
            </>
          )}
        </section>
      )}

      {tab === "Payouts" && (
        <div className="scroll">
          <table>
            <thead><tr><th>Payout</th><th>Restaurant</th><th>Card sales, tax, tips</th><th>Fee</th><th>Should arrive</th><th>Bank shows</th><th>Bank record</th><th>Result</th></tr></thead>
            <tbody>
              {state.payouts.map((p) => (
                <tr key={p.id}>
                  <td>{p.id}<br /><small>{p.date}</small></td>
                  <td>{p.location}</td>
                  <td className="num">{money(p.grossCents)}</td>
                  <td className="num">{money(p.feeCents)}</td>
                  <td className="num">{money(p.grossCents - p.feeCents)}</td>
                  <td className="num">{p.bankCents === null ? "nothing yet" : money(p.bankCents)}</td>
                  <td>{p.bankId ?? ""}<br /><small>{p.bankDate}</small></td>
                  <td><span className={`pill ${p.state}`}>{p.state === "matched" ? "matched" : p.state === "short" ? "short" : "waiting"}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "Ledger" && (
        <>
          <p>Every entry balances and none can be edited or deleted. A correction is a new entry.</p>
          <div className="scroll">
            <table>
              <thead><tr><th>Entry</th><th>From</th><th>What</th><th>Account</th><th>Debit</th><th>Credit</th></tr></thead>
              <tbody>
                {state.entries.flatMap((e) =>
                  e.lines.map((l, i) => (
                    <tr key={`${e.id}-${i}`} className={i === 0 ? "first" : ""}>
                      <td>{i === 0 && <>#{e.id}<br /><small>{e.date}</small></>}</td>
                      <td>{i === 0 && <>{e.source.replace("feed:", "")}<br /><small>{e.ref}</small></>}</td>
                      <td>{i === 0 && e.memo}</td>
                      <td>{nameOf(l.account)}</td>
                      <td className="num">{l.amountCents > 0 ? money(l.amountCents) : ""}</td>
                      <td className="num">{l.amountCents < 0 ? money(-l.amountCents) : ""}</td>
                    </tr>
                  )),
                )}
              </tbody>
            </table>
          </div>
        </>
      )}

      {tab === "Categories" && (
        <>
          <p>A category is posted without a person only if at least 95% of the model's suggestions for it were right on labelled bank lines it was not trained on, with at least 5 suggestions.</p>
          <div className="scroll">
            <table>
              <thead><tr><th>Category</th><th>Labelled lines tested</th><th>Suggested</th><th>Right</th><th>Posted without a person?</th></tr></thead>
              <tbody>
                {state.accuracy.map((a) => (
                  <tr key={a.account}>
                    <td>{nameOf(a.account)}</td><td className="num">{a.tested}</td><td className="num">{a.suggested}</td><td className="num">{a.correct}</td>
                    <td><span className={`pill ${a.autoPost ? "matched" : "short"}`}>{a.autoPost ? "yes" : "no, a person decides"}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {tab === "For other teams" && (
        <section>
          <p>Another product posts to the same ledger through one call. It names its source and its own reference, so a retry is harmless.</p>
          <div className="actions">
            <button onClick={() => postAs("GC-1001", 2500, 2500)}>Post a gift card sale</button>
            <button onClick={() => postAs("GC-1001", 9900, 9900)}>Reuse its reference with a new amount</button>
            <button onClick={() => postAs("GC-1002", 2500, 2400)}>Post an unbalanced entry</button>
          </div>
          <pre>{apiResult || "The request and the answer appear here."}</pre>
        </section>
      )}
    </main>
  );
}
