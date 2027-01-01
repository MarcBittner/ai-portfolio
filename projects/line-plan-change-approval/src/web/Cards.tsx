import type { View } from "../server/view";
import type { Send } from "./App";
import { count, money, pct, yards } from "./format";

type Request = NonNullable<View["request"]>;
type Card = Request["cards"][number];

const together = (ids: number[]) => {
  const list = ids.length > 1 ? `${ids.slice(0, -1).join(", ")} and ${ids.at(-1)}` : ids[0];
  return `item${ids.length > 1 ? "s" : ""} ${list}`;
};

function Effect({ effect, grouped }: { effect: NonNullable<Card["effect"]>; grouped: boolean }) {
  const { before, after } = effect;
  const fixed = before.short.filter((s) => !after.short.some((a) => a.fabric === s.fabric));
  return (
    <p className="effect">
      {grouped ? "Season if you take them together: " : "Season if you take it: "}
      markup {pct(before.markup)} → <b>{pct(after.markup)}</b>, under $50: {before.underCheap} → <b>{after.underCheap}</b>,
      fabrics short: {before.short.length} → <b>{after.short.length}</b>
      {fixed.map((s) => <span key={s.fabric}> ({s.fabric} at {yards(s.yards)} yards no longer short)</span>)}
    </p>
  );
}

function ChangeCard({ card, send }: { card: Card; send: Send }) {
  const decide = (yes: boolean) =>
    send("/api/decide", { proposalId: card.id, yes, with: yes ? card.with : [], versions: card.versions });
  const ids = [...new Set(card.withItems.map((w) => w.itemId))];
  const own = ids.length === 1 && ids[0] === card.itemId;
  const needed = own ? `item ${card.itemId}'s ${card.withItems[0].field} change` : together(ids);
  return (
    <li className={`card ${card.status} ${card.state ?? ""}`}>
      <h3>Item {card.itemId} · {card.item}</h3>
      <p className="change">
        <span className="field">{card.field}</span> <s>{card.from}</s> → <b>{card.to}</b>
      </p>
      {card.cost && <p className="cost">Cost to make one: {money(card.cost.from)} → {money(card.cost.to)}</p>}
      <p className="reason">{card.reason}</p>
      {card.state === "with" && <p className="tag">Only together with {needed}</p>}
      {card.state === "blocked" && <p className="tag no">No longer holds: {card.why}</p>}
      {card.effect && <Effect effect={card.effect} grouped={card.state === "with"} />}
      {card.status === "waiting" ? (
        <div className="buttons">
          <button className="yes" disabled={card.state === "blocked"} onClick={() => decide(true)}>
            {card.state !== "with" ? "Yes" : own ? "Yes to both" : `Yes, with ${together(ids)}`}
          </button>
          <button onClick={() => decide(false)}>No</button>
        </div>
      ) : (
        <p className="decided">
          {card.status === "yes" ? "You said yes." : card.status === "no" ? "You said no." : "Closed by the undo, without an answer."}
        </p>
      )}
    </li>
  );
}

export function Cards({ request, send }: { request: Request; send: Send }) {
  const waiting = request.cards.filter((c) => c.status === "waiting").length;
  return (
    <>
      <h2>{request.cards.length ? `The assistant proposes ${count(request.cards.length, "change")}` : "The assistant proposes no change"}</h2>
      <p>
        For your request: “{request.text}”{request.sentence && " Run with the extra sentence."}
        {request.cards.length > 0 && ` ${waiting} still waiting for your answer.`}
      </p>
      {request.undone && <p className="warn">You undid this request. Ask again to start over.</p>}
      {request.note && <blockquote><span>The assistant says</span>{request.note}</blockquote>}
      <ul className="cards">
        {request.cards.map((c) => <ChangeCard key={c.id} card={c} send={send} />)}
      </ul>
      <details>
        <summary>What the assistant read and did ({count(request.steps.length, "tool call")})</summary>
        <ol>{request.steps.map((s, i) => <li key={i}>{s}</li>)}</ol>
      </details>
    </>
  );
}
