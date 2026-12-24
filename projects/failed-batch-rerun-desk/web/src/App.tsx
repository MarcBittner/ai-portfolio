import { useMemo, useState } from "react";
import { Faults } from "./Faults";
import { Load } from "./Load";
import { SetupPanel } from "./Setup";
import { type State, type Summary, after, compare, rerunCsv, summary } from "./core/flow";
import { ReadError, readOthers, readRows } from "./core/read";
import { type Mishap, lanesAt } from "./core/run";
import { OTHERS, SAMPLE, SETUP } from "./core/sample";
import { clock } from "./core/time";
import { atRisk, foundIn, lookupSql } from "./core/triage";
import type { Setup } from "./core/types";
import { count, money, named, num, records } from "./text";

type World = { state: State; setup: Setup; others: string; log: string[]; ran: "" | "done" | "cut" | "signin" };
/** A few lines of the sample, one of each important kind, as a pattern for the reader's own. */
const EXAMPLE = (() => {
  const [head, ...lines] = SAMPLE.csv.trim().split("\n");
  const pick = (...words: string[]) => lines.find((l) => words.every((w) => l.includes(w))) ?? "";
  return [head, pick(",customer,"), pick(",salesorder,", "INVALID_KEY"), pick(",salesorder,", "TIMEOUT"), pick(",customerpayment,", "TIMEOUT"), pick("USER_ERROR")].join("\n") + "\n";
})();
const KEY = "failed-batch-rerun-desk";
const fresh = (): World => ({ setup: { ...SETUP, others: readOthers(OTHERS) }, others: OTHERS, log: [], ran: "",
  state: { rows: readRows(SAMPLE.csv), found: [], asked: [], saved: SAMPLE.saved, start: SETUP.start, closed: [] } });
const load = (): World => { try { const w = JSON.parse(sessionStorage.getItem(KEY) ?? "null"); if (w?.state?.rows && w.setup?.others) return w; } catch { /* start with the sample */ } return fresh(); };

export function App() {
  const [world, setWorld] = useState(load);
  const [mishap, setMishap] = useState<Mishap>("none");
  const [own, setOwn] = useState(false);
  const [draft, setDraft] = useState("");
  const [ownStart, setOwnStart] = useState("06:05");
  const [error, setError] = useState("");
  const [pasted, setPasted] = useState("");
  const [said, setSaid] = useState("");
  const { state, setup } = world;
  const c = useMemo(() => compare(state, setup), [state, setup]);
  const keep = (w: World) => { setWorld(w); setSaid(""); try { sessionStorage.setItem(KEY, JSON.stringify(w)); } catch { /* too large to keep: the page still works */ } };
  const say = (w: Partial<World>, line: string) => keep({ ...world, ...w, log: [line, ...world.log] });
  const reset = () => { keep(fresh()); setOwn(false); setMishap("none"); setError(""); setPasted(""); };

  const sample = !!state.saved, items = c.items;
  const pick = (a: string) => items.filter((i) => i.action === a);
  const send = pick("send"), unclear = pick("lookup"), done = pick("done"), person = pick("person"), held = pick("held");
  const plan = summary(items, c.plan), all = summary(items, c.all), risk = atRisk(items);
  const twice = items.filter((i) => c.all.outcome.get(i.key) === "twice");
  const sql = useMemo(() => lookupSql(items), [items]);
  const until = Math.max(c.plan.end, c.all.end) + 60;

  const settle = (found: Set<string>) => {
    const hit = unclear.filter((i) => found.has(i.key)).length;
    say({ state: { ...state, asked: [...state.asked, ...unclear.map((i) => i.key)], found: [...state.found, ...found] } },
      `Looked up ${num(unclear.length)}: ${num(hit)} found in NetSuite, ${num(unclear.length - hit)} not found.`);
    setPasted("");
  };
  const practice = () => {
    const r = compare(state, setup, mishap), s = summary(r.items, r.plan), next = after(state, r.items, r.plan);
    const line = r.plan.stopped === "cut" ? `Line cut at ${clock(s.end)}: ${num(s.in)} are in, ${num(s.unknown)} got no answer, ${num(s.waiting)} were not sent. The plan goes on at ${clock(next.start)}, after a new lookup.`
      : r.plan.stopped === "signin" ? "The test call was refused, so the run stopped after one call. Renew the token, then run again."
      : `Run finished at ${clock(s.end)}: ${num(s.in)} are in, ${num(s.twice)} twice, ${count(s.refused, "call")} refused.`;
    say({ state: r.plan.stopped === "signin" ? { ...next, start: state.start } : next, ran: r.plan.stopped ?? "done" }, line);
    setMishap("none");
  };
  const readOwn = () => {
    try {
      const rows = readRows(draft), start = /^\d{1,2}:\d\d$/.test(ownStart) ? Number(ownStart.split(":")[0]) * 3600 + Number(ownStart.split(":")[1]) * 60 : SETUP.start;
      keep({ ...world, log: [], ran: "", setup: { ...setup, start }, state: { rows, found: [], asked: [], saved: null, start, closed: [] } });
      setOwn(false); setError("");
    } catch (e) { setError(e instanceof ReadError ? `Line ${e.line}: ${e.message}` : "This text cannot be read."); }
  };
  const save = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([rerunCsv(items, c.at)], { type: "text/csv" })); a.download = "rerun-list.csv"; a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  const copy = async () => { try { await navigator.clipboard.writeText(sql.join(";\n")); setSaid("Query copied."); } catch { setSaid("This browser does not allow copying. Select the text instead."); } };

  const title = world.ran === "done" && !send.length && !unclear.length ? `The batch is in, and nothing is booked twice.${person.length ? ` ${count(person.length, "record needs", "records need")} a person.` : ""}`
    : world.ran === "cut" ? `The line was cut. ${num(unclear.length + send.length)} records are still to do.`
    : twice.length ? `${num(items.length)} records failed. Resubmitting them all ${sample ? "books" : "could book"} ${sample ? "" : "up to "}${named(twice)} twice.`
    : `${count(items.length, "record")} failed. ${num(send.length)} can be sent again.`;
  const free = lanesAt(setup, state.start);
  const keyless = [...new Set(items.filter((i) => !i.keySent).map((i) => i.record))];
  const late = (t: number | null) => t !== null && t > setup.cutoff;
  const by = (s: Summary) => (s.firstDone === null ? "not all" : clock(s.firstDone));
  const wanted = items.some((i) => i.record === setup.first && (i.action === "send" || i.action === "lookup"));

  return (
    <>
      <header>
        <strong>Failed batch rerun desk</strong><span>Oracle Integration Cloud to NetSuite</span>
        <div className="row"><button onClick={() => { setOwn(!own); setError(""); if (!draft) setDraft(EXAMPLE); }}>Use your own failures</button>
          <button onClick={reset}>Reset sample data</button></div>
      </header>
      <main>
        <section className="lead">
          <h1>{title}</h1>
          <p>For the integration developer on the morning after a batch broke. The desk reads the failed instances, finds what is safe to send again,
            and plans a rerun that stays inside the account's call limit.</p>
        </section>

        {own && <section className="own">
          <h2>Use your own failures</h2>
          <p>One line for each failed instance. The text stays in this browser: nothing is uploaded. <b>key_sent</b> says if the flow sends your key as the external ID.</p>
          <label htmlFor="own">Failed instances as CSV</label>
          <textarea id="own" rows={9} spellCheck={false} value={draft} onChange={(e) => setDraft(e.target.value)} />
          <div className="row"><input type="file" accept=".csv,text/csv" aria-label="Read a CSV file" onChange={async (e) => { const f = e.target.files?.[0]; if (f) setDraft(await f.text()); }} />
            <label className="field inline"><span>Rerun starts at</span><input type="time" value={ownStart} onChange={(e) => setOwnStart(e.target.value)} /></label></div>
          {error && <p className="bad" role="alert">{error}</p>}
          <div className="row"><button className="go" onClick={readOwn}>Sort these failures</button><button onClick={() => setOwn(false)}>Close</button></div>
        </section>}

        <section className="steps" aria-label="What to do now">
          <div className={unclear.length ? "step now" : "step"}>
            <h2>1. Look up</h2>
            {unclear.length ? <>
              <p>{count(unclear.length, "call")} got no answer. {risk.length > 0 && <>Of these, {named(risk)} {risk.length === 1 ? "carries" : "carry"} no external ID, so NetSuite cannot refuse a second copy.</>}</p>
              {sample ? <button className="go" onClick={() => settle(new Set(state.saved!.filter((k) => unclear.some((i) => i.key === k))))}>Look up {num(unclear.length)} records</button>
                : <><label htmlFor="res">Result of the query</label><textarea id="res" rows={3} value={pasted} onChange={(e) => setPasted(e.target.value)} placeholder="Paste the rows here. Empty means none was found." />
                  <button className="go" onClick={() => settle(foundIn(pasted, items))}>Use this result</button></>}
              <details><summary>The SuiteQL</summary><pre tabIndex={0}>{sql.join(";\n")}</pre><button onClick={() => void copy()}>Copy the query</button><p role="status" className="note">{said}</p></details>
            </> : <p>No answer is open. {done.length > 0 && <>{count(done.length, "record is", "records are")} already in NetSuite and will not be sent.</>}</p>}
          </div>
          <div className={!unclear.length && send.length ? "step now" : "step"}>
            <h2>2. Run the plan</h2>
            <p>{send.length ? <>Sends {num(send.length)}, at most {num(free)} at once, parents first.{(unclear.length > 0 || held.length > 0) && ` Holds back ${num(unclear.length + held.length)}.`}</> : "Nothing is left to send."}</p>
            <label className="field"><span>What goes wrong</span><select value={mishap} onChange={(e) => setMishap(e.target.value as Mishap)}>
              <option value="none">Nothing</option><option value="cut">The line is cut halfway</option><option value="signin">Sign-in is refused again</option></select></label>
            <button className={unclear.length ? "" : "go"} disabled={!send.length || free === 0} onClick={practice}>Run it in the practice account</button>
          </div>
          <div className="step">
            <h2>3. Take it along</h2>
            <p>The rerun list has the order, the lane and the instance of each record to send.</p>
            <button disabled={!send.length} onClick={save}>Download the rerun list</button>
          </div>
        </section>
        {world.log.length > 0 && <ol className="log" aria-live="polite">{world.log.map((l, i) => <li key={world.log.length - i}>{l}</li>)}</ol>}

        {(send.length > 0 || unclear.length > 0) && <section>
          <h2>Resubmit all, or follow the plan</h2>
          <p>Both were played against a practice account with the same limit and the same other integrations.
            {!sample && " Nobody knows which lost calls were saved, so the worst is assumed: all of them were."}</p>
          <div className="scroll"><table className="versus">
            <thead><tr><th /><th>Resubmit all, {count(c.all.rounds, "time")}</th><th>The plan, once</th></tr></thead>
            <tbody>
              <tr><th>Booked twice</th><td className={all.twice ? "worse" : ""}>{num(all.twice)}{all.twiceAmount > 0 && <small> worth {money(all.twiceAmount)}</small>}</td><td>{num(plan.twice)}</td></tr>
              <tr><th>Calls of other integrations refused</th><td className={all.othersRefused ? "worse" : ""}>{num(all.othersRefused)}</td><td>{num(plan.othersRefused)}</td></tr>
              <tr><th>Calls used</th><td>{num(all.calls)}<small> for {num(all.in + all.twice)} saved</small></td><td>{num(plan.calls)}<small> for {num(plan.in)} saved</small></td></tr>
              {wanted && <tr><th>All {records(setup.first)} in, cut-off {clock(setup.cutoff)}</th><td className={all.firstDone === null || late(all.firstDone) ? "worse" : ""}>{by(all)}</td>
                <td className={late(plan.firstDone) ? "worse" : ""}>{by(plan)}{unclear.some((i) => i.record === setup.first) && <small> without the unclear ones</small>}</td></tr>}
              <tr><th>Last call ends</th><td>{clock(all.end)}</td><td>{clock(plan.end)}</td></tr>
            </tbody>
          </table></div>
          <ul className="legend"><li><i className="ours" />This batch</li><li><i className="others" />Other integrations</li><li><i className="limit" />Account limit</li></ul>
          <div className="two">
            <Load title="Resubmit all: open calls" result={c.all} setup={c.at} until={until} />
            <Load title="The plan: open calls" result={c.plan} setup={c.at} until={until} />
          </div>
          <p className="note">Resubmit all means {num(setup.naive)} calls at once in the old order, pressed again a minute after each run for what failed, until a run adds nothing.</p>
        </section>}

        <Faults items={items} />
        <SetupPanel setup={setup} others={world.others} start={state.start} onSetup={(s, others) => keep({ ...world, setup: s, others })} />

        <section>
          <h2>Change in the flow, so that it does not come back</h2>
          <ul className="plain">
            <li>Set the parallel for-each to what is free at that hour: <b>{num(free)}</b> at {clock(state.start)}, not {num(setup.naive)}. The limit counts all integrations of the account together.</li>
            {keyless.length > 0 && <li>Send your key as the external ID for {keyless.map(records).join(" and ")}. NetSuite then refuses a second copy by itself.</li>}
            <li>Group the calls by order, and send customers, orders, fulfillments, invoices and payments in that sequence.</li>
          </ul>
        </section>
        <footer>All customers, orders and amounts are invented. NetSuite is played by this page: no call leaves your browser.</footer>
      </main>
    </>
  );
}
