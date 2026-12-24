import { useEffect, useRef, useState, type FormEvent } from "react";
import { call, Refused, type Attack, type Run, type Side } from "./api";
import { money, parseMoney } from "./money";
import { headline, timesPaid } from "./words";

export function Lab() {
  const [attacks, setAttacks] = useState<Attack[]>([]);
  const [index, setIndex] = useState("");
  const [pick, setPick] = useState("presses");
  const [amount, setAmount] = useState("1,250.00");
  const [presses, setPresses] = useState("20");
  const [run, setRun] = useState<Run | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const running = useRef(false);
  const result = useRef<HTMLElement>(null);

  const load = () =>
    call<{ attacks: Attack[]; index: string }>("GET", "/attacks").then((d) => { setAttacks(d.attacks); setIndex(d.index); });

  async function attack(id: string, cents: number, count: number, pressed = false) {
    if (running.current) return;
    running.current = true;
    setBusy(true);
    setError("");
    try {
      setRun(await call<Run>("POST", `/attacks/${id}`, { amount_cents: cents, presses: count }));
      if (pressed) {
        result.current?.scrollIntoView({ block: "start" });
        if (!attacks.length) await load();
      }
    } catch (e) {
      setError(e instanceof Refused ? e.message : "Something went wrong on this page. Reload it.");
    }
    running.current = false;
    setBusy(false);
  }

  useEffect(() => {
    load().catch((e: Error) => setError(e.message));
    void attack("presses", 125_000, 20);
  }, []);

  function submit(e: FormEvent) {
    e.preventDefault();
    const cents = parseMoney(amount);
    const count = Number(presses);
    if (cents === null) return setError("Write the amount in dollars, such as 1,250.00, up to 1,000,000.00.");
    if (pick === "presses" && !(Number.isInteger(count) && count >= 2 && count <= 40)) return setError("Presses must be a whole number from 2 to 40.");
    void attack(pick, cents, pick === "presses" ? count : 20, true);
  }

  const done = attacks.find((a) => a.id === run?.attack);
  return (
    <>
      <p className="eyebrow">For the engineer who builds digital check payments</p>
      <h1 aria-live="polite">{run ? headline(run) : error ? "The attack did not run" : "Attacking one check, two ways"}</h1>
      <p className="lead">A digital check can be deposited on screen, cashed on paper, or voided. Only one of these may happen. Choose an attack and press Run the attack. It runs on two versions of the code, on the same PostgreSQL database.</p>

      <form className="attack" onSubmit={submit}>
        <fieldset>
          <legend>Attack</legend>
          {attacks.map((a) => (
            <label key={a.id} className={pick === a.id ? "pick on" : "pick"}>
              <input type="radio" name="attack" checked={pick === a.id} onChange={() => setPick(a.id)} />
              <span><b>{a.name}</b>{a.what}</span>
            </label>
          ))}
        </fieldset>
        <div className="side">
          <label>Amount of the check<input value={amount} onChange={(e) => setAmount(e.target.value)} inputMode="decimal" maxLength={16} /></label>
          {pick === "presses" && <label>Presses at once<input value={presses} onChange={(e) => setPresses(e.target.value)} inputMode="numeric" maxLength={2} /></label>}
          <button disabled={busy}>{busy ? "Running" : "Run the attack"}</button>
        </div>
      </form>
      {error && <p className="error" role="alert">{error}</p>}

      {run && (
        <section ref={result} className={busy ? "fade" : ""}>
          <h2>{done?.name ?? "Many presses at once"}{run.presses ? `: ${run.presses}` : ""}, one check for {money(run.amount_cents)}</h2>
          <div className="two">
            <Result name="Read-then-pay code" how="Reads the status, calls the bank without a reference, writes the status." side={run.plain} cents={run.amount_cents} />
            <Result name="This design" how="Claims the check first. Only the winner calls the bank, with a reference." side={run.guarded} cents={run.amount_cents} />
          </div>
        </section>
      )}

      <section>
        <h2>The rule that decides it</h2>
        <p>A deposit, a paper copy and a void are all rows in one table. This index lets one live row exist per check, so PostgreSQL picks the winner, also between two servers. It is read from the running database:</p>
        <pre>{index || "not loaded"}</pre>
        <p>A payment without an answer stays live as <code>unknown</code>. It is not failed, so no other way to pay may start. The recovery job asks the bank by reference, or sends the same reference again.</p>
        <p>The read-then-pay code sends the bank no reference. If it sent the check's own id, it would pass three of the five attacks. The void and the paper copy would still go wrong.</p>
        <p><a className="button second" href="#/recipient">Try it by hand</a></p>
      </section>
    </>
  );
}

function Result({ name, how, side, cents }: { name: string; how: string; side: Side; cents: number }) {
  const ok = !side.faults.length;
  return (
    <article className={ok ? "result good" : "result broken"}>
      <h3>{name}</h3>
      <p className="soft">{how}</p>
      <p className="big">{money(side.bank_cents)}</p>
      <p>left the payer's account for a {money(cents)} check. Paid {timesPaid(side.paid_times)}.</p>
      <p>Our books say {money(side.booked_cents)}.</p>
      <ul className="faults">{ok ? <li className="ok">Paid at most once, and the books agree with the bank</li> : side.faults.map((f) => <li key={f}>{f}</li>)}</ul>
      <ol className="tape">{side.tape.map((l, i) => <li key={i} className={l.tone}><b>{l.who}</b>{l.text}.</li>)}</ol>
    </article>
  );
}

