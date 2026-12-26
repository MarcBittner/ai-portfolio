import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import type { Advice } from "./advice";
import { actionTask, actionText, briefs, changes, reordered, unchanged } from "./advice";
import { days, long, money } from "./dates";
import { approve, cause, current, name, slack } from "./engine";
import { Facts, NumberBox, OwnTables } from "./Facts";
import { SECOND_FAILURE, STORY_KIT, sample } from "./sample";
import { load, save } from "./store";
import { Timeline } from "./Timeline";
import type { Levers, Plan, Program } from "./types";

const LEVERS: [keyof Levers, string][] = [
  ["move", "Move kits between rooms"], ["air", "Use air freight"], ["crews", "Change crews and their order"],
  ["shift", "Commission at night"], ["hire", "Bring in an extra crew"]];

const missed = (x: Plan) => x.visits.filter((v) => v.late > 0);
const headline = (p: Program, x: Plan) => (missed(x).length === 0 ? `Spend ${money(x.spend)} and every room makes its date.`
  : `Spend ${money(x.spend)}. Give up ${list(missed(x).map((o) => `${name(p, o.venue)} (${days(o.late)} late)`))}. The other ${x.visits.length - missed(x).length} make their date.`);
const list = (xs: string[]) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);

function useAdvice(p: Program, on: boolean): { advice: Advice | null; failed: boolean } {
  const [got, setGot] = useState<{ p: Program; advice: Advice | null } | null>(null);
  useEffect(() => {
    if (!on) return;
    const w = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
    w.onmessage = (e: MessageEvent<Advice>) => setGot({ p, advice: e.data });
    w.onerror = () => setGot({ p, advice: null });
    w.postMessage(p);
    return () => w.terminate();
  }, [p, on]);
  const fresh = on && got?.p === p;
  return { advice: fresh ? got.advice : null, failed: fresh && !got.advice };
}

export function App() {
  const [saved, setSaved] = useState(load);
  const { program: p, sought } = saved;
  const [view, setView] = useState<"now" | "plan">("plan");
  const [room, setRoom] = useState("");
  const [note, setNote] = useState("");
  const [round, setRound] = useState(0);
  const [slip, setSlip] = useState({ kit: STORY_KIT, by: SECOND_FAILURE });
  const last = useRef<{ p: Program; plan: Plan | null } | null>(null);
  const [diff, setDiff] = useState<{ gone: string[]; fresh: string[]; from: string; to: string } | null>(null);
  const top = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLElement>(null);
  const tall = useRef(0);

  useEffect(() => save(saved), [saved]);
  const { advice, failed } = useAdvice(p, sought);
  const now = useMemo(() => current(p), [p]);
  // While a new plan is worked out its box keeps its height, so the rules below do not jump away under the finger.
  useLayoutEffect(() => { if (!sought) tall.current = 0; else if (advice && box.current) tall.current = box.current.offsetHeight; });

  // Compares the new advice with the advice before the last edit, so a changed rule shows its effect.
  useEffect(() => {
    if (!advice) return;
    const before = last.current;
    last.current = { p, plan: advice.plan };
    if (before && before.p !== p) {
      const say = (x: Plan | null) => (x ? money(x.total) : "no plan");
      setDiff({ ...changes(p, before.plan, advice.plan), from: say(before.plan), to: say(advice.plan) });
    }
  }, [advice, p]);

  const edit = (change: (q: Program) => void) => {
    const q = structuredClone(p);
    change(q);
    setNote("");
    setSaved({ program: q, sought });
  };
  const fresh = (program: Program, text: string) => {
    last.current = null;
    setDiff(null);
    setNote(text);
    setRoom("");
    setView("plan");
    setSaved({ program, sought: false });
    top.current?.scrollIntoView({ behavior: "smooth" });
  };

  const plan = advice?.plan ?? null;
  const shown = view === "plan" && plan ? plan : now;
  const lost = missed(now);
  const story = p.kits.find((k) => k.id === STORY_KIT);
  const kit = p.kits.find((k) => k.id === slip.kit) ?? p.kits[0];
  const same = plan && unchanged(now, plan);
  const watch = useMemo(() => slack(p, plan ?? now).slice(0, 5), [p, plan, now]);
  const letters = useMemo(() => (plan ? briefs(p, plan) : []), [p, plan]);
  const answer = !plan ? "" : !same ? headline(p, plan)
    : `Keep the plan you have. No change${advice?.noLimit ? " within your spending limit" : ""}${plan.proven ? " saves money." : " that saves money was found."}`;
  const held = list(p.venues.filter((v) => v.hold).map((v) => v.name));
  const refusal = advice?.complete ? `No plan keeps ${held} on time under your rules.` : `The search ran out of time and found no plan that keeps ${held} on time.`;
  const reorder = plan ? reordered(p, plan) : [];

  return (
    <main>
      <header ref={top}>
        <div><h1>Venue opening recovery desk</h1>
          <p>For the leader who answers for every venue install. Something slips, kits and crews are shared, and film dates do not move. Which openings do you save, and which one do you give up?</p></div>
        <div className="side"><span>Planning date <b>{long(p.today)}</b></span>
          <button onClick={() => { fresh(sample(), "Sample data is back."); setRound(round + 1); setSlip({ kit: STORY_KIT, by: SECOND_FAILURE }); }}>Reset sample data</button></div>
      </header>

      <section className={`alert${lost.length ? "" : " calm"}`} aria-live="polite">
        {note && <p className="note">{note}</p>}
        {!note && story?.state === "factory" && p.committed === 0 && <p><b>Motion seat set {STORY_KIT} failed its factory acceptance test.</b> The next test is on {long(story.date)}.</p>}
        <h2>{lost.length ? `If nothing changes, ${lost.length} of ${p.venues.length} rooms ${lost.length === 1 ? "misses its" : "miss their"} date. That costs ${money(now.loss)}.` : `All ${p.venues.length} rooms make their date.`}</h2>
        {lost.length > 0 && <ul>{lost.map((x) => <li key={x.venue}><b>{name(p, x.venue)}</b>, {days(x.late)} late: waits for {cause(p, now, x.venue)}</li>)}</ul>}
        <div className="buttons">
          {!sought && <button className="primary" onClick={() => { setNote(""); setView("plan"); setSaved({ program: p, sought: true }); }}>Find the cheapest recovery</button>}
          {p.committed > 0 && <span>Approved so far: <b>{money(p.committed)}</b></span>}
        </div>
      </section>

      {sought && (
        <section className="advice" ref={box} style={advice ? undefined : { minHeight: tall.current }}>
          {!advice && !failed && <p role="status">Working out the plans...</p>}
          {failed && <p className="bad" role="alert">The search stopped. Change an input or press Reset sample data.</p>}
          {advice && !plan && <div className="bad" role="alert"><b>{refusal}</b>{" "}
            {advice.noLimit ? `Without the spending limit it can be done for ${money(advice.noLimit.spend)}, at a total of ${money(advice.noLimit.total)}.` : "Release a held date, or allow more changes below."}</div>}
          {advice && plan && <>
            <h2>{answer}</h2>
            {diff && <p className="note">{diff.gone.length + diff.fresh.length === 0 ? `Your last change leaves the decisions as they are. Total ${diff.from} before, ${diff.to} now.`
              : `Your last change moved the advice from ${diff.from} to ${diff.to}. ${diff.gone.length ? `No longer: ${diff.gone.join("; ")}. ` : ""}${diff.fresh.length ? `New: ${diff.fresh.join("; ")}.` : ""}`}</p>}
            <div className="scroll"><table className="compare">
              <thead><tr><th>Choice</th><th>Dates missed</th><th>Total</th><th>Spend</th><th>Late openings</th></tr></thead>
              <tbody>{([["Change nothing", advice.now], ["Only pay for air freight", advice.airOnly], ["Recovery plan", plan]] as const).map(([t, x]) => (
                <tr key={t} className={x === plan ? "best" : ""}><th>{t}</th><td>{missed(x).length ? list(missed(x).map((o) => name(p, o.venue))) : "none"}</td><td><b>{money(x.total)}</b></td><td>{money(x.spend)}</td><td>{money(x.loss)}</td></tr>))}</tbody>
            </table></div>
            {plan.actions.length > 0 && <><h3>What you decide</h3>
              <div className="scroll"><table>
                <thead><tr><th>Decision</th><th>Cost</th><th>Best plan without it</th></tr></thead>
                <tbody>{plan.actions.map((a) => (
                  <tr key={a.id}><td>{actionText(p, a)}<small>{actionTask(p, a)}</small></td><td>{money(a.cost)}</td>
                    <td>{!(a.id in advice.worth) ? "not compared" : advice.worth[a.id] === null ? "none possible" : advice.worth[a.id] === 0 ? "another plan costs the same" : `costs ${money(advice.worth[a.id]!)} more`}</td></tr>))}</tbody>
              </table></div></>}
            {reorder.length > 0 && <p>Free of charge: {reorder.join("; ")}.</p>}
            {missed(plan).map((x) => x.venue in advice.holdPrice && <p key={x.venue}><b>Why {name(p, x.venue)} is given up:</b>{" "}
              {advice.holdPrice[x.venue] === null ? "no plan under your rules opens it on time." : `the cheapest plan that opens it on time costs ${money(advice.holdPrice[x.venue]!)} more in total.`}</p>)}
            {advice.noLimit && <p className="ask"><b>Worth asking for:</b> {money(advice.noLimit.spend - plan.spend)} more to spend cuts the total from {money(plan.total)} to {money(advice.noLimit.total)}.</p>}
            <p className="small">{plan.proven ? "The search tried or ruled out every combination, so no cheaper plan exists under these rules." : "This is the best plan found in the time allowed. A cheaper one may exist."}</p>
            <div className="buttons">
              {same ? <button onClick={() => fresh(p, "Nothing to approve: the plan stays as it is.")}>Keep the plan</button>
                : <button className="primary" onClick={() => fresh(approve(p, plan), `Approved. ${money(plan.spend)} is committed and every later plan starts from here. Now let something slip below.`)}>Approve this plan</button>}
              <button onClick={() => setView(view === "plan" ? "now" : "plan")}>{view === "plan" ? "Show the plan without changes" : "Show the recovery plan"}</button>
            </div>
          </>}
        </section>
      )}

      <section>
        <h2>{shown === now ? "Openings as the plan stands today" : "Openings with the recovery plan"}</h2>
        <p className="small">Press a room to see what sets its date.</p>
        <Timeline p={p} plan={shown} open={room} onOpen={setRoom} onHold={(id, on) => edit((q) => { q.venues.find((v) => v.id === id)!.hold = on; })} />
      </section>

      <section>
        <h2>Your rules</h2>
        <p className="note" role="status">{!sought ? "Set these first if you like. They count when you press Find the cheapest recovery."
          : !advice ? (failed ? "The search stopped." : "Working out the plans...") : <><b>The advice now:</b> {plan ? `${answer} Total ${money(plan.total)}.` : refusal}{" "}
            <button className="link" onClick={() => box.current?.scrollIntoView({ behavior: "smooth" })}>Go to the plan</button></>}</p>
        <div className="rules">
          <fieldset><legend>Changes the plan may use</legend>
            {LEVERS.map(([k, t]) => <label className="check" key={k}><input type="checkbox" checked={p.levers[k]} onChange={(e) => edit((q) => { q.levers[k] = e.target.checked; })} /> {t}</label>)}</fieldset>
          <fieldset><legend>Dates you have promised</legend>
            {p.venues.map((v, i) => <label className="check" key={v.id}><input type="checkbox" checked={v.hold} onChange={(e) => edit((q) => { q.venues[i].hold = e.target.checked; })} /> Hold {v.name}</label>)}</fieldset>
          <fieldset><legend>What you may spend now</legend>
            <label className="check"><input type="checkbox" checked={p.limit === null} onChange={(e) => edit((q) => { q.limit = e.target.checked ? null : 250_000; })} /> No limit</label>
            {p.limit !== null && <label>Spending limit, $ <NumberBox label="Spending limit" value={p.limit} max={999_999_999} set={(n) => edit((q) => { q.limit = n; })} /></label>}</fieldset>
        </div>
      </section>

      <section>
        <h2>When a date slips</h2>
        <p>A second failed test or a late ship: slip one kit, then find the next recovery.</p>
        <div className="buttons">
          <label>Kit <select value={kit.id} onChange={(e) => setSlip({ ...slip, kit: e.target.value })}>{p.kits.map((k) => <option key={k.id} value={k.id}>{k.id}{k.venue ? `, ${k.venue}` : ", spare"}</option>)}</select></label>
          <label>Days <NumberBox label="Days it slips" value={slip.by} min={1} max={120} set={(n) => setSlip({ ...slip, by: n })} /></label>
          <button className="primary" onClick={(e) => {
            if (e.detail > 1) return; // the second half of a double click
            const q = structuredClone(p);
            const k = q.kits.find((x) => x.id === kit.id)!;
            k.date = Math.max(k.date, q.today) + slip.by;
            fresh(q, `${k.id} ${k.state === "factory" ? "passes its factory test" : "can be on site"} ${days(slip.by)} later than planned, on ${long(k.date)}.`);
          }}>Apply the slip</button>
        </div>
        <h3>Dates with the fewest days to spare {plan ? "in the recovery plan" : "in today's plan"}</h3>
        {watch.length === 0 ? <p>No date costs more within 45 days of slipping.</p> :
          <div className="scroll"><table><thead><tr><th>Call about</th><th>Days to spare</th><th>One day more costs</th><th>Room hit</th></tr></thead>
            <tbody>{watch.map((w) => <tr key={w.what}><td>{w.what}</td><td>{w.days}</td><td>{money(w.cost)}</td><td>{list(w.hits.map((h) => name(p, h)))}</td></tr>)}</tbody></table></div>}
      </section>

      {plan && !same && <section>
        <h2>Messages for this plan</h2>
        <p className="small">Filled in from the plan. Nothing is sent.</p>
        <div className="letters">{letters.map((b) => <Letter key={b.to} to={b.to} text={b.text} />)}</div>
      </section>}

      <details><summary>Change the facts</summary><Facts p={p} edit={edit} /></details>
      <details key={round}><summary>Use your own tables</summary><OwnTables p={p} load={(q) => { fresh(q, "Your tables are loaded."); }} /></details>
      <footer>All rooms, films, kits, crews and prices are invented. Days are calendar days. Your changes stay in this browser.</footer>
    </main>
  );
}

function Letter({ to, text }: { to: string; text: string }) {
  const [said, setSaid] = useState("Copy");
  return (
    <article><h3>{to}</h3><pre>{text}</pre>
      <button onClick={() => {
        // The clipboard is missing on plain http and may be refused.
        Promise.resolve(navigator.clipboard?.writeText(text) ?? Promise.reject(new Error("no clipboard")))
          .then(() => setSaid("Copied"), () => setSaid("Select the text to copy it"));
        setTimeout(() => setSaid("Copy"), 2500);
      }}>{said}</button></article>
  );
}
