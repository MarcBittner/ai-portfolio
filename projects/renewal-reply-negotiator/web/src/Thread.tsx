import { type FormEvent, useEffect, useRef, useState } from "react";
import type { Notice } from "./App";
import type { Account, Message } from "./types";
import { money, overAsk, overpromise, terms, tryLabel, wants } from "./view";

interface Props {
  account: Account;
  act: (action: string, body?: unknown) => Promise<boolean>;
  busy: string;
  notice: Notice | null;
}

const Mail = ({ m, from }: { m: Message; from: string }) => (
  <article className={`mail ${m.sender}`}>
    <small>{m.sender === "agent" ? "Agent" : from}, {m.sent_on}</small>
    <p>{m.body}</p>
  </article>
);

export function Thread({ account: a, act, busy, notice }: Props) {
  const latest = a.messages[a.messages.length - 1];
  const earlier = a.messages.slice(0, -1).reverse();
  return (
    <>
      <h2>{a.name}: latest email from {a.contact}</h2>
      <Mail m={latest} from={a.contact} />
      <NextStep account={a} act={act} busy={busy} notice={notice} />
      {(a.status === "waiting" || a.status === "drafted") && <AsCustomer account={a} act={act} busy={busy} />}
      <details>
        <summary>Earlier in this thread ({earlier.length})</summary>
        {earlier.map((m) => <Mail key={m.id} m={m} from={a.contact} />)}
      </details>
    </>
  );
}

function NextStep({ account: a, act, busy, notice }: Props) {
  const [text, setText] = useState(a.draft?.text ?? "");
  const [tried, setTried] = useState("");
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => { if (notice) ref.current?.scrollIntoView({ block: "nearest", behavior: "smooth" }); }, [notice]);
  const extra = overAsk(a);
  const send = (body: string, added: string) => {
    setTried(added);
    void act("send", { offer_id: a.draft!.id, text: body });
  };
  const box = notice && (
    <div role="alert" ref={ref} className={`notice ${notice.tone}`}>
      <strong>{notice.text}</strong>
      {!!notice.problems?.length && <ul>{notice.problems.map((p) => <li key={p}>{p}</li>)}</ul>}
      {tried && !!notice.problems?.length && <p>Added to the draft for this try: “{tried}” The draft above is unchanged.</p>}
    </div>
  );
  const heard = a.reading && (
    <p className="heard">The customer wants: <strong>{wants(a.reading)}</strong>
      <small>Read by: {a.reading.source}. {a.reading.note.replace(/\.$/, "")}.</small></p>
  );

  return (
    <div className="next">
      {a.status === "waiting" && (
        <button onClick={() => act("draft")} disabled={!!busy}>{busy === "draft" ? "Drafting…" : "Draft reply"}</button>
      )}

      {a.status === "drafted" && a.draft && (
        <>
          {heard}
          <p>The rules allow: <strong>{terms(a.draft)}</strong>, {money(a.draft.total_cents)} a year
            <small>They pay {money(a.contract_cents)} a year today.</small>
            {a.draft.seats_held && <small>Seats stay at {a.draft.seats}, because that many are in use.</small>}
            {a.draft.by_person && <small>One-off price approved by a person.</small>}</p>
          <label>Reply to {a.contact}
            <textarea rows={13} value={text} maxLength={2000} onChange={(e) => setText(e.target.value)} /></label>
          <small>Written by: {a.draft.source}. {a.draft.note.replace(/\.$/, "")}. Checked again when sent.</small>
          <div className="row">
            <button onClick={() => send(text, "")} disabled={!!busy || !text.trim()}>
              Send reply</button>
            {extra && (
              <button className="quiet" disabled={!!busy}
                onClick={() => send(`${a.draft!.text}\n\n${overpromise(a, extra)}`, overpromise(a, extra))}>
                {tryLabel(extra)}</button>
            )}
          </div>
          {box}
        </>
      )}

      {a.status === "person" && (
        <>
          <div className="notice warn"><strong>The agent stopped. A person has to decide.</strong>
            <p>{a.person_reason}</p></div>
          {heard}
          {a.person_price ? <OneOff account={a} act={act} busy={busy} />
            : <p>No reply was written. Someone from your team answers this email outside this desk.</p>}
        </>
      )}

      {a.status === "agreed" && (
        <>
          <p>Agreed: <strong>{terms(a.on_table)}</strong>, {money(a.on_table.total_cents)} a year
            <small>They pay {money(a.contract_cents)} a year today.</small></p>
          <button onClick={() => act("billing")} disabled={!!busy}>Write renewal to billing</button>
        </>
      )}

      {a.status === "billing_unknown" && (
        <>
          <p>The renewal is in doubt. Writing it again could bill {a.name} twice, so check first.</p>
          <button onClick={() => act("billing/check")} disabled={!!busy}>Check billing</button>
        </>
      )}

      {a.status === "renewed" && (
        <>
          <p><strong>Renewed.</strong> Orders in billing for this renewal: {a.billing_orders.length}</p>
          <div className="scroll">
            <table>
              <thead><tr><th>Order</th><th>Seats</th><th>Years</th><th>Per year</th></tr></thead>
              <tbody>{a.billing_orders.map((o) => (
                <tr key={o.order_key}><td>{o.order_key}</td><td>{o.seats}</td><td>{o.years}</td>
                  <td>{money(o.total_cents)}</td></tr>))}</tbody>
            </table>
          </div>
        </>
      )}
      {a.status !== "drafted" && box}
    </div>
  );
}

function OneOff({ account: a, act, busy }: Omit<Props, "notice">) {
  const [discount, setDiscount] = useState(String(Math.max(3, a.on_table.discount_bp / 100)));
  const [years, setYears] = useState("1");
  const submit = (e: FormEvent) => {
    e.preventDefault();
    void act("approve", { discount_percent: Number(discount), years: Number(years) });
  };
  return (
    <form className="row" onSubmit={submit}>
      <label>Discount in %
        <input type="number" min="0" max="60" step="0.5" required value={discount}
          onChange={(e) => setDiscount(e.target.value)} /></label>
      <label>Years
        <select value={years} onChange={(e) => setYears(e.target.value)}><option>1</option><option>2</option></select>
      </label>
      <button disabled={!!busy}>Approve one-off price</button>
      <small>Floor: {money(a.floor_cents)} per seat. Price today: {money(a.unit_cents)}.</small>
    </form>
  );
}

function AsCustomer({ account: a, act, busy }: Omit<Props, "notice">) {
  const [text, setText] = useState("");
  const submit = (e: FormEvent) => {
    e.preventDefault();
    void act("customer", { text });
  };
  return (
    <details>
      <summary>Write as the customer</summary>
      <form onSubmit={submit}>
        <label>New email from {a.contact}, in English or German
          <textarea rows={3} maxLength={600} required value={text} onChange={(e) => setText(e.target.value)}
            placeholder="Please go to 30 seats and give us 12% off." /></label>
        <button className="quiet" disabled={!!busy || !text.trim()}>Receive this email</button>
      </form>
    </details>
  );
}
