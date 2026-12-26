import { useEffect, useRef, useState } from "react";
import { call } from "./api";
import { Chart } from "./Chart";
import { LoadForm } from "./LoadForm";
import { Replies } from "./Replies";
import type { Answer, Booked, State } from "./types";
import { clock, isOwn, pct, usd } from "./view";

interface Props {
  answer: Answer; sample: State; booked: Booked | null; busy: string | null;
  run: (what: string, job: () => Promise<Answer>, then?: Booked | null) => Promise<boolean>;
  book: (b: Booked) => void;
}

export function Cover({ answer, sample, booked, busy, run, book }: Props) {
  const { state, desk } = answer;
  const { load } = state;
  const { advice } = desk;
  const own = isOwn(state, sample);
  const [offer, setOffer] = useState("");
  const [text, setText] = useState("");
  const [name, setName] = useState("My carrier");
  const [days, setDays] = useState("400");
  const [cover, setCover] = useState("100000");
  const pasteBox = useRef<HTMLDetailsElement>(null);
  const pasteText = useRef<HTMLTextAreaElement>(null);
  const suggested = desk.next_offers[0] ?? null;
  useEffect(() => setOffer(suggested === null ? "" : String(suggested)), [suggested, state.replies.length]);

  const typed = Number(offer);
  const valid = Number.isInteger(typed) && typed >= 1 && typed <= 99_999;
  const last = desk.replies[desk.replies.length - 1];
  const canTake = !booked && last?.takeable && last.price !== null;
  const advised = canTake && (advice.kind === "take" || advice.kind === "book");
  const canCall = !booked && desk.calls_left > 0 && advice.kind !== "book";
  const calling = !booked && advice.kind !== "book";
  const needsPerson = desk.ordinary < 0.5 || typed > desk.buy_limit;
  const change = (s: State, what = "Working it out again") => void run(what, () => call<Answer>("/api/desk", s));
  const send = () => void run("Waiting for the carrier's reply", () => call<Answer>("/api/send", { state, offer: typed }));
  const openPaste = () => {
    if (pasteBox.current) pasteBox.current.open = true;
    pasteText.current?.scrollIntoView({ block: "center" });
    pasteText.current?.focus();
  };
  const paste = async () => {
    const carrier = { name: name.trim(), authority_days: Number(days), cargo_cover: Number(cover) };
    if (await run("Reading the reply", () => call<Answer>("/api/read", { state, offer: typed, text, carrier }))) setText("");
  };
  const profit = booked ? load.customer_pays - booked.price : 0;

  return (
    <>
      <h1>What do we offer the next carrier, and can we still trust that number today?</h1>
      <p className="lead">For a freight broker with a truck to find before pickup. The desk reads each carrier's reply, works out today's rate, and says what to offer next. Press the blue button.</p>

      <dl className="strip">
        <div className="wide"><dt>Load</dt><dd>{load.lane}</dd><dd className="small">{load.freight}</dd></div>
        <div><dt>Time now</dt><dd>{clock(desk.now)}</dd><dd className="small">pickup {clock(load.pickup)}</dd></div>
        <div><dt>Calls left</dt><dd>{desk.calls_left}</dd><dd className="small">cover by {clock(load.cover_by)}</dd></div>
        <div><dt>Customer pays</dt><dd>{usd(load.customer_pays)}</dd><dd className="small">buy limit {usd(desk.buy_limit)}</dd></div>
        <div><dt>Missed pickup</dt><dd>{usd(load.miss_cost)}</dd><dd className="small">all costs together</dd></div>
      </dl>

      <div className="cols">
        <div>
          <section className={`advice ${booked ? "done" : needsPerson && advice.kind !== "settle" && advice.kind !== "book" ? "stop" : ""}`} aria-live="polite">
            {booked ? <>
              <h2>Booked: {booked.who} at {usd(booked.price)}</h2>
              <p>{profit >= 0 ? `The desk keeps ${usd(profit)}, ${pct(profit / load.customer_pays)} of what the customer pays.` : `The desk loses ${usd(-profit)} on this load. A missed pickup would have cost ${usd(load.miss_cost)}.`}</p>
              {desk.ladder && <p>{desk.ladder.booked === null
                ? `The usual habit, $50 more after each no, would have run out of time on this call list after ${desk.ladder.calls} calls.`
                : `The usual habit, $50 more after each no, would have paid ${usd(desk.ladder.booked)} to ${desk.ladder.who} on call ${desk.ladder.calls} of the same list.`}</p>}
              <p>One load proves little. <a href="#parts">See 300 loads on What each part is worth</a>.</p>
            </> : <>
              <h2>{advice.headline}</h2>
              {advice.why.map((w) => <p key={w}>{w.replace(/\.$/, "")}.</p>)}
              {advice.approval.length > 0 && <div className="approval"><strong>✋ A person must approve</strong><ul>{advice.approval.map((a) => <li key={a}>{a}.</li>)}</ul></div>}
              {canTake && <p><button className={advised ? "main" : ""} disabled={!!busy} onClick={() => book({ who: state.replies[state.replies.length - 1].carrier.name, price: last.price! })}>
                {advice.kind === "book" ? `Book at ${usd(last.price!)}` : advised ? `${advice.approval.length ? "Approve and take" : "Take"} the ${usd(last.price!)} ask` : `Take the ${usd(last.price!)} ask anyway`}</button></p>}
              {canCall && <>
                <div className="row">
                  <label>Offer in $<input type="number" min="1" max="99999" step="1" value={offer} onChange={(e) => setOffer(e.target.value)} /></label>
                  <button className={advised || advice.kind === "settle" ? "" : "main"} disabled={!!busy || !valid} onClick={own ? openPaste : send}>
                    {busy ? `${busy}…` : own ? "I offered this: paste the reply" : advice.kind === "settle" ? "Send offer without settling it" : needsPerson ? "Approve and send offer" : "Send offer"}</button>
                </div>
                {!valid && <p className="small">Type a whole dollar amount from 1 to 99,999.</p>}
                {!own && <p className="small">Goes to the next carrier on the sample call list, who answers by their own lowest rate.</p>}
                {desk.next_offers.length > 1 && <p className="small">If nobody says yes: {desk.next_offers.slice(1).map(usd).join(", ")}. Chance to cover in time: {pct(desk.cover_chance)}.</p>}
              </>}
              {advice.kind === "missed" && <p>Give the load more time under <em>Change the load</em>, or press <em>Reset sample data</em>.</p>}
            </>}
          </section>

          <section>
            <h2>Is today an ordinary day on this lane?</h2>
            <div className="meter" role="img" aria-label={`Chance of an ordinary day ${pct(desk.ordinary)}, limit 50%`}>
              <i className={desk.ordinary < 0.5 ? "low" : ""} style={{ width: `${desk.ordinary * 100}%` }} /><b /></div>
            <p><strong>{pct(desk.ordinary)}.</strong> {desk.ordinary < 0.5
              ? "Today's replies do not fit the lane's history. The desk now goes by the replies, and a person approves each offer."
              : "Today's replies fit the lane's history, so the desk may send offers up to the buy limit by itself."}</p>
          </section>

          <section>
            <h2>Why this number</h2>
            <div className="scroll"><table className="why"><tbody>
              <tr><td>Going rate from {desk.log_rows} past offers</td><td>{usd(desk.lane_rate)}</td></tr>
              <tr><td>Going rate with today's replies<br /><span className="small">8 times in 10 it is between {usd(desk.band[0])} and {usd(desk.band[1])}</span></td><td>{usd(desk.rate)}</td></tr>
              <tr><td>Carriers called who have a truck</td><td>{pct(desk.truck_share)}</td></tr>
              {calling && suggested !== null && <tr className="strong"><td>Next offer from the desk</td><td>{usd(suggested)}</td></tr>}
              {calling && desk.lane_only_offer !== null && <tr><td>Next offer if today had to be an ordinary day</td><td>{usd(desk.lane_only_offer)}</td></tr>}
              {calling && desk.every_no_offer !== null && <tr><td>Next offer if “no truck” counted as “too low”</td><td>{usd(desk.every_no_offer)}</td></tr>}
            </tbody></table></div>
            <p className="small">The going rate is the rate that half the carriers with a truck would take.</p>
            <Chart desk={desk} offer={booked ? booked.price : calling ? suggested : advice.offer} />
          </section>
        </div>

        <div>
          <Replies state={state} desk={desk} busy={!!busy} change={change} />
          <section>
            <details ref={pasteBox} open={own}><summary>Paste a reply of your own</summary>
              {booked || advice.kind === "book" || !desk.calls_left ? <p>This load takes no more replies. Press <em>Reset sample data</em>, or change the load and clear its replies.</p> :
                <form onSubmit={(e) => { e.preventDefault(); void paste(); }}>
                  <label>What the carrier wrote<textarea ref={pasteText} required maxLength={700} rows={3} value={text} onChange={(e) => setText(e.target.value)} placeholder="Need 4 a mile, empty in Macon at 10" /></label>
                  <div className="row">
                    <label>You offered, in $<input type="number" min="1" max="99999" required value={offer} onChange={(e) => setOffer(e.target.value)} /></label>
                    <label>Carrier<input required maxLength={60} value={name} onChange={(e) => setName(e.target.value)} /></label>
                    <label>Authority, days old<input type="number" min="0" max="40000" required value={days} onChange={(e) => setDays(e.target.value)} /></label>
                    <label>Cargo insurance, $<input type="number" min="0" max="10000000" required value={cover} onChange={(e) => setCover(e.target.value)} /></label>
                  </div>
                  <button disabled={!!busy || !valid || !text.trim() || !name.trim()}>Read this reply</button>
                </form>}
            </details>
          </section>
          <section><LoadForm state={state} busy={!!busy} save={(s) => run("Working it out again", () => call<Answer>("/api/desk", s))} /></section>
        </div>
      </div>
    </>
  );
}
