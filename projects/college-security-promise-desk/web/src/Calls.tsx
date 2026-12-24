import { useState } from "react";
import type { Call, Choices, Plan } from "./api";
import { day, dollars, hours } from "./words";

const ACT: Record<Call["kind"], string> = { move: "Tell them by", miss: "Call by", money: "Needed by" };

function Message({ text }: { text: string }) {
  const [said, setSaid] = useState("");
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setSaid("Copied"); } catch { setSaid("Select the text to copy it"); }
  };
  return (
    <div className="message">
      <pre>{text}</pre>
      <button onClick={copy}>Copy</button> <span role="status">{said}</span>
    </div>
  );
}

function Card({ call, busy, onAnswer }: { call: Call; busy: boolean; onAnswer: (yes: boolean) => void }) {
  const [open, setOpen] = useState(false);
  const yes = call.kind === "money" ? "They approved" : "They agreed";
  return (
    <li className={`card ${call.kind}`}>
      <p className="who"><span><b>{call.college}</b>, {call.contact}</span> <span className="by">{ACT[call.kind]} {day(call.by)}</span></p>
      <h3>{call.title}</h3>
      <p>{call.text}{call.kind === "miss" && <> <a href="#ways">See other ways out</a></>}</p>
      <div className="row">
        {call.kind !== "miss" && <>
          <button className="main" disabled={busy} onClick={() => onAnswer(true)}>{yes}</button>
          <button disabled={busy} onClick={() => onAnswer(false)}>They said no</button>
        </>}
        <button className="quiet" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "Hide message" : "Show message"}</button>
      </div>
      {open && <Message text={call.message} />}
    </li>
  );
}

export function Calls({ plan, choices, busy, onChoose }: {
  plan: Plan; choices: Choices; busy: boolean; onChoose: (next: Choices) => void;
}) {
  const answer = (c: Call, yes: boolean) => onChoose(c.kind === "money"
    ? { ...choices, funding: { ...choices.funding, [c.college]: yes ? "yes" : "no" } }
    : { ...choices, dates: { ...choices.dates, [c.id]: yes ? "agreed" : "keep" } });
  return (
    <section aria-labelledby="calls">
      <h2 id="calls">Settle with the colleges</h2>
      {plan.calls.length === 0 && <p className="fine">Nothing is open. The plan holds as it stands.</p>}
      <ul className="cards">
        {plan.calls.map((c) => <Card key={c.id + c.kind} call={c} busy={busy} onAnswer={(yes) => answer(c, yes)} />)}
      </ul>
      {plan.carried.map((c) => (
        <p key={c.college} className="carried">
          {c.college} does not pay for {hours(c.hours)} that go ahead anyway because they are incident or legal work.
          You carry {dollars(c.cost)}.
        </p>
      ))}
    </section>
  );
}
