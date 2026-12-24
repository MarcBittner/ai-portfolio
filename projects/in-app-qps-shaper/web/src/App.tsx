import { useCallback, useEffect, useRef, useState } from "react";
import { Chart } from "./Chart";
import { CheckPanel } from "./Check";
import { call } from "./core";
import type { Advice, Diagnosis, Incident, Replay, Settings } from "./types";
import { DRAWS, MAX_CAP, SHARES, defaults, fromHash, headline, incidentText, pct, toHash, usd, validCap, worstLoss } from "./view";

const CAUSE: Record<Diagnosis["cause"], { title: string; todo: string }> = {
  signal: { title: "Our own SDK broke the request", todo: "Have the SDK team roll the config back. Do not write the inventory off: the bids stopped because of the request." },
  demand: { title: "The buyer bids less", todo: "Give the cap to other inventory, keep retesting, and ask the buyer." },
  blind: { title: "The buyer stopped bidding, and we stopped asking", todo: "Set a retest share above 0%, so that a few requests keep asking." },
};

export function App() {
  const [s, setS] = useState<Settings>(() => fromHash(location.hash));
  const [r, setR] = useState<Replay | null>(null);
  const [shownFor, setShownFor] = useState("");
  const [ms, setMs] = useState(0);
  const [error, setError] = useState("");
  const [advice, setAdvice] = useState<{ a: Advice; caps: string } | null>(null);
  const [step, setStep] = useState("");
  const [allRows, setAllRows] = useState(false);
  const [resets, setResets] = useState(0);
  const turn = useRef(0);
  const adviceTurn = useRef(0);
  const adviceBox = useRef<HTMLElement>(null);

  const change = useCallback((next: Settings, push = true) => {
    setS(next);
    if (toHash(next) !== location.hash) history[push ? "pushState" : "replaceState"](null, "", toHash(next));
  }, []);
  useEffect(() => {
    const back = () => setS(fromHash(location.hash));
    addEventListener("popstate", back);
    return () => removeEventListener("popstate", back);
  }, []);

  const { caps, retest, incident, now } = s;
  const capKey = caps.join();
  const runKey = [capKey, retest, incident, now].join("/");
  useEffect(() => {
    const mine = ++turn.current;
    call<Replay>("replay", { caps: capKey.split(",").map(Number), retest, incident, now })
      .then(({ data, ms: t }) => {
        if (mine !== turn.current) return;
        setR(data);
        setShownFor([capKey, retest, incident, now].join("/"));
        if (t > 20) setMs(t);
        setError("");
      })
      .catch((e: Error) => mine === turn.current && setError(e.message));
  }, [capKey, retest, incident, now]);

  async function compare() {
    const mine = ++adviceTurn.current;
    try {
      const columns: number[][][] = [];
      let done = 0;
      for (const i of ["none", "sdk", "pause"] as Incident[]) {
        const draws: number[][] = [];
        for (let draw = 0; draw < DRAWS; draw++) {
          setStep(`Replaying hour ${++done} of ${3 * DRAWS}…`);
          draws.push((await call<{ column: number[] }>("adviceColumn", { caps, incident: i, draw })).data.column);
          if (mine !== adviceTurn.current) return;
        }
        columns.push(draws);
      }
      const { data } = await call<Advice>("advice", { columns });
      if (mine !== adviceTurn.current) return;
      setAdvice({ a: data, caps: capKey });
      requestAnimationFrame(() => adviceBox.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }));
    } catch (e) {
      setError((e as Error).message);
    }
    setStep("");
  }
  function reset() {
    adviceTurn.current++;
    setAdvice(null);
    setStep("");
    setAllRows(false);
    setResets((n) => n + 1);
    change(defaults);
  }

  const settled = r && shownFor === runKey;
  const buyer = r?.buyers[s.buyer];
  const found = new Set(buyer?.diagnosis.map((d) => d.label));
  const rows = buyer ? [...buyer.rows.filter((x) => found.has(x.label)), ...buyer.rows.filter((x) => !found.has(x.label))] : [];
  return (
    <main>
      <header>
        <div>
          <h1>In-app QPS shaper</h1>
          <p className="lead">For the people who run in-app traffic at an ad exchange. Each buyer caps the bid requests a second it takes, so most requests are dropped. This desk picks the ones to send. When bids stop, it says whether the buyer left or your own SDK broke the request.</p>
        </div>
        <button onClick={reset}>Reset sample data</button>
      </header>
      {error && <p className="error">{error}</p>}

      <section className="now">
        <p className="clock">Minute {now} of 60</p>
        <p className="headline" aria-live="polite">{r && settled ? headline(r, s) : error ? "" : "Replaying the traffic…"}</p>
        <div className="buttons">
          {now === 20 && <>
            <span className="ask">Now stop the bids of one buyer, in one of two ways:</span>
            <button className="primary" onClick={() => change({ ...s, incident: "sdk", now: 40 })}>{incidentText.sdk.start}</button>
            <button onClick={() => change({ ...s, incident: "pause", now: 40 })}>{incidentText.pause.start}</button>
            <span className="muted small">Config 84 is a faulty SDK config: iOS requests lose the SKAdNetwork data that install buyers need. Each button moves the clock on by 20 minutes.</span>
          </>}
          {now === 40 && <button className="primary" onClick={() => change({ ...s, now: 60 })}>{incidentText[incident].stop}</button>}
          {now === 60 && <button className="primary" disabled={step !== ""} onClick={() => void compare()}>{step || "Compare retest shares"}</button>}
          {now > 20 && <button onClick={() => change({ ...s, incident: "none", now: 20 })}>Back to minute 20</button>}
        </div>
        {r && settled && <Findings r={r} retest={retest} />}
        {r && <Chart r={r} s={{ ...s, incident: r.minutes > 20 && s.incident !== "none" ? s.incident : "none" }} />}
      </section>

      {advice && (
        <section ref={adviceBox}>
          <h2>How much of the cap should go to retests?</h2>
          <p>
            <b>Hold back {pct(advice.a.shares[advice.a.best])}.</b> Retests cost money in a quiet hour and save money when a buyer comes back. This share has the smallest loss in its worst hour: {usd(worstLoss(advice.a.revenue, advice.a.best))}.
            {advice.caps !== capKey && " You changed a cap since. Compare again."}
          </p>
          <div className="scroll">
            <table className="advice">
              <thead><tr><th>Retest share</th><th>Quiet hour</th><th>SDK config 84</th><th>Buyer pause</th><th>Worst loss</th><th></th></tr></thead>
              <tbody>
                {advice.a.revenue.map((row, i) => (
                  <tr key={i} className={i === advice.a.best ? "best" : ""}>
                    <td>{pct(advice.a.shares[i])}</td>{row.map((v, c) => <td key={c} data-label={["Quiet hour", "SDK config 84", "Buyer pause"][c]}>{usd(v)}</td>)}<td data-label="Worst loss">{usd(worstLoss(advice.a.revenue, i))}</td>
                    <td>{advice.a.shares[i] === retest ? "in use" : <button className="small" onClick={() => change({ ...s, retest: advice.a.shares[i] })}>Use {pct(advice.a.shares[i])}</button>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="muted small">Revenue of the signal-aware shaper over a full hour, as the mean of {DRAWS} hours of different traffic. Worst loss is the distance to the best share in the same column.</p>
        </section>
      )}

      {r && buyer && (
        <section>
          <h2>Where each buyer's cap goes</h2>
          <div className="tabs" role="group" aria-label="Buyer">
            {r.buyers.map((b, i) => <button key={b.name} aria-pressed={i === s.buyer} onClick={() => change({ ...s, buyer: i as Settings["buyer"] }, false)}>{b.name}{b.diagnosis.length > 0 && <span className="dot" title="has a finding" />}</button>)}
          </div>
          <div className="controls">
            <Cap key={`${s.buyer}-${resets}-${caps[s.buyer]}`} value={caps[s.buyer]} onChange={(v) => change({ ...s, caps: caps.map((c, i) => (i === s.buyer ? v : c)) as Settings["caps"] })} />
            <label>Retest share
              <select value={retest} onChange={(e) => change({ ...s, retest: Number(e.target.value) })}>{SHARES.map((v) => <option key={v} value={v}>{pct(v)}</option>)}</select>
            </label>
            <p className="muted small">{buyer.name} buys {buyer.buys}. {buyer.cut > 0 ? `One more request a second would earn about ${usd((buyer.cut / 1000) * 3600)} an hour.` : "The cap is not reached, so all requests go out."}</p>
          </div>
          <div className="scroll">
            <table>
              <thead><tr><th>Inventory</th><th>Offered QPS</th><th>Sent: learner</th><th>Sent: signal-aware</th><th>Bid rate</th><th>Worth per 1,000</th><th>Why</th></tr></thead>
              <tbody>
                {rows.slice(0, allRows ? undefined : 10).map((x) => (
                  <tr key={x.label}>
                    <td>{x.label}</td><td data-label="Offered QPS">{x.offered.toFixed(1)}</td>
                    <td data-label="Sent: learner" className={x.aware > 1 && x.learner < x.aware / 4 ? "starved" : ""}>{x.learner.toFixed(1)}</td>
                    <td data-label="Sent: aware"><span className="bar" style={{ width: `${Math.round((x.aware / Math.max(x.offered, 0.1)) * 40)}px` }} />{x.aware.toFixed(1)}</td>
                    <td data-label="Bid rate">{x.bidRate < 0 ? "no data" : pct(x.bidRate)}</td><td data-label="Worth/1,000">{usd(x.value)}</td><td data-label="Why">{x.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {rows.length > 10 && <button className="small" onClick={() => setAllRows(!allRows)}>{allRows ? "Show the first 10 rows" : `Show all ${rows.length} rows`}</button>}
          <p className="muted small">Last ten minutes, all countries together, best inventory first, rows with a finding on top. Worth is the shaper's own estimate: bid chance times revenue per bid.</p>
        </section>
      )}

      <CheckPanel s={s} resetCount={resets} />

      {r && (
        <section>
          <h2>What the gate does before the cap</h2>
          <p>The same checks run on the replayed traffic. {pct(r.held, 1)} of the requests are held. These are the findings, by share of all requests.</p>
          <ul className="codes">{r.gate.map((g) => <li key={g.code}><code>{g.code}</code> {pct(g.share, 1)}</li>)}</ul>
        </section>
      )}
      <footer className="muted small">
        Apps, buyers, prices and traffic are invented. The replayed exchange gets 240 requests a second.
        {r && ms > 0 && ` Your browser made the last replay in ${(ms / 1000).toFixed(1)} s: ${r.decided.toLocaleString("en-US")} requests, three ways to shape them, three buyers.`}
      </footer>
    </main>
  );
}

function Findings({ r, retest }: { r: Replay; retest: number }) {
  const all = r.buyers.flatMap((b) => b.diagnosis.map((d) => ({ ...d, buyer: b.name })));
  return (
    <div className="diagnoses">
      {(["signal", "demand", "blind"] as const).filter((c) => all.some((d) => d.cause === c)).map((c) => {
        const list = all.filter((d) => d.cause === c);
        return (
          <article key={c} className={c}>
            <h2>{CAUSE[c].title}</h2>
            <p>{c === "blind" && retest > 0 ? "Retests run, but too few have come back so far. Give them time or raise the share." : CAUSE[c].todo}</p>
            <ul>{list.map((d) => <li key={d.buyer + d.label}><b>{d.buyer}, {d.label}.</b> {d.text} It earned {usd(d.weight, 0)} an hour.</li>)}</ul>
          </article>
        );
      })}
    </div>
  );
}

function Cap({ value, onChange }: { value: number; onChange: (v: number) => void }) {
  const [text, setText] = useState(String(value));
  const ok = validCap(Number(text)) && text.trim() !== "";
  const apply = () => ok && Number(text) !== value && onChange(Number(text));
  return (
    <label>Cap, requests a second
      <input inputMode="numeric" value={text} aria-invalid={!ok} onChange={(e) => setText(e.target.value)} onBlur={apply} onKeyDown={(e) => e.key === "Enter" && apply()} />
      {!ok && <span className="error small">Enter a whole number from 1 to {MAX_CAP}.</span>}
    </label>
  );
}
