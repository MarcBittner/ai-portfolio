import { useCallback, useEffect, useRef, useState } from "react";
import { Race } from "./Race";
import { Strips } from "./Strips";
import type { Card, Claim, Idea, Now, Opened, Plan, Score, Start, Which } from "./types";
import { cap, compare, day, headline, limitText, madeBy, mean, parts, planLabel, player, rangeText, verdict } from "./view";

interface Played { name: string; weeks: number | null; counts: boolean }
const visitor = Array.from(crypto.getRandomValues(new Uint8Array(8)), (b) => b.toString(16).padStart(2, "0")).join("");
const SCORING = "Scoring the campaigns…";
const WORD = { keep: "Steers", drop: "Dropped", wait: "Waits" };
const FROM = { note: "from a paper", runs: "from our own runs", model: "from the model", you: "yours" };

/** Takes a decimal comma too. Null: not a number, or empty. */
const toNumber = (s: string) => { const v = Number(s.trim().replace(",", ".")); return s.trim() !== "" && Number.isFinite(v) ? v : null; };

class Refused extends Error {}
async function post<T>(path: string, body: object): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch { throw new Refused("The server does not answer. Your replay is still here. Try the button again."); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Refused(data.error ?? "The server could not do this. Try the button again.");
  return data as T;
}

export function App() {
  const [start, setStart] = useState<Start | null>(null);
  const [which, setWhich] = useState<Which>({ campaign: "front", csv: "", target: null, kept: null });
  const [opened, setOpened] = useState<Opened | null>(null);
  const [now, setNow] = useState<Now | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [dropped, setDropped] = useState<string[]>([]);
  const [guard, setGuard] = useState(true);
  const [idea, setIdea] = useState<Idea | null>(null);
  const [clean, setClean] = useState(true);
  const [played, setPlayed] = useState<Played[]>([]);
  const [scores, setScores] = useState<Score[]>([]);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [scoreError, setScoreError] = useState("");
  const [toScore, setToScore] = useState(0);
  const [by, setBy] = useState<string[]>([]);
  const [round, setRound] = useState(0);
  const turn = useRef(0);

  const open = useCallback(async (w: Which) => {
    const mine = ++turn.current;
    setBusy("Opening the campaign…"); setError("");
    try {
      const o = await post<Opened>("open", w);
      if (mine !== turn.current) return null;
      // Only now, so that a file that cannot be read leaves the replay on the screen as it was.
      setWhich(w); setPlan(null); setDropped([]); setIdea(null); setGuard(true); setClean(true); setBy([]);
      setOpened(o); setNow(o.now); setPlayed([]);
      return "";
    } catch (e) {
      return mine === turn.current ? (e as Error).message : null;
    } finally {
      if (mine === turn.current) setBusy("");
    }
  }, []);
  const choose = useCallback(async (w: Which) => { const bad = await open(w); if (bad) setError(bad); }, [open]);

  useEffect(() => {
    fetch("/api/start").then((r) => (r.ok ? r.json() : Promise.reject())).then((s: Start) => {
      setStart(s);
      const c = s.campaigns[0];
      void choose({ campaign: c.id, csv: "", target: c.target, kept: c.kept });
    }).catch(() => setError("The server does not answer. Reload the page to try again."));
  }, [choose]);

  if (!start || !opened || !now) return <main><h1>Experiment planner replay</h1><p>{error || "Opening the first campaign…"}</p></main>;
  const card = opened.card;
  const own = which.campaign === "own";
  const done = now.reached !== null || now.left === 0;
  const week = now.weeks.length + 1;
  const scoreOwn = own && opened.team.reached !== null;

  /** One request, or several in a row. A newer click makes an older one stop. */
  async function work(what: string, job: (alive: () => boolean) => Promise<void>, fail = setError) {
    const mine = ++turn.current;
    setBusy(what); setError(""); setScoreError("");
    try {
      await job(() => mine === turn.current);
    } catch (e) {
      if (mine === turn.current) fail(e instanceof Refused ? e.message : "Something went wrong on this page. Reload it to go on.");
    } finally {
      if (mine === turn.current) setBusy("");
    }
  }
  const ask = (at: Now, out: string[], mine: Idea | null, on: boolean) =>
    post<Plan>("plan", { ...which, weeks: at.weeks, dropped: out, idea: mine, guard: on, visitor });
  const look = (at: Now, p: Plan) => post<Now>("measure", { ...which, weeks: at.weeks, picks: p.picks.map((x) => x.settings) });
  const remember = (p: Plan, out: string[]) => [...new Set([...out, ...p.claims.filter((c) => c.verdict === "drop").map((c) => c.key)])].slice(-200);

  function record(n: Now, made: string[], fair: boolean) {
    if (n.reached === null && n.left > 0) return;
    setPlayed((old) => [...old, { name: player(made, fair), weeks: n.reached, counts: fair }].slice(-6));
  }
  const makePlan = (mine = idea, out = dropped, on = guard) => work("The agents are at work…", async (alive) => {
    const p = await ask(now, out, mine, on);
    if (alive()) { setPlan(p); setClean((c) => c && on); }
  });
  const measure = () => work("Looking up the results…", async (alive) => {
    const n = await look(now, plan!);
    if (!alive()) return;
    setNow(n); setDropped(remember(plan!, dropped)); setPlan(null); setIdea(null);
    const made = madeBy(by, plan!);
    setBy(made); record(n, made, clean);
  });
  const playOn = () => work("Playing week by week…", async (alive) => {
    let at = now, p = plan, out = dropped, fair = clean, made = by;
    while (at.reached === null && at.left > 0) {
      fair &&= guard;
      p ??= await ask(at, out, null, guard);
      if (!alive()) return;
      const n = await look(at, p);
      if (!alive()) return;
      out = remember(p, out);
      made = madeBy(made, p);
      // The plan goes with its results, so that a failed request later leaves no plan for a week that is over.
      setNow(n); setDropped(out); setClean(fair); setBy(made); setPlan(null); setIdea(null);
      record(n, made, fair);
      at = n; p = null;
    }
  });
  function again(on: boolean) {
    turn.current++;
    setNow(opened!.now); setPlan(null); setDropped([]); setIdea(null); setGuard(on); setClean(on); setBy([]); setBusy(""); setError("");
  }
  const scoreAll = () => work(SCORING, async (alive) => {
    const found: Score[] = [], all = [...start!.campaigns.map((x) => ({ campaign: x.id })), ...(scoreOwn ? [which] : [])];
    setScores([]); setToScore(all.length);
    for (const c of all) {
      const s = await post<Score>("score", c);
      if (!alive()) { setScores([]); return; }
      found.push(s); setScores([...found]);
    }
  }, setScoreError);
  function reset() {
    const c = start!.campaigns[0];
    setScores([]); setScoreError(""); setRound(round + 1);
    void choose({ campaign: c.id, csv: "", target: c.target, kept: c.kept });
  }

  return (
    <main>
      <header>
        <div>
          <h1>Experiment planner replay</h1>
          <p>For a solar cell lab that wants AI to choose its next runs. Replay a finished campaign week by week: the agents plan with only what was known on that day, and the measured results judge them.</p>
          <p className="muted small">The lab and its data are invented. {start.model ? "A language model proposes and reviews the claims." : "No language model is connected here, so the agents work by fixed rules."}</p>
        </div>
        <button onClick={reset}>Start over</button>
      </header>

      <nav aria-label="Campaigns">
        {start.campaigns.map((c) => (
          <button key={c.id} aria-pressed={which.campaign === c.id} onClick={() => void choose({ campaign: c.id, csv: "", target: c.target, kept: c.kept })}>{c.title}</button>
        ))}
        <a className="button" href="#own" aria-current={own}>Your own campaign</a>
      </nav>

      <div className="layout">
        <section>
          <p className="headline" aria-live="polite">{headline(opened, now, plan, clean)}</p>
          <div className="buttons">
            {busy && busy !== SCORING ? <button className="primary" disabled>{busy}</button> : done
              ? now.weeks.length > 1 && <button className="primary" onClick={() => again(true)}>Play again</button>
              : <>
                {plan ? <button className="primary" disabled={busy !== ""} onClick={() => void measure()}>Show the results</button> : <button className="primary" disabled={busy !== ""} onClick={() => void makePlan()}>{planLabel(week)}</button>}
                <button disabled={busy !== ""} onClick={() => void playOn()}>Play to the end</button>
              </>}
            {done && clean && card.id !== "own" && !busy && <button onClick={() => again(false)}>Play again and leak the final report</button>}
          </div>
          {error && <p className="error" role="alert">{error}</p>}
          {!guard && <p className="warn"><b>Date guard off.</b> The agents can read the team’s final report, which was written after the campaign. This replay will not count.</p>}
          <Race opened={opened} now={now} leaked={!clean} />
          <Standing opened={opened} played={played} />
        </section>

        <section>
          {plan
            ? <PlanView card={card} plan={plan} busy={busy !== ""} onStrike={(c) => { const out = [...dropped, c.key], mine = c.by === "you" ? null : idea; setDropped(out); setIdea(mine); setBy([...new Set([...by, "you"])]); void makePlan(mine, out); }} />
            : <Before opened={opened} now={now} guard={guard} />}
          {!done && <OwnClaim key={card.id} card={card} next={now.runs.length + 1} disabled={busy !== ""} onUse={(i) => { setIdea(i); void makePlan(i); }} />}
        </section>
      </div>

      <section>
        <h2>{plan ? `Where the ${plan.picks.length} runs of week ${plan.week} go` : `The ${now.runs.length} runs measured so far`}</h2>
        <Strips card={card} runs={now.runs} plan={plan} />
        {plan ? <PickTable card={card} plan={plan} /> : <RunTable card={card} now={now} />}
      </section>

      <section>
        <h2>Which planner should choose next week’s runs?</h2>
        <p>One replay can be luck. This plays each campaign from eight different first weeks, once with the agents and once with the optimizer alone. The agents work by rule here, so that the score comes out the same each time.</p>
        <button className="primary" disabled={busy !== ""} onClick={() => void scoreAll()}>{busy === SCORING ? SCORING : scoreOwn ? "Score the four campaigns and yours" : "Score all four campaigns"}</button>
        {scores.length > 0 && <ScoreTable scores={scores} total={toScore} />}
        {scoreError && <p className="error" role="alert">{scoreError}</p>}
      </section>

      <OwnCampaign key={`own${round}`} start={start} busy={busy !== ""} onOpen={open} />
      <footer>The lab, its runs, papers and results are invented.</footer>
    </main>
  );
}

function Standing({ opened, played }: { opened: Opened; played: Played[] }) {
  const rows: Played[] = [
    { name: "The team, as it happened", weeks: opened.team.reached, counts: true },
    { name: "The same runs in random order, on average", weeks: opened.chance, counts: true },
    { name: "Optimizer alone", weeks: opened.optimizer.reached, counts: true }, ...played];
  return (
    <>
      <table className="plain">
        <thead><tr><th>Who picked the runs</th><th>Weeks to target</th></tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i} className={i > 2 ? "best" : ""}><td>{r.name}{!r.counts && " (does not count)"}</td><td>{r.weeks ?? "never"}</td></tr>)}</tbody>
      </table>
      <p className="small muted">Random order often beats the team, because the replay picks only from runs that the team had chosen, and many of those were good. A planner has to beat chance, not only the team.</p>
    </>
  );
}

function Before({ opened, now, guard }: { opened: Opened; now: Now; guard: boolean }) {
  const c = opened.card;
  return (
    <>
      <h2>{now.weeks.length === 1 ? "What the agents get" : `After week ${now.weeks.length}`}</h2>
      <dl>
        <dt>Objective</dt><dd>{cap(c.result_name)} of at least {c.target}{c.id === "own" ? "" : "%"}{limitText(c)}</dd>
        <dt>Settings</dt><dd>{c.factors.map((f) => parts(c.names[f])[0].toLowerCase()).join(", ")}</dd>
        <dt>Runs</dt><dd>{now.runs.length} measured, {now.left} open, {c.batch} a week</dd>
        <dt>Today</dt><dd>{c.id === "own" ? `Start of week ${now.weeks.length + 1}. ` : `${day(now.day)}. `}{c.id === "own" ? "Results of open runs are hidden." : guard ? "Papers from later days are hidden." : "The final report is not hidden, although it came out later."}</dd>
      </dl>
      <h3>Who does what</h3>
      <ol className="roles">
        <li><b>Proposer</b> reads papers and results, and says where good runs should lie.</li>
        <li><b>Code</b> drops a claim that cites a result nobody had yet, or that our own runs speak against.</li>
        <li><b>Reviewer</b> looks for what is wrong with the claims that are left.</li>
        <li><b>Optimizer</b> picks the runs. {c.open_slots} of {c.batch} ignore the claims, so that a wrong claim can be found out.</li>
      </ol>
    </>
  );
}

function PlanView({ card, plan, busy, onStrike }: { card: Card; plan: Plan; busy: boolean; onStrike: (c: Claim) => void }) {
  const { who } = plan;
  const note = (id: string) => [...plan.notes, ...plan.withheld].find((n) => n.id === id);
  return (
    <>
      <h2>Plan for week {plan.week}{card.id !== "own" && `, made on ${day(plan.day)}`}</h2>
      <p className="small muted">
        {who.proposer === "model" ? `Proposed by ${who.model || "the model"}, reviewed by ${who.reviewer === "model" ? "the model" : "rules"}, checked by code.` : "Proposed and reviewed by rules, not by a model."} {who.trouble}
      </p>
      {plan.claims.length === 0 && <p>There is no claim to go by. The optimizer picks alone, from the results so far.</p>}
      {plan.claims.length > 0 && <h3>Claims about where good runs lie</h3>}
      <ul className="claims">
        {plan.claims.map((c, i) => (
          <li key={i} className={c.verdict}>
            <div className="claimhead"><b>{rangeText(card.names, c)}</b><span className="tag">{WORD[c.verdict]}</span></div>
            <p>{c.why} <span className="muted">({FROM[c.by]}: {c.cites.map((x) => (note(x) ? `${x}, ${day(note(x)!.published)}` : x)).join(", ") || "nothing cited"})</span></p>
            <p className="reason">{c.reason}</p>
            {c.verdict === "keep" && <button className="slim" disabled={busy} onClick={() => onStrike(c)}>Strike this claim</button>}
          </li>
        ))}
      </ul>
      {plan.withheld.length > 0 && <p className="small"><b>Held back by the date guard:</b> {[...new Set(plan.withheld.map((n) => `“${n.title}”, ${day(n.published)}`))].join("; ")}. Nobody had read it on {day(plan.day)}.</p>}
    </>
  );
}

function OwnClaim({ card, next, disabled, onUse }: { card: Card; next: number; disabled: boolean; onUse: (i: Idea) => void }) {
  const [f, setF] = useState({ factor: card.factors[0], low: "", high: "", cites: "" });
  const at = card.factors.indexOf(f.factor);
  const [bad, setBad] = useState("");
  const low = toNumber(f.low), high = toNumber(f.high), hidden = `m${String(next).padStart(2, "0")}`;
  const third = (card.ranges[0][1] - card.ranges[0][0]) / 3;
  const round = (v: number) => String(Number(v.toPrecision(3)));
  return (
    <details>
      <summary>Add a claim of your own</summary>
      <form onSubmit={(e) => { e.preventDefault(); if (low === null || high === null) { setBad("From and To must be numbers."); return; } if (low > high) { setBad("From must not be larger than To."); return; } setBad(""); onUse({ factor: f.factor, low, high, cites: f.cites.split(/[\s,;]+/).filter(Boolean).slice(0, 12).map((x) => x.slice(0, 60)) }); }}>
        <div className="row">
          <label>Setting<select value={f.factor} onChange={(e) => setF({ ...f, factor: e.target.value })}>{card.factors.map((x) => <option key={x} value={x}>{card.names[x]}</option>)}</select></label>
          <label>From<input inputMode="decimal" size={6} maxLength={12} placeholder={String(card.ranges[at][0])} value={f.low} onChange={(e) => setF({ ...f, low: e.target.value })} /></label>
          <label>To<input inputMode="decimal" size={6} maxLength={12} placeholder={String(card.ranges[at][1])} value={f.high} onChange={(e) => setF({ ...f, high: e.target.value })} /></label>
          <label>Evidence<input size={12} maxLength={80} placeholder={card.id === "own" ? "m03, m05" : "m03, a paper"} value={f.cites} onChange={(e) => setF({ ...f, cites: e.target.value })} /></label>
        </div>
        <div className="buttons">
          <button disabled={disabled}>Plan with my claim</button>
          <button type="button" onClick={() => setF({ factor: card.factors[0], low: round(card.ranges[0][0] + third), high: round(card.ranges[0][0] + 2 * third), cites: hidden })}>Fill in a leaked claim</button>
        </div>
        {bad && <p className="error" role="alert">{bad}</p>}
        <p className="small muted">Evidence is a run measured so far, such as m03{card.id === "own" ? "" : ", or a paper"}. The leaked claim cites run {hidden}, which nobody has measured yet.</p>
      </form>
    </details>
  );
}

function PickTable({ card, plan }: { card: Card; plan: Plan }) {
  const limit = card.id === "own" ? `Chance of kept at least ${card.kept}` : `Chance to keep ${card.kept}%`;
  const steer = plan.claims.filter((c) => c.verdict === "keep").length;
  return (
    <table className="stack">
      <thead><tr>{card.factors.map((f) => <th key={f}>{card.names[f]}</th>)}<th>Expected {card.result_name}</th>{card.kept !== null && <th>{limit}</th>}<th>Why it was picked</th></tr></thead>
      <tbody>
        {plan.picks.map((p, i) => (
          <tr key={i}>
            {card.factors.map((f, n) => <td key={f} data-name={card.names[f]}>{p.settings[n]}</td>)}
            <td data-name={`Expected ${card.result_name}`}>{p.mean === null ? "unknown" : `${p.mean} ± ${p.sd}`}</td>
            {card.kept !== null && <td data-name={limit}>{p.allowed === null ? "unknown" : `${Math.round(p.allowed * 100)}%`}</td>}
            <td data-name="Why it was picked">{steer === 0 ? "best chance of a gain" : p.open ? "open slot, claims ignored" : `fits ${p.claims.length} of ${steer} claims`}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function RunTable({ card, now }: { card: Card; now: Now }) {
  const [all, setAll] = useState(false);
  const last = now.weeks.length;
  const rows = [...now.runs].reverse().filter((r) => all || r.week === last);
  return (
    <>
      <h3>{all ? "All weeks" : `Results of week ${last}`}</h3>
      <table className="stack">
        <thead><tr><th>Run</th>{card.factors.map((f) => <th key={f}>{card.names[f]}</th>)}<th>{cap(card.result_name)}</th>{card.has_kept && <th>{cap(card.kept_name)}</th>}<th>The team ran it in</th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id} className={r.reached ? "best" : ""}>
              <td data-name="Run">{r.id}</td>
              {card.factors.map((f, n) => <td key={f} data-name={card.names[f]}>{r.settings[n]}</td>)}
              <td data-name={cap(card.result_name)}>{r.result ?? "device failed"}{r.reached && " reaches the target"}</td>
              {card.has_kept && <td data-name={cap(card.kept_name)}>{r.kept === null ? "none" : `${r.kept}${card.id === "own" ? "" : "%"}${r.allowed ? "" : ", too low"}`}</td>}
              <td data-name="The team ran it in">week {r.team_week}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {last > 1 && <button className="slim" onClick={() => setAll(!all)}>{all ? "Show the last week only" : `Show all ${now.runs.length} runs`}</button>}
    </>
  );
}

function ScoreTable({ scores, total }: { scores: Score[]; total: number }) {
  return (
    <>
      <p className="headline score" aria-live="polite">{scores.length < total ? `${scores.length} of ${total} campaigns scored.` : verdict(scores)}</p>
      <table className="stack">
        <thead><tr><th>Campaign</th><th>Team</th><th>Random order</th><th>Optimizer alone</th><th>Agents, by rule</th><th>Difference</th><th>Papers our runs refuted</th><th>With the report leaked</th></tr></thead>
        <tbody>
          {scores.map((s) => {
            const { gain, clear } = compare(s);
            return (
              <tr key={s.id}>
                <td data-name="Campaign">{s.title}</td>
                <td data-name="Team">{s.team ?? "never"}</td>
                <td data-name="Random order">{s.chance ?? "never"}</td>
                <td data-name="Optimizer alone">{mean(s.weeks.optimizer).toFixed(1)}</td>
                <td data-name="Agents, by rule"><b>{mean(s.weeks.agents).toFixed(1)}</b></td>
                <td data-name="Difference">{gain === 0 ? "none" : `${Math.abs(gain).toFixed(1)} ${gain > 0 ? "faster" : "slower"}`}{gain !== 0 && !clear && ", may be luck"}</td>
                <td data-name="Papers our runs refuted">{s.papers ? `${s.refuted} of ${s.papers}` : "no papers"}</td>
                <td data-name="With the report leaked">{s.leaked === null ? "no report" : `${s.leaked}, does not count`}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="small muted">Weeks to reach the target. The planners’ numbers are means of eight first weeks: the team’s own, and seven drawn at random from its runs. Random order starts from the team’s first week. A difference counts when it is more than two standard errors, start by start. The leaked replay is played once, from the team’s own first week. Four campaigns are few: score your own before you decide.</p>
    </>
  );
}

function OwnCampaign({ start, busy, onOpen }: { start: Start; busy: boolean; onOpen: (w: Which) => Promise<string | null> }) {
  const [csv, setCsv] = useState("");
  const [target, setTarget] = useState("");
  const [kept, setKept] = useState("");
  const [bad, setBad] = useState("");
  async function go() {
    const t = toNumber(target), k = toNumber(kept);
    if (t === null) { setBad("Give the target as a number."); return; }
    if (kept.trim() && k === null) { setBad("The second limit must be a number or empty."); return; }
    setBad("");
    const trouble = await onOpen({ campaign: "own", csv, target: t, kept: k });
    if (trouble) setBad(trouble);
    if (trouble === "") window.scrollTo({ top: 0 });
  }
  return (
    <section id="own">
      <h2>Your own campaign</h2>
      <p>Paste a finished campaign as CSV: <code>run</code>, <code>week</code>, two to six settings, <code>result</code>, and <code>kept</code> if there is a second limit. An empty result is a failed device. A higher result is better. The server keeps no copy.</p>
      <label>CSV<textarea rows={7} spellCheck={false} maxLength={60000} value={csv} placeholder={"run,week,temperature,time,result\nA1,1,100,10,21.4"} onChange={(e) => setCsv(e.target.value)} /></label>
      <div className="row">
        <label>Target<input inputMode="decimal" size={8} maxLength={12} value={target} onChange={(e) => setTarget(e.target.value)} /></label>
        <label>Kept, at least (optional)<input inputMode="decimal" size={8} maxLength={12} value={kept} onChange={(e) => setKept(e.target.value)} /></label>
      </div>
      <div className="buttons">
        <button className="primary" disabled={busy} onClick={() => void go()}>Replay my campaign</button>
        <button onClick={() => { setCsv(start.example); setTarget("27.5"); setKept("90"); setBad(""); }}>Fill in an example</button>
      </div>
      {bad && <p className="error" role="alert">{bad}</p>}
    </section>
  );
}
