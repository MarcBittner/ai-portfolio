import { useEffect, useRef, useState } from "react";
import { cash, type Decisions, feesLost, isPast, MAX_BRIEF, monthName, type Question, SAMPLES, type Use } from "../shared/brief";
import type { Act } from "./App";
import type { Answer } from "./api";

const USE: Record<Use, string> = {
  page: "On the page", price: "Price", units: "How many", bonus: "Extra for the first", ship: "Shipping date", phone: "Needs your answer", note: "Note to you, not on the page",
};

export function Draft({ d, act, busy }: { d: Answer; act: Act; busy: string }) {
  const { idea } = d;
  const [text, setText] = useState(idea.brief);
  const sent = useRef(idea.brief);
  useEffect(() => {
    if (text === sent.current) return;
    const wait = setTimeout(() => {
      sent.current = text;
      void act("brief", { brief: text });
    }, 300);
    return () => clearTimeout(wait);
  }, [text, act]);

  const { facts, open } = idea;
  const asked: Question[] = [];
  if (facts.price !== null && facts.units === null) asked.push("units");
  if (facts.price !== null && !facts.ship) asked.push("ship");
  if (facts.price !== null) asked.push("charge");
  if (facts.wantsPhone) asked.push("phone");
  const pending = text !== idea.brief || busy === "brief";
  const ready = !open.length && !!facts.name && !pending;
  return (
    <>
      <h1>Turn a founder's brief into a live order page, and take it down cleanly if it flops.</h1>
      <p className="intro">For the engineer who builds a founder's ideas. Putting a page up is half the job. When an idea flops, buyers need their money back, a message, and their details erased. This tool does both halves.</p>
      <p className="next">
        <a href={facts.name ? "#open" : "#brief"}>{!facts.name ? "Start with a first line in the brief" : open.length ? `Answer ${open.length} ${open.length === 1 ? "question" : "questions"}, then put it live` : "Everything is answered. Put it live"}</a>
        <a className="jump" href="#page">See the page it makes</a>
      </p>
      <section>
        <div className="split">
          <h2><label htmlFor="brief">The brief</label></h2>
          <div className="picks">{SAMPLES.map((s) => <button key={s.label} className="quiet" onClick={() => setText(s.text)}>{s.label}</button>)}</div>
        </div>
        <textarea id="brief" rows={7} maxLength={MAX_BRIEF} value={text} onChange={(e) => setText(e.target.value)} placeholder="What is it? What does it cost? When does it ship?" />
        <ul className="uses" aria-label="What each line is used for">
          {facts.lines.map((l, i) => (
            <li key={i}><span>{l.text}</span>{l.uses.map((u) => <em key={u} className={u}>{USE[u]}</em>)}</li>
          ))}
        </ul>
        <div className="split">
          <p className="fine">{idea.copy.source === "model" ? <b>Copy by a language model. </b> : <b>Copy in the brief's own words. </b>}{idea.copy.note}</p>
          <button className="quiet" disabled={!!busy || pending || !facts.name} onClick={() => act("copy")}>{busy === "copy" ? "Writing..." : "Write the copy with AI"}</button>
        </div>
      </section>
      {asked.length > 0 && (
        <section id={open.length ? "open" : undefined}>
          <h2>What the brief does not say</h2>
          {asked.map((q) => <Ask key={q} q={q} d={d} act={act} open={open.includes(q)} />)}
        </section>
      )}
      <div className="launch" id={open.length ? undefined : "open"}>
        <button className="main" disabled={!ready || !!busy} onClick={() => act("live")}>Put it live</button>
        <p className="fine">
          {!facts.name ? "The first line of the brief becomes the headline." : open.length ? `${open.length === 1 ? "One answer is" : `${open.length} answers are`} still missing.` : "Everything it needs is there. The page gets its own address."}
        </p>
      </div>
    </>
  );
}

function Ask({ q, d, act, open }: { q: Question; d: Answer; act: Act; open: boolean }) {
  const { facts, decisions, settings } = d.idea;
  const set = (x: Decisions) => act("decide", x);
  const [units, setUnits] = useState(String(decisions.units ?? ""));
  const [ship, setShip] = useState(decisions.ship ?? "");
  const n = Number(units);
  const good = /^\d+$/.test(units.trim()) && n >= 1 && n <= 1_000_000;
  const month = /^20\d\d-(0[1-9]|1[0-2])$/.test(ship) && !isPast(ship, new Date());
  const price = facts.price ?? 0;
  if (q === "units")
    return (
      <form className={`ask ${open ? "" : "ok"}`} onSubmit={(e) => { e.preventDefault(); if (good) void set({ units: n }); }}>
        <h3>How many can you make?</h3>
        <p>The page stops selling at this number, even when two people press at once.{facts.bonus && ` The brief promises ${facts.bonus.what} to the first ${facts.bonus.count.toLocaleString("en-US")}.`}</p>
        <div className="answers">
          <input aria-label="How many can you make" inputMode="numeric" value={units} maxLength={7} placeholder="2000" onChange={(e) => setUnits(e.target.value)} />
          <button disabled={!good || n === decisions.units}>{decisions.units ? (n === decisions.units ? "Set" : "Change it") : "Set the number"}</button>
          {units && !good && <span className="bad">A whole number from 1 to 1,000,000.</span>}
        </div>
        {!!decisions.units && !!facts.bonus && decisions.units < facts.bonus.count && <p className="bad">That is fewer than the {facts.bonus.count.toLocaleString("en-US")} who were promised {facts.bonus.what}. Every buyer would get it.</p>}
      </form>
    );
  if (q === "ship")
    return (
      <form className={`ask ${open ? "" : "ok"}`} onSubmit={(e) => { e.preventDefault(); if (month) void set({ ship }); }}>
        <h3>When does it ship?</h3>
        <p>People who pay before they can have it need a date.</p>
        <div className="answers">
          <input type="month" aria-label="Shipping month, year and month" placeholder="2027-03" value={ship} maxLength={7} onChange={(e) => setShip(e.target.value)} />
          <button disabled={!month || ship === decisions.ship}>{decisions.ship ? (ship === decisions.ship ? "Set" : "Change it") : "Set the month"}</button>
          {ship && !month && <span className="bad">This month or a later one, written like 2027-03.</span>}
        </div>
      </form>
    );
  if (q === "charge") {
    const many = settings.units ?? 100;
    return (
      <div className={`ask ${open ? "" : "ok"}`}>
        <h3>When do you take the money?</h3>
        <div className="two">
          <button aria-pressed={decisions.charge === "ship"} onClick={() => set({ charge: "ship" })}>
            <b>When it ships</b>
            <span>Dropping the idea costs nothing, because nothing was charged. Some cards will no longer work{settings.ship ? ` in ${monthName(settings.ship)}` : " by then"}.</span>
          </button>
          <button aria-pressed={decisions.charge === "now"} onClick={() => set({ charge: "now" })}>
            <b>Today</b>
            <span>The money pays for making it. If you drop it after {many.toLocaleString("en-US")} orders, you send back {cash(price * many, facts.sign)} and lose {cash(feesLost(price, many, "now"), facts.sign)} in card fees, counted as 2.9% and 30 cents an order.</span>
          </button>
        </div>
      </div>
    );
  }
  return (
    <div className={`ask ${open ? "" : "ok"}`}>
      <h3>Do you need phone numbers?</h3>
      <p>The brief asks for them but gives no use. Every extra field is one more thing to protect and to erase.</p>
      <div className="two">
        <button aria-pressed={decisions.phone === "no"} onClick={() => set({ phone: "no" })}><b>Leave it out</b><span>The page asks for a name and an email.</span></button>
        <button aria-pressed={decisions.phone === "optional"} onClick={() => set({ phone: "optional" })}><b>Ask, but let people skip it</b><span>The number goes to the CRM and to no other system.</span></button>
      </div>
    </div>
  );
}
