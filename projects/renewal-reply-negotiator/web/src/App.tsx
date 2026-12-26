import { useCallback, useEffect, useRef, useState } from "react";
import { call, Refused } from "./api";
import { Rules } from "./Rules";
import { Thread } from "./Thread";
import type { Account, Desk } from "./types";
import { fromHash, money, STATUS } from "./view";

export interface Notice { tone: "bad" | "warn" | "good"; text: string; problems?: string[] }

export function App() {
  const [desk, setDesk] = useState<Desk | null>(null);
  const [selected, setSelected] = useState(() => fromHash(location.hash));
  const [notice, setNotice] = useState<Notice | null>(null);
  const [busy, setBusy] = useState("");
  const thread = useRef<HTMLElement>(null);

  const account = desk?.accounts.find((a) => a.id === selected) ?? desk?.accounts[0];

  const load = useCallback(async () => setDesk(await call<Desk>("/api/desk", undefined, "GET")), []);
  useEffect(() => {
    load().catch(() => setNotice({ tone: "bad", text: "The desk could not be loaded. Reload the page." }));
  }, [load]);

  useEffect(() => {
    const back = () => { setSelected(fromHash(location.hash)); setNotice(null); };
    window.addEventListener("popstate", back);
    return () => window.removeEventListener("popstate", back);
  }, []);

  async function act(action: string, body?: unknown): Promise<boolean> {
    setBusy(action);
    setNotice(null);
    try {
      const after = await call<Account>(`/api/accounts/${account!.id}/${action}`, body);
      if (action === "billing/check")
        setNotice(after.status === "renewed"
          ? { tone: "good", text: "Billing had saved the order. It was not written a second time." }
          : { tone: "warn", text: "Billing has no order for this renewal. It is safe to write it again." });
      await load();
      return true;
    } catch (e) {
      const r = e instanceof Refused ? e : new Refused(0, "No connection to the server. Try again.");
      setNotice({ tone: r.status === 424 ? "warn" : "bad", text: r.message, problems: r.problems });
      if (r.status !== 422) await load().catch(() => undefined);
      return false;
    } finally {
      setBusy("");
    }
  }

  async function reset() {
    setBusy("reset");
    try {
      await call("/api/reset");
      await load();
      choose(1);
    } catch {
      setNotice({ tone: "bad", text: "The reset did not work. Try again." });
    } finally {
      setBusy("");
    }
  }

  function choose(id: number) {
    if (id !== selected) history.pushState(null, "", `#account-${id}`);
    setSelected(id);
    setNotice(null);
    if (window.matchMedia("(max-width: 900px)").matches) thread.current?.scrollIntoView({ behavior: "smooth" });
  }

  return (
    <main>
      <header>
        <div>
          <h1>Renewal agent for small accounts</h1>
          <p>For renewal and customer success leads with more small accounts than reps. The agent reads the customer's
            email and writes the offer. Your price rules set the price, and every number in the email is checked
            before it leaves.</p>
          {account && (account.status === "waiting"
            ? <p><strong>Start here:</strong> press <strong>Draft reply</strong>. You press each step the agent would take.</p>
            : <p>To start over, press <strong>Reset sample data</strong>.</p>)}
        </div>
        <button className="quiet" onClick={reset} disabled={!!busy}>Reset sample data</button>
      </header>
      {!account && notice && <p role="alert" className="notice bad">{notice.text}</p>}
      {desk && account && (
        <div className="desk">
          <section aria-label="Renewals" className="accounts">
            <h2>Up for renewal: {money(desk.totals.up_for_renewal_cents)}</h2>
            <div className="scroll">
              <table>
                <thead><tr><th>Account</th><th>Renews in</th></tr></thead>
                <tbody>
                  {desk.accounts.map((a) => (
                    <tr key={a.id} className={a.id === account.id ? "selected" : ""}>
                      <td>
                        <button className="link" onClick={() => choose(a.id)} disabled={!!busy}
                          aria-pressed={a.id === account.id}>{a.name}</button>
                        <span className={`state ${a.status}`}>{STATUS[a.status]}</span>
                      </td>
                      <td>{a.days_left} days<br /><small>{money(a.contract_cents)}</small></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p>Renewed so far: <strong>{desk.totals.renewed}</strong>, worth {money(desk.totals.renewed_cents)} a year</p>
          </section>
          <section ref={thread} aria-label="Email thread">
            <Thread key={`${account.id}-${account.draft?.id}-${account.messages.at(-1)?.id}`} account={account}
              act={act} busy={busy} notice={notice} />
          </section>
          <Rules account={account} />
        </div>
      )}
      <footer>All accounts, people and prices are invented. Everyone who opens this demo shares the same data.</footer>
    </main>
  );
}
