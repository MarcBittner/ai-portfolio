import { useCallback, useEffect, useRef, useState } from "react";
import { call, Refused } from "./api";
import { Rules } from "./Rules";
import { Thread } from "./Thread";
import type { Account, Desk } from "./types";
import { money, STATUS } from "./view";

export interface Notice { tone: "bad" | "warn" | "good"; text: string; problems?: string[] }

export function App() {
  const [desk, setDesk] = useState<Desk | null>(null);
  const [selected, setSelected] = useState(1);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [busy, setBusy] = useState("");
  const thread = useRef<HTMLElement>(null);

  const load = useCallback(async () => setDesk(await call<Desk>("/api/desk", undefined, "GET")), []);
  useEffect(() => {
    load().catch(() => setNotice({ tone: "bad", text: "The desk could not be loaded. Reload the page." }));
  }, [load]);

  async function act(action: string, body?: unknown): Promise<boolean> {
    setBusy(action);
    setNotice(null);
    try {
      const after = await call<Account>(`/api/accounts/${selected}/${action}`, body);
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
      setSelected(1);
      setNotice(null);
    } catch {
      setNotice({ tone: "bad", text: "The reset did not work. Try again." });
    } finally {
      setBusy("");
    }
  }

  function choose(id: number) {
    setSelected(id);
    setNotice(null);
    if (window.matchMedia("(max-width: 900px)").matches) thread.current?.scrollIntoView({ behavior: "smooth" });
  }

  const account = desk?.accounts.find((a) => a.id === selected);
  return (
    <main>
      <header>
        <div>
          <h1>Renewal replies</h1>
          <p>Small accounts are pushing back on their renewal. The agent negotiates, but only inside your price rules.</p>
        </div>
        <button className="quiet" onClick={reset} disabled={!!busy}>Reset sample data</button>
      </header>
      {!account && notice && <p role="alert" className="notice bad">{notice.text}</p>}
      {desk && account && (
        <div className="desk">
          <section aria-label="Renewals">
            <h2>Up for renewal: {money(desk.totals.up_for_renewal_cents)}</h2>
            <div className="scroll">
              <table>
                <thead><tr><th>Account</th><th>Renews in</th></tr></thead>
                <tbody>
                  {desk.accounts.map((a) => (
                    <tr key={a.id} className={a.id === selected ? "selected" : ""}>
                      <td>
                        <button className="link" onClick={() => choose(a.id)} disabled={!!busy}
                          aria-pressed={a.id === selected}>{a.name}</button>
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
