import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { call, newKey, Refused, visitor, type Check, type Claim } from "./api";
import { money, parseMoney } from "./money";
import { Paper } from "./Paper";
import { found } from "./words";

const SAMPLE = { payer: "Alder Property Group", payee: "Jo Tarn", amount: "1,250.00", memo: "Deposit refund, unit 14" };
const KIND = { instant: "Instant deposit", ach: "Bank transfer", paper: "Paper copy", void: "Void" };
const STATE = { claimed: "Under way", unknown: "No answer yet", done: "Done", refused: "Refused by the bank", cancelled: "Cancelled", returned: "Came back" };
const BANK = {
  answers: "Pays and answers",
  loses_answer: "Pays, but the answer is lost",
  loses_request: "Never gets the request",
  refuses: "Refuses the payment",
};

const SEEN = "pay-once-check";
function keep(id?: string): string | null {
  try {
    if (id) sessionStorage.setItem(SEEN, id);
    return sessionStorage.getItem(SEEN);
  } catch {
    return null;
  }
}

function stamp(c: Check): string | undefined {
  const h = c.held;
  if (!h) return undefined;
  if (h.kind === "void") return "VOID";
  if (h.state === "done") return "PAID";
  return h.kind === "paper" ? "PRINTED" : "WAITING";
}

export function Desk() {
  const [check, setCheck] = useState<Check | null>(null);
  const [bank, setBank] = useState<keyof typeof BANK>("answers");
  const [draft, setDraft] = useState(SAMPLE);
  const [cash, setCash] = useState("1,250.00");
  const [told, setTold] = useState<{ text: string; ok: boolean } | null>(null);
  const [busy, setBusy] = useState(false);
  // One key per check that was meant, so pressing twice or trying again after a lost answer writes one check.
  const order = useRef({ key: newKey(), body: "" });

  const write = useCallback(async (d: typeof SAMPLE) => {
    const cents = parseMoney(d.amount);
    if (cents === null) throw new Refused("Write the amount in dollars, such as 1,250.00, up to 1,000,000.00.", 422);
    const body = { payer: d.payer, payee: d.payee, amount_cents: cents, memo: d.memo };
    if (order.current.body && order.current.body !== JSON.stringify(body)) order.current.key = newKey();
    order.current.body = JSON.stringify(body);
    const made = await call<Check>("POST", "/checks", body, { "X-Visitor": visitor(), "Idempotency-Key": order.current.key });
    order.current = { key: newKey(), body: "" };
    keep(made.id);
    setCheck(made);
    setCash(d.amount);
  }, []);

  const act = useCallback(async (work: () => Promise<unknown>, good?: string) => {
    setBusy(true);
    setTold(null);
    try {
      await work();
      if (good) setTold({ text: good, ok: true });
    } catch (e) {
      if (e instanceof Refused && e.status === 404) {
        await write(SAMPLE).catch(() => undefined);
        setDraft(SAMPLE);
        setTold({ text: "That check was deleted. Here is a fresh sample check.", ok: false });
      } else setTold({ text: e instanceof Refused ? e.message : "Something went wrong on this page. Reload it.", ok: false });
    }
    setBusy(false);
  }, [write]);

  useEffect(() => {
    void act(async () => {
      const last = keep();
      if (!last) return write(SAMPLE);
      const found = await call<Check>("GET", `/checks/${encodeURIComponent(last)}`).catch((e: Refused) => {
        if (e.status === 404) return null;
        throw e;
      });
      if (!found) return write(SAMPLE);
      setCheck(found);
      setCash(money(found.amount_cents).slice(1));
    });
  }, [act, write]);

  const id = check?.id;
  const open = check?.held?.state === "unknown" || (check?.held?.state === "claimed" && check.held.kind !== "paper");
  useEffect(() => {
    if (!id || !open) return;
    if (busy) return;
    // An answer that was asked for before the reader pressed something is old, so it is dropped.
    let current = true;
    const timer = setInterval(() => {
      call<Check>("GET", `/checks/${id}`).then((c) => {
        if (!current) return;
        setCheck(c);
        const text = found(c.held);
        if (text) setTold({ text, ok: true });
      }).catch(() => undefined);
    }, 2000);
    return () => { current = false; clearInterval(timer); };
  }, [id, open, busy]);

  const post = (path: string, good: (c: Check) => string, body?: unknown) =>
    act(async () => {
      try {
        const next = await call<Check>("POST", `/checks/${id}${path}`, body);
        setCheck(next);
        setTold({ text: good(next), ok: true });
      } catch (e) {
        if (id && e instanceof Refused && e.status === 409) await call<Check>("GET", `/checks/${id}`).then(setCheck).catch(() => undefined);
        throw e;
      }
    });

  const deposit = (kind: "instant" | "ach") =>
    post("/deposit", (c) => {
      const last = c.claims[c.claims.length - 1];
      return last.state === "done" ? `Paid by ${KIND[kind].toLowerCase()}.` : last.state === "refused"
        ? "The bank refused it. The check is free, choose another way." : "The bank has not answered. The check stays held until we know.";
    }, { kind, bank });

  function submit(e: FormEvent) {
    e.preventDefault();
    void act(() => write(draft), "New check written.");
  }

  function present() {
    const amount_cents = parseMoney(cash);
    if (amount_cents === null) return setTold({ text: "Write the amount on the paper in dollars, such as 1,250.00.", ok: false });
    void post("/paper/present", () => "The paper is cashed.", { amount_cents });
  }

  return (
    <>
      <p className="eyebrow">The same code as in the attacks, one step at a time</p>
      <h1>You received a check. Try to get paid twice.</h1>
      <div className="two desk">
        <div>
          {check ? <Paper payer={check.payer} payee={check.payee} cents={check.amount_cents} memo={check.memo} no={check.id.replace(/\W/g, "").slice(0, 6).toUpperCase()}
            stamp={stamp(check)} tone={check.held?.kind === "void" ? "bad" : check.held?.state === "done" ? "" : "wait"} /> : <div className="paper empty">{busy ? "Writing the check" : "No check yet"}</div>}
          <p className={`told ${told ? (told.ok ? "yes" : "no") : ""}`} role="status">{told?.text ?? (check?.note ? `${check.note}.` : "The check is free. Choose how to get paid.")}</p>
          {check && <Books check={check} />}
        </div>
        <div>
          <h2>Recipient</h2>
          <label>What the bank does with a deposit
            <select value={bank} onChange={(e) => setBank(e.target.value as keyof typeof BANK)}>
              {Object.entries(BANK).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
          <div className="row">
            <button disabled={busy || !check} onClick={() => deposit("instant")}>Instant deposit</button>
            <button disabled={busy || !check} onClick={() => deposit("ach")}>Bank transfer</button>
            <button disabled={busy || !check} className="second" onClick={() => post("/paper", () => "Printed. The paper now holds the check.")}>Print a paper copy</button>
          </div>
          <label>Amount on the paper<input value={cash} onChange={(e) => setCash(e.target.value)} inputMode="decimal" maxLength={16} /></label>
          <div className="row">
            <button disabled={busy || !check} className="second" onClick={present}>Cash the paper</button>
            <button disabled={busy || !check} className="second" onClick={() => post("/paper/cancel", () => "The paper is cancelled. The check is free again.")}>Cancel the paper</button>
          </div>
          <h2>Payer and bank</h2>
          <div className="row">
            <button disabled={busy || !check} className="second" onClick={() => post("/void", () => "The check is void.")}>Void the check</button>
            <button disabled={busy || !check || !open} className="second" onClick={() => post("/recover", (c) => (c.held?.state === "done" ? "The bank has paid it. The books are written." : "The bank refused it. The check is free."))}>Ask the bank now</button>
            <button disabled={busy || !check} className="second" onClick={() => post("/returned", () => "The bank transfer came back. The books are reversed and the check is free.")}>Send the bank transfer back</button>
          </div>
          <p className="soft">If you do not ask the bank, the recovery job does, about a minute later.</p>
        </div>
      </div>
      <section>
        <h2>Write another check</h2>
        <form className="write" onSubmit={submit}>
          <label>From<input required maxLength={60} value={draft.payer} onChange={(e) => setDraft({ ...draft, payer: e.target.value })} /></label>
          <label>To<input required maxLength={60} value={draft.payee} onChange={(e) => setDraft({ ...draft, payee: e.target.value })} /></label>
          <label>Amount<input required inputMode="decimal" maxLength={16} value={draft.amount} onChange={(e) => setDraft({ ...draft, amount: e.target.value })} /></label>
          <label>Memo<input maxLength={80} value={draft.memo} onChange={(e) => setDraft({ ...draft, memo: e.target.value })} /></label>
          <button disabled={busy}>Write the check</button>
        </form>
      </section>
    </>
  );
}

function Books({ check }: { check: Check }) {
  const same = check.bank_cents === check.booked_cents;
  return (
    <>
      <p className="books"><span>Bank paid <b>{money(check.bank_cents)}</b></span><span>Our books <b>{money(check.booked_cents)}</b></span>
        <span className={same ? "ok" : "gap"}>{same ? "They agree" : "They differ until the bank is asked"}</span></p>
      {check.claims.length > 0 && (
        <div className="scroll">
          <table>
            <thead><tr><th>Claim</th><th>State</th><th>Bank reference</th></tr></thead>
            <tbody>{check.claims.map((c: Claim) => (
              <tr key={c.reference}><td>{KIND[c.kind]}</td><td>{STATE[c.state]}{c.reason ? <small>{c.reason}</small> : null}</td><td><code>{c.kind === "void" ? "" : c.reference}</code></td></tr>
            ))}</tbody>
          </table>
        </div>
      )}
    </>
  );
}
