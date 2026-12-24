"use client";
import { Fragment, useCallback, useEffect, useRef, useState } from "react";
import { ACCOUNTS } from "@/lib/audit";
import { date, daysBetween, usd, type Cover, type Line } from "@/lib/plan";
import type { CaseView, Detail } from "@/lib/workspace";
import { call, Refused } from "./api";

type Reply = Detail & { ended?: "settled" | "paused" | "cut" | null };
const DO: Record<Line["action"], string> = {
  keep: "Nothing to do", wait: "Confirm with the bank", pay: "Pay it", decline: "Decline it", cancel: "Cancel the order", stop: "Stop renewals", closed: "Closed",
};

export default function Case({ id, limit, lost }: { id: string; limit: number; lost: (m: string) => Promise<void> }) {
  const [d, setD] = useState<Reply | null>(null);
  const [picked, setPicked] = useState<Cover | null>(null);
  const [note, setNote] = useState("");
  const [cut, setCut] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [aside, setAside] = useState("");
  const [leaseEnds, setLeaseEnds] = useState(0);
  const [left, setLeft] = useState(0);
  const top = useRef<HTMLDivElement>(null);

  const show = useCallback((r: Reply) => {
    setD(r);
    setLeaseEnds(Date.now() + r.case.lease_left * 1000);
  }, []);
  const fail = useCallback(async (e: unknown) => {
    const { status, message } = e as Refused;
    if (status === 404) return lost(message);
    setError(message);
    if (status === 409) await call<Reply>(`/api/cases/${id}`).then(show, () => undefined);
  }, [id, lost, show]);
  useEffect(() => { call<Reply>(`/api/cases/${id}`).then(show, fail); }, [id, show, fail]);

  const running = d?.case.status === "running";
  useEffect(() => {
    if (!running) return;
    const tick = () => setLeft(Math.max(0, Math.ceil((leaseEnds - Date.now()) / 1000)));
    tick();
    const t = setInterval(tick, 250);
    return () => clearInterval(t);
  }, [running, leaseEnds]);

  // The answer stands above the buttons. On a phone it would otherwise be off the screen.
  const look = () => setTimeout(() => top.current?.scrollIntoView({ block: "start" }), 0);
  const act = async (b: Record<string, unknown>) => {
    setBusy(true); setError(""); setAside("");
    try { show(await call<Reply>(`/api/cases/${id}`, b)); setCut(false); } catch (e) { await fail(e); } finally { setBusy(false); look(); }
  };
  // The page keeps its old numbers on purpose: this is what a colleague's screen looks like when the family shops meanwhile.
  const spend = async () => {
    setBusy(true); setError(""); setAside("");
    try { await call(`/api/cases/${id}`, { action: "spend" }); setAside("The family just spent $25.00. This page still shows the numbers from before."); }
    catch (e) { await fail(e); look(); } finally { setBusy(false); }
  };

  if (!d) return <><p><a className="button" href="#">All cases</a></p><p className="soft">{error || "Loading the case..."}</p></>;
  const c = d.case, p = c.plan;
  // Until the reader picks one, the mark follows the suggestion, also when the case changes.
  const choice = p.choices.find((x) => x.id === picked) ?? p.choices.find((x) => x.advised);
  const cover = choice?.id ?? null;
  const askNote = Boolean(choice && choice.program > limit);
  const waits = c.status === "open" || c.status === "paused";
  return <>
    <p className="row"><a className="button" href="#">All cases</a>{busy && <span className="soft" role="status">Working...</span>}</p>
    <div ref={top} className="answer">{error && <p className="error" role="alert">{error}</p>}<Lead d={d} /></div>

    {running && <section className="hot">
      <h3>The worker stopped in the middle</h3>
      <p>The bank took the first payment, and the worker died before the desk wrote it down. {left > 0 ? "It could still be alive, so nobody may take over until its lease ends." : "Its lease has ended. A new worker asks the bank with the same key, so nothing is paid twice."}</p>
      <button className="main" disabled={busy || left > 0} onClick={() => act({ action: "resume" })}>{left > 0 ? `Wait ${left} s for the lease to end` : "Start a new worker"}</button>
    </section>}

    {waits && <section className={c.status === "paused" ? "hot" : ""}>
      <h3>{p.shortfall ? `Who covers the ${usd(p.shortfall)}?` : "Nothing to cover"}</h3>
      {c.status === "paused" && <p>What is done stays done. The rest waits for a new approval.</p>}
      <div className="choices">{p.choices.map((x) => <label key={x.id} className={cover === x.id ? "on" : ""}>
        <input type="radio" name="cover" checked={cover === x.id} onChange={() => setPicked(x.id)} />
        <span><b>{x.label}</b>{x.advised && <span className="tag settled">Suggested</span>}<br />Program {usd(x.program)}, family {usd(x.family)}. <span className="soft">{x.why}</span></span>
      </label>)}</div>
      {askNote && <label className="text">Reason, because the program pays more than {usd(limit)}
        <input value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} placeholder="For example: the notice came three weeks late" /></label>}
      <label className="check"><input type="checkbox" checked={cut} onChange={(e) => setCut(e.target.checked)} />
        <span>Pull the plug on the worker right after the bank accepts the first payment</span></label>
      <div className="row">
        <button className="main" disabled={busy} onClick={() => act({ action: "approve", version: c.version, cover, note: askNote ? note : "", cut })}>Approve and settle</button>
        <button disabled={busy} onClick={spend}>Let the family spend $25 now</button>
      </div>
      {aside && <p className="aside" role="status">{aside}</p>}
    </section>}

    <section>
      <h3>{c.status === "settled" ? "What was bought" : "What was bought, and what happens to it"}</h3>
      <Items c={c} />
    </section>
    {d.steps.length > 0 && <section>
      <h3>What the worker did</h3>
      <ol className="steps">{d.steps.map((s) => <li key={s.key}>{s.detail}</li>)}</ol>
    </section>}
    <Records d={d} />
  </>;
}

function Lead({ d }: { d: Reply }) {
  const c = d.case, p = c.plan;
  const late = daysBetween(c.left_on, c.notice_on);
  const choice = p.choices.find((x) => x.id === c.cover);
  const last = [...d.events].reverse().find((e) => e.who === "Vendor" || e.who === "Worker");
  const again = d.bank.filter((b) => b.repeated).length;
  const title = c.status === "settled" ? `${c.id} is settled. ${usd(p.back)} went back to the district.`
    : c.status === "paused" ? `${c.id} stopped. ${last?.what ?? ""}`
      : p.shortfall ? `${c.id}: ${usd(p.shortfall)} more was spent than earned.` : `${c.id}: the program earned enough to cover everything.`;
  const scale = Math.max(c.released, p.spent, 1);
  const w = (n: number) => `${(n / scale) * 100}%`;
  return <section className="lead">
    <h2>{title}</h2>
    <p>{c.program}. Left on {date(c.left_on)}, {p.earnedWhy.charAt(0).toLowerCase() + p.earnedWhy.slice(1)} The notice came on {date(c.notice_on)}, {late} {late === 1 ? "day" : "days"} later. {c.status === "open" && "The wallet still pays until someone approves a settlement."}</p>
    {c.status === "settled" && <p>{choice ? `The program paid ${usd(choice.program)} of the gap and the family is billed ${usd(choice.family)}. ` : ""}{again > 0 && `The bank was asked ${again === 1 ? "once" : `${again} times`} more for a payment it already had, and paid it only once.`}</p>}
    <div className="bars" role="img" aria-label={`Released ${usd(c.released)}, earned ${usd(p.earned)}, spent ${usd(p.spent)}, gap ${usd(p.shortfall)}`}>
      <div><span>Released</span><i><b className="all" style={{ width: w(c.released) }} /></i><em>{usd(c.released)}</em></div>
      <div><span>Earned</span><i><b className="earned" style={{ width: w(p.earned) }} /></i><em>{usd(p.earned)}</em></div>
      <div><span>Spent or promised</span><i><b className="earned" style={{ width: w(p.spent - p.shortfall) }} />{p.shortfall > 0 && <b className="gap" style={{ width: w(p.shortfall) }} />}</i><em>{usd(p.spent)}</em></div>
      {p.shortfall > 0 && <p><b className="key" /> Gap: <b>{usd(p.shortfall)}</b> spent, but not earned</p>}
      <p>Goes back to the district: <b>{usd(p.back)}</b></p>
    </div>
  </section>;
}

function Items({ c }: { c: CaseView }) {
  const marks = [{ on: c.left_on, text: `${date(c.left_on)}: the learner left` }, { on: c.notice_on, text: `${date(c.notice_on)}: the notice came` }];
  const rows = c.plan.lines;
  return <div className="box" tabIndex={0}><table className="cards"><thead><tr><th>Bought</th><th>What</th><th className="n">Amount</th><th>State</th><th>{c.status === "settled" ? "Result" : "What the desk does"}</th></tr></thead><tbody>
    {rows.map((l, k) => <Fragment key={l.id}>
      {marks.filter((m) => m.on <= l.bought_on && (k === 0 || m.on > rows[k - 1].bought_on)).map((m) => <tr key={m.text} className="mark"><td colSpan={5}>{m.text}</td></tr>)}
      <tr><td data-label="Bought">{date(l.bought_on)}</td><td data-label="What">{l.what}<small>{l.kind}</small></td><td data-label="Amount" className="n">{usd(l.amount)}</td>
        <td data-label="State">{l.state}</td><td className="wide">{c.status === "settled" ? <b>{l.counts ? "Counts as spent" : "Not part of the spending"}</b>
          : <><b>{DO[l.action]}</b><small>{l.why}{l.counts ? "" : " Not part of the spending."}</small></>}</td></tr>
    </Fragment>)}
    {marks.filter((m) => rows.every((l) => l.bought_on < m.on)).map((m) => <tr key={m.text} className="mark"><td colSpan={5}>{m.text}</td></tr>)}
  </tbody></table></div>;
}

function Records({ d }: { d: Reply }) {
  const [tab, setTab] = useState<"history" | "ledger" | "bank">("history");
  const time = (t: string) => new Date(t).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  return <section>
    <h3>Records</h3>
    <div className="row tabs">
      {([["history", "History"], ["ledger", "Every booking"], ["bank", "Bank requests"]] as const).map(([k, t]) => <button key={k} aria-pressed={tab === k} onClick={() => setTab(k)}>{t}</button>)}
      <a className="button" href={`/api/cases/${d.case.id}/audit`} download>Download the record</a>
    </div>
    {tab === "history" && <ul className="log">{[...d.events].reverse().map((e, k) => <li key={k}><time>{time(e.at)}</time><span><b>{e.who}.</b> {e.what}</span></li>)}</ul>}
    {tab === "ledger" && <>
      <div className="box" tabIndex={0}><table className="cards"><thead><tr><th>Booking</th><th>From</th><th>To</th><th className="n">Amount</th></tr></thead><tbody>
        {d.journals.map((j) => <tr key={j.id}><td>{j.memo}</td><td data-label="From">{ACCOUNTS[j.from]}</td><td data-label="To">{ACCOUNTS[j.to]}</td><td data-label="Amount" className="n">{usd(j.amount)}</td></tr>)}
      </tbody></table></div>
      <h4>Balances now</h4>
      <p className="soft">A minus marks where money came from. All balances together are zero.</p>
      <dl>{Object.entries(ACCOUNTS).filter(([k]) => k in d.balances).map(([k, t]) => <div key={k}><dt>{t}</dt><dd>{usd(d.balances[k])}</dd></div>)}</dl>
    </>}
    {tab === "bank" && (d.bank.length === 0 ? <p className="soft">The desk has not asked the bank for anything in this case.</p>
      : <ul className="log">{d.bank.map((b, k) => <li key={k}><span>Payment {b.payment}</span><span><b>{usd(b.amount)}</b> to the {b.payee}. {b.repeated ? <b className="again">Asked again with the same key. Not paid again.</b> : "Paid."} <small>key {b.key}</small></span></li>)}</ul>)}
    <ul className="checks">{d.checks.map((k) => <li key={k.name} className={k.ok ? "" : "bad"}>{k.ok ? "✓" : "✗ Failed:"} {k.name}</li>)}</ul>
  </section>;
}
