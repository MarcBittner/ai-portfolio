import { useEffect, useState, type FormEvent } from "react";
import { call } from "./api";
import { day, LABEL, money } from "./format";
import { Speed } from "./Speed";
import type { Board, Member } from "./types";

type Tab = "run" | "member" | "speed";

export function App() {
  const [tab, setTab] = useState<Tab>("run");
  const [board, setBoard] = useState<Board>();
  const [member, setMember] = useState<Member>();
  const [lookup, setLookup] = useState("M-3002");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function act(work: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const load = (path = "/api/run", method = "GET") => act(async () => setBoard(await call<Board>(path, { method })));
  const open = (id: string) =>
    act(async () => {
      setMember(undefined);
      setLookup(id);
      setTab("member");
      setMember(await call<Member>(`/api/members/${encodeURIComponent(id)}`));
    });

  useEffect(() => {
    void load();
  }, []);

  function find(event: FormEvent) {
    event.preventDefault();
    void open(lookup);
  }

  async function reset() {
    setMember(undefined);
    setLookup("M-3002");
    setTab("run");
    await load("/api/reset", "POST");
  }

  const due = board?.rows.filter((r) => r.advance.status === "DUE").length ?? 0;

  return (
    <main>
      <header>
        <h1>Payday repayment run</h1>
        <p>Collect cash advances without taking money twice or pushing a member into overdraft.</p>
        <nav>
          <button aria-pressed={tab === "run"} onClick={() => { setTab("run"); void load(); }}>Today’s run</button>
          <button aria-pressed={tab === "member"} onClick={() => void open(lookup)}>Member lookup</button>
          <button aria-pressed={tab === "speed"} onClick={() => setTab("speed")}>Query speed</button>
          <button onClick={() => void reset()} disabled={busy}>Reset data</button>
        </nav>
      </header>
      {error && <p className="error" role="alert">{error}</p>}

      {tab === "run" && board && (
        <section className="panel">
          <h2>Repayments for {day(board.runDate)}</h2>
          <div className="actions">
            <button className="primary" disabled={busy} onClick={() => void load("/api/run", "POST")}>Run collections</button>
            <span className="muted">{due} still due · debits received by the bank: <strong>{board.debitsAtBank}</strong></span>
          </div>
          <div className="scroll">
            <table>
              <thead>
                <tr><th>Member</th><th className="num">Advance</th><th className="num">Bank balance</th><th>Status</th><th>What happened</th></tr>
              </thead>
              <tbody>
                {board.rows.map(({ advance: a, balanceCents, latest }) => (
                  <tr key={a.memberId}>
                    <td><button className="link" onClick={() => void open(a.memberId)}>{a.memberId}</button></td>
                    <td className="num">{money(a.amountCents)}</td>
                    <td className="num">{money(balanceCents)}</td>
                    <td>
                      <span className={`tag ${a.status}`}>{LABEL[a.status]}</span>
                      {a.status === "UNKNOWN" && (
                        <button disabled={busy} onClick={() => void load(`/api/members/${a.memberId}/check`, "POST")}>Check with bank</button>
                      )}
                    </td>
                    <td className="what">{latest}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {tab === "member" && (
        <section className="panel">
          <h2>Why was I charged, or not?</h2>
          <form onSubmit={find}>
            <input aria-label="Member ID" value={lookup} onChange={(e) => setLookup(e.target.value)} />
            <button disabled={busy}>Look up</button>
          </form>
          {member && (
            <>
              <h3>{member.advance.memberId} · {LABEL[member.advance.status]}</h3>
              <blockquote>{member.answer}</blockquote>
              {member.advance.status === "DUE" && (
                <button
                  className="primary"
                  disabled={busy}
                  onClick={() => void act(async () => setMember(await call<Member>(`/api/members/${member.advance.memberId}/move`, { method: "POST" })))}
                >
                  Move to next payday
                </button>
              )}
              <h3>History</h3>
              <ul>
                {member.events.map((e, i) => (
                  <li key={i}><strong>{day(e.happenedOn)}</strong> {e.detail}</li>
                ))}
              </ul>
            </>
          )}
        </section>
      )}

      {tab === "speed" && <Speed />}
      <footer>Members, balances and transactions are invented. The bank connection is simulated and no money moves.</footer>
    </main>
  );
}
