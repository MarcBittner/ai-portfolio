import { useEffect, useState, type FormEvent } from "react";
import { call } from "./api";
import { money } from "./format";
import { Member } from "./Member";
import { RuleTest } from "./RuleTest";
import type { Case, Row } from "./types";

const WHY: Record<string, string> = {
  PAYCHECK: "no paycheck", INCOME: "low income", OVERDRAFT: "overdrawn", CUSHION: "thin balance",
};

export function App() {
  const [tab, setTab] = useState<"inbox" | "rule">("inbox");
  const [rows, setRows] = useState<Row[]>([]);
  const [current, setCurrent] = useState<Case>();
  const [lookup, setLookup] = useState("");
  const [error, setError] = useState("");

  const load = () => call<Row[]>("/api/inbox").then(setRows);
  const open = (id: string) => {
    setError("");
    call<Case>(`/api/members/${encodeURIComponent(id)}`).then(setCurrent).catch((e: Error) => setError(e.message));
  };

  useEffect(() => {
    load().catch((e: Error) => setError(e.message));
    open("M-1002");
  }, []);

  function find(e: FormEvent) {
    e.preventDefault();
    if (lookup.trim()) open(lookup.trim().toUpperCase());
  }

  async function reset() {
    await call("/api/reset", { method: "POST" });
    setCurrent(undefined);
    await load();
    open("M-1002");
  }

  return (
    <main>
      <header>
        <h1>Cash advance eligibility</h1>
        <p>“Why was I declined?” Verify the paycheck, show the reason, and test a rule change before it ships.</p>
        <nav>
          <button aria-pressed={tab === "inbox"} onClick={() => setTab("inbox")}>Support inbox</button>
          <button aria-pressed={tab === "rule"} onClick={() => setTab("rule")}>Test a rule change</button>
          <button onClick={reset}>Reset data</button>
        </nav>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      {tab === "rule" ? <RuleTest /> : (
        <div className="columns">
          <aside>
            <form onSubmit={find}>
              <input aria-label="Member ID" placeholder="Member ID, e.g. M-2001" value={lookup}
                onChange={(e) => setLookup(e.target.value)} />
              <button>Look up</button>
            </form>
            {rows.map((r) => (
              <button key={r.id} className="card" aria-pressed={current?.id === r.id} onClick={() => open(r.id)}>
                <strong>{r.id}</strong>
                <span className={r.approved ? "ok" : "no"}>
                  {r.approved ? `approved ${money(r.amountCents)}` : WHY[r.blocker ?? ""]}
                </span>
                <span>{r.question}</span>
              </button>
            ))}
          </aside>
          {current && <Member key={current.id} data={current} onChange={(next) => { setCurrent(next); void load(); }} />}
        </div>
      )}
      <footer>Members, deposits and repayment history are invented. The payroll provider is simulated.</footer>
    </main>
  );
}
