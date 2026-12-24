import { useEffect, useRef, useState } from "react";
import type { Shared } from "./App";
import { PreviewBox, useTrial } from "./PreviewBox";
import type { Cause, Decision, Question, RightRefusal } from "./types";
import { day, headline, many, number, plusDays } from "./view";

export function Steps({ title, decision, open, shut }: { title: string; decision: Decision; open: string; shut: string }) {
  return (
    <div className="answer">
      <h4>{title}: <span className={decision.open ? "yes" : "no"}>{decision.open ? open : shut}</span></h4>
      <ol>{decision.steps.map((s, i) => <li key={i}><b>{s.ask}</b> {s.say}</li>)}</ol>
    </div>
  );
}

export function DeskScreen(props: Shared & { check: (q: Question) => void }) {
  const { state } = props;
  const [picked, setPicked] = useState<string>();
  const [time, setTime] = useState<RightRefusal>();
  const { trial, busy, run, clear } = useTrial(props);
  useEffect(() => { setPicked(undefined); setTime(undefined); }, [state.stamp]);
  const panel = useRef<HTMLDivElement>(null);
  // On a phone the case sits below the list, so a tap on the list would otherwise seem to do nothing.
  const show = () => { if (window.innerWidth <= 900) panel.current?.scrollIntoView({ behavior: "smooth" }); };
  const cause = state.causes.find((c) => c.id === picked) ?? state.causes[0];

  return (
    <>
      <p className="purpose">For the team that runs a journal site: see why paying readers are refused, and test each repair on the logged week before it goes live. The sample data is invented.</p>
      <h1>{headline(state)}</h1>
      <p className="lead">
        {state.totals.leaked > 0 && <>{many(state.totals.leaked, "other read", "other reads")} went out that nobody paid for. </>}
        This is the reading log of {day(state.from)} to {day(state.to)}, replayed against version {state.version} of the access table and compared with the signed agreements.
      </p>
      {state.linesReplayed === state.logLines
        ? <p className="soft">The replay gives the same answer as the site did in all {number(state.logLines)} log lines.</p>
        : <div className="note warn"><p>The replay differs from the site's own log in {state.logLines - state.linesReplayed} of {number(state.logLines)} lines. Until that is explained, do not trust a preview.</p><ul>{state.mismatches.map((m) => <li key={m}>{m}</li>)}</ul></div>}

      <div className="desk">
        <div className="side">
          <h2>What has to be repaired</h2>
          {state.causes.length > 0 && <p className="soft">Pick a cause. Then press Preview on a repair to see whom it helps and whom it harms.</p>}
          {state.causes.length === 0 && <p>Nothing. {state.wrongStretches === 0
            ? "The desk also tried every library with every title and issue date. No answer differs from the agreements."
            : `But ${many(state.wrongStretches, "stretch", "stretches")} of issues would still get a wrong answer once somebody reads them.`}</p>}
          <ul className="causes">
            {state.causes.map((c) => (
              <li key={c.id}>
                <button aria-pressed={c === cause && !time} onClick={() => { setPicked(c.id); setTime(undefined); clear(); show(); }}>
                  <span className="count">{number(c.lockedOut + c.leaked)}</span>
                  <span><b>{c.headline}</b><small>{[c.lockedOut > 0 && `${number(c.lockedOut)} turned away`, c.leaked > 0 && `${number(c.leaked)} unpaid`].filter(Boolean).join(", ")} · {c.who.join(", ")}</small></span>
                </button>
              </li>
            ))}
          </ul>
        </div>
        <div className="rest">
          {state.rightRefusals.length > 0 && <>
            <h2>Refused, and rightly so</h2>
            <ul className="refusals">
              {state.rightRefusals.map((r) => (
                <li key={r.who}><b>{r.who}</b>, {many(r.reads, "read")}. {r.why}
                  {r.rowId && <button className="link" onClick={() => { setTime(r); clear(); show(); }}>Give more time</button>}</li>
              ))}
            </ul>
          </>}
        </div>
        <div className="case" ref={panel}>
          {time ? <MoreTime key={time.who} library={time} from={state.to} busy={busy} run={run} />
            : cause && <Case key={cause.id} cause={cause} busy={busy} run={run} tried={trial?.change} check={props.check} />}
          {busy && <p>Replaying the week with this change.</p>}
          {trial && <PreviewBox {...props} trial={trial} />}
        </div>
      </div>
    </>
  );
}

type Run = ReturnType<typeof useTrial>["run"];

function Case({ cause, busy, run, tried, check }: { cause: Cause; busy: boolean; run: Run; tried?: unknown; check: (q: Question) => void }) {
  const [typed, setTyped] = useState("");
  const { read, title, reader, live, owed } = cause.example;
  const library = cause.fixes[0]?.change.customer;
  return (
    <>
      <h2>{cause.headline}</h2>
      <p>{cause.explain}</p>
      <div className="example">
        <p><b>For example:</b> {many(read.count, "read")} from {read.address} ({reader}) on {day(read.date)}, for {title}, issue of {day(read.issued)}.{" "}
          <button className="link" onClick={() => check({ address: read.address, network: read.network, title: read.title, issued: read.issued, read: read.date })}>Check this reader</button></p>
        <div className="pair">
          <Steps title="The site" decision={live} open="opened it" shut="refused" />
          <Steps title="The agreement" decision={owed} open="says open" shut="says refuse" />
        </div>
      </div>
      <h3>{cause.fixes.length > 1 ? "Two ways to repair it" : "How to repair it"}</h3>
      <div className="fixes">
        {cause.fixes.map((f) => (
          <div key={f.label} className={`fix ${tried === f.change ? "tried" : ""}`}>
            <b>{f.label}</b><p>{f.note}</p>
            <button disabled={busy} onClick={() => run(f.change)} aria-label={`Preview: ${f.label}`}>Preview</button>
          </div>
        ))}
      </div>
      {cause.kind === "network" && (
        <form className="own" onSubmit={(e) => { e.preventDefault(); run({ kind: "addRanges", customer: library ?? cause.id.slice("network:".length), ranges: [typed] }); }}>
          <label>Or paste the range the library sent you <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder="198.18.64.0 - 198.18.79.255" /></label>
          <button disabled={busy || typed.trim() === ""}>Preview this range</button>
        </form>
      )}
    </>
  );
}

function MoreTime({ library, from, busy, run }: { library: RightRefusal; from: string; busy: boolean; run: Run }) {
  const [until, setUntil] = useState(plusDays(from, 21));
  return (
    <>
      <h2>Give {library.who} more time</h2>
      <p>{library.why} Nothing signed covers these reads, so the preview will count them as unpaid. Whether the library deserves the time is your call, and it needs a reason.</p>
      <form className="own" onSubmit={(e) => { e.preventDefault(); run({ kind: "giveTime", rowId: library.rowId, until }); }}>
        <label>Keep open until <input type="date" value={until} onChange={(e) => setUntil(e.target.value)} required /></label>
        <button disabled={busy || !until}>Preview</button>
        {library.until && <button type="button" disabled={busy} onClick={() => run({ kind: "giveTime", rowId: library.rowId, until: null })}>End the extra time of {day(library.until)}</button>}
      </form>
    </>
  );
}
