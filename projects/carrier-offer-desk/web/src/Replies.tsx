import { useState } from "react";
import type { Desk, Kind, Reading, Reply, State } from "./types";
import { clock, fromField, mark, pct, reads, toField, usd } from "./view";

const NAMES: Record<Exclude<Kind, "unclear">, string> = {
  yes: "Takes the offer", ask: "Wants its own rate", too_low: "Refuses: rate too low", no_truck: "No truck for this load", ignore: "Set aside",
};

function Correct({ reply, busy, save }: { reply: Reply; busy: boolean; save: (r: Reading) => void }) {
  const now = reply.settled ?? reply.reading;
  const [kind, setKind] = useState<Exclude<Kind, "unclear">>(now.kind === "unclear" ? "too_low" : now.kind);
  const [amount, setAmount] = useState(now.kind === "ask" ? String(now.amount) : "");
  const [ready, setReady] = useState(now.ready === null ? "" : toField(now.ready));
  return (
    <form className="row" onSubmit={(e) => {
      e.preventDefault();
      save({ kind, amount: kind === "ask" ? Number(amount) : null, ready: ready ? fromField(ready) : null, quote: now.quote, by: "person", note: "", hold: null, other: null });
    }}>
      <label>The carrier<select value={kind} onChange={(e) => setKind(e.target.value as typeof kind)}>
        {Object.entries(NAMES).map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select></label>
      {kind === "ask" && <label>Rate in $<input type="number" min="1" max="99999" step="1" required value={amount} onChange={(e) => setAmount(e.target.value)} /></label>}
      {(kind === "ask" || kind === "yes") && <label>Truck ready at (optional)<input type="time" value={ready} onChange={(e) => setReady(e.target.value)} /></label>}
      <button disabled={busy}>Save this reading</button>
    </form>
  );
}

export function Replies({ state, desk, busy, change }: { state: State; desk: Desk; busy: boolean; change: (s: State) => void }) {
  const settle = (i: number, r: Reading) =>
    change({ ...state, replies: state.replies.map((x, k) => (k === i ? { ...x, settled: r } : x)) });
  return (
    <section>
      <h2>Carrier replies, newest first</h2>
      {!state.replies.length && <p>No replies yet.</p>}
      <ol className="replies">
        {state.replies.map((r, i) => ({ r, i, e: desk.replies[i] })).reverse().map(({ r, i, e }) => {
          const got = r.settled ?? r.reading;
          const [a, quote, b] = mark(r.text, got.quote);
          const rateBefore = i ? desk.replies[i - 1].rate_after : desk.lane_rate;
          return (
            <li key={`${i}-${state.replies.length}`} className={e.blocked ? "blocked" : e.held ? "held" : ""}>
              <p className="who"><strong>{r.carrier.name}</strong> <span>offered {usd(r.offer)} at {clock(state.load.start + state.load.minutes_per_call * i)}</span></p>
              <blockquote>{a}{quote && <mark>{quote}</mark>}{b}</blockquote>
              {e.blocked && <p className="tag bad">⛔ May not haul this load. {e.blocked}.</p>}
              {e.held && <p className="tag warn">✋ Needs you. {e.held}</p>}
              <p><strong>{reads(got.kind, got.amount)}.</strong> {e.effect}.</p>
              {!e.held && !e.blocked && <p className="small">Going rate {usd(rateBefore)} → {usd(e.rate_after)}. Ordinary day: {pct(e.ordinary_after)}.</p>}
              <p className="small">Read by {got.by === "person" ? "you" : got.by === "model" ? "the language model, words and amount checked by code" : "fixed rules"}.{got.note && ` ${got.note}`}</p>
              {e.held && r.reading.other && <p className="row">
                {[r.reading, r.reading.other].map((x) => <button key={x.by} disabled={busy} onClick={() => settle(i, { ...x, by: "person", hold: null, other: null, note: "" })}>
                  {x.by === "model" ? "Model is right" : "Rules are right"}: {reads(x.kind, x.amount)}</button>)}</p>}
              <details key={e.held ? "held" : "fine"} open={!!e.held && !r.reading.other}><summary>Correct this reading</summary>
                <Correct reply={r} busy={busy} save={(x) => settle(i, x)} /></details>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
