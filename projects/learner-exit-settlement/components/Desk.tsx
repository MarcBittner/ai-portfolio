"use client";
import { useCallback, useEffect, useState } from "react";
import { date, daysBetween, usd } from "@/lib/plan";
import type { CaseView } from "@/lib/workspace";
import { call, Refused } from "./api";
import Case from "./Case";
import OwnCase from "./OwnCase";

export interface Queue { limit: number; cases: CaseView[]; settled?: number }
const words = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;
const needs = (c: CaseView) => c.status !== "settled";
export const STATUS = { open: "Needs you", paused: "Stopped, needs you", running: "Worker stopped", settled: "Settled" };

export default function Desk() {
  const [queue, setQueue] = useState<Queue | null>(null);
  const [place, setPlace] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try { setQueue(await call<Queue>("/api/desk")); } catch (e) { setError((e as Error).message); }
  }, []);
  useEffect(() => {
    const read = () => { setPlace(window.location.hash.slice(1)); setError(""); void load(); window.scrollTo(0, 0); };
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, [load]);

  /** Gives back what went wrong, so that each form can say it where the reader is looking. */
  const change = async (b: unknown): Promise<string> => {
    setBusy(true); setError("");
    try { setQueue(await call<Queue>("/api/desk", b)); return ""; }
    catch (e) { if ((e as Refused).status === 404) await load(); return (e as Error).message; }
    finally { setBusy(false); }
  };
  const reset = async () => {
    const wrong = await change({ action: "reset" });
    if (wrong) setError(wrong); else window.location.hash = "";
  };
  const lost = useCallback(async (message: string) => { window.location.hash = ""; await load(); setTimeout(() => setError(message), 50); }, [load]);

  const own = place === "own";
  const open = /^L-\d{4}$/.test(place) ? place : "";
  return <main>
    <header>
      <div>
        <h1><a href="#">Learner exit settlement</a></h1>
        <p>For the person who closes learning wallets. A learner left in the middle of the term, and the notice came late. See what the program earned, decide who pays for what was bought since, and send the rest back to the district.</p>
      </div>
      <button disabled={busy} onClick={reset}>Reset sample data</button>
    </header>
    {error && <p className="error" role="alert">{error}</p>}
    {!queue ? (error ? <p><button className="main" onClick={() => { setError(""); void load(); }}>Try again</button></p> : <p className="soft">Loading the cases...</p>)
      : open ? <Case key={open} id={open} limit={queue.limit} lost={lost} />
        : own ? <OwnCase lost={lost} />
          : <List queue={queue} busy={busy} setLimit={(dollars) => change({ action: "limit", dollars })} />}
  </main>;
}

function List({ queue, busy, setLimit }: { queue: Queue; busy: boolean; setLimit: (d: string) => Promise<string> }) {
  const [wrong, setWrong] = useState("");
  const [limit, setText] = useState((queue.limit / 100).toFixed(2));
  useEffect(() => setText((queue.limit / 100).toFixed(2)), [queue.limit]);
  const waiting = queue.cases.filter(needs), done = queue.cases.filter((c) => !needs(c));
  const first = waiting.find((c) => c.status !== "open") ?? waiting[0];
  return <>
    <section className="lead">
      <h2>{words(queue.cases.length, "learner", "learners")} left. {done.length} settled. {waiting.length === 0 ? "None needs you." : `${words(waiting.length, "needs", "need")} you.`}</h2>
      <p>A case settles by itself when nothing is left to judge: no claim in review, a gap of at most {usd(queue.limit)}, and nothing in that gap bought after the notice.</p>
      <div className="row">{first && <a className="button main" href={`#${first.id}`}>Open {first.id}</a>}<a className="button" href="#own">Enter my own case</a></div>
    </section>
    <section>
      <h3>Cases</h3>
      <div className="box" tabIndex={0}><table className="cards"><thead><tr><th>Learner</th><th>Left</th><th>Notice came</th><th className="n">Earned</th><th className="n">Spent</th><th className="n">Gap</th><th>Status</th></tr></thead><tbody>
        {[...waiting, ...done].map((c) => <tr key={c.id}>
          <td><a href={`#${c.id}`}><b>{c.id}</b></a><small>{c.program}</small></td>
          <td data-label="Left">{date(c.left_on)}</td>
          <td data-label="Notice came">{date(c.notice_on)}<small>{words(daysBetween(c.left_on, c.notice_on), "day", "days")} later</small></td>
          <td data-label="Earned" className="n">{usd(c.plan.earned)}</td><td data-label="Spent" className="n">{usd(c.plan.spent)}</td>
          <td data-label="Gap" className="n">{c.plan.shortfall ? <b>{usd(c.plan.shortfall)}</b> : "none"}</td>
          <td className="wide"><span className={`tag ${c.status}`}>{STATUS[c.status]}</span><small>{needs(c) ? c.person : `${c.approved_by === "desk" ? "By itself" : "Approved by you"}. ${usd(c.plan.back)} went back.`}</small></td>
        </tr>)}
      </tbody></table></div>
    </section>
    <section>
      <h3>Settle without a person up to</h3>
      {wrong && <p className="error" role="alert">{wrong}</p>}
      <form className="row" onSubmit={(e) => { e.preventDefault(); void setLimit(limit).then(setWrong); }}>
        <label className="money">Largest gap in dollars<input inputMode="decimal" value={limit} onChange={(e) => setText(e.target.value)} /></label>
        <button disabled={busy}>Use this limit</button>
      </form>
      <p className="soft">Open cases that fit the new limit are settled at once. A claim in review waits for a person, whatever the limit. So does a gap with a purchase after the notice.
        {queue.settled !== undefined && <b> {words(queue.settled, "case", "cases")} settled just now.</b>}</p>
    </section>
  </>;
}
