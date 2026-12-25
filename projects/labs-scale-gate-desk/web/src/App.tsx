import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, type Call, type Hire, type Plan, type Portfolio } from "./api";
import { BetRow } from "./BetRow";
import { Own } from "./Own";
import { Team } from "./Team";
import { SKILLS, group, GROUPS, headline, minutes, money, plural } from "./view";

const KEY = "gate-desk-1";

function stored(): Portfolio | null {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? "null");
  } catch {
    return null;
  }
}

function store(p: Portfolio | null) {
  try {
    if (p) localStorage.setItem(KEY, JSON.stringify(p));
    else localStorage.removeItem(KEY);
  } catch {
    // Private windows may refuse storage; the page then only forgets on reload.
  }
}

const RULES = [
  ["transfer_use_pct", "Weekly use needed to transfer, % of target users", 100],
  ["scale_use_pct", "Weekly use needed to scale, % of target users", 100],
  ["min_cases", "Measured cases needed", 100000],
  ["max_cost_pct", "Running cost, at most % of the benefit", 100],
  ["odds_pct", "What an unproven bet counts for, % of its benefit", 100],
] as const;

export function App() {
  const [folio, setFolio] = useState<Portfolio | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [hires, setHires] = useState<Hire[]>([]);
  const [hireError, setHireError] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState("");
  const flight = useRef<AbortController>();
  const good = useRef<Portfolio | null>(null);
  const refused = useRef(false);
  // A reading can take a while; its result belongs to the page as it is then, not as it was.
  const latest = useRef<Portfolio | null>(null);
  const [round, setRound] = useState(0);  // a new set of bets starts with fresh rows

  const weighHires = async (f: Portfolio, p: Plan, signal: AbortSignal) => {
    try {
      // Validation first: in most portfolios it is the pool that decides.
      for (const skill of [...SKILLS].reverse()) {
        for (const hub of ["West", "East"] as const) {
          const h = await api.hire(f, p.value_k, hub, skill, signal);
          if (signal.aborted) return;
          setHires((old) => [...old, h].sort((a, b) => b.gain_k - a.gain_k));
        }
      }
    } catch (e) {
      if (!signal.aborted) setHireError(e instanceof ApiError ? e.message : "The hires could not be worked out.");
    }
  };

  const change = useCallback(async (next: Portfolio, keep = true): Promise<boolean> => {
    flight.current?.abort();
    const mine = (flight.current = new AbortController());
    setBusy(true);
    setError("");
    setCopied("");
    setFolio(next);
    latest.current = next;
    try {
      const p = await api.plan(next, mine.signal);
      if (mine.signal.aborted) return false;
      setPlan(p);
      good.current = next;
      store(keep ? next : null);
      setBusy(false);
      setHires([]);
      setHireError("");
      weighHires(next, p, mine.signal);
      return true;
    } catch (e) {
      if (mine.signal.aborted) return false;
      setBusy(false);
      refused.current = e instanceof ApiError && (e.status === 409 || e.status === 422);
      setError(e instanceof ApiError ? e.message : "The desk could not answer. Try again in a moment.");
      if (good.current) setFolio((latest.current = good.current));
      return false;
    }
  }, []);

  const reset = useCallback(async () => {
    setOpen(null);
    setBusy(true);
    try {
      if (await change(await api.sample(), false)) setRound((n) => n + 1);
    } catch (e) {
      setBusy(false);
      setError(e instanceof ApiError ? e.message : "The desk could not answer. Try again in a moment.");
    }
  }, [change]);

  // Saved work is given up only when the desk refuses it, not when the desk is away for a moment.
  const start = useCallback(async () => {
    const mine = stored();
    refused.current = false;
    if (!mine || (!(await change(mine)) && refused.current)) await reset();
  }, [change, reset]);
  useEffect(() => { start(); }, [start]);

  if (!folio || !plan) {
    return (
      <main className="wait">
        <h1>Labs to scale gate desk</h1>
        {error ? <p role="alert" className="error">{error} <button onClick={start}>Try again</button></p> : <p>Checking the evidence and planning the people.</p>}
      </main>
    );
  }

  const bets = new Map(folio.bets.map((b) => [b.id, b]));
  const names = new Map([...folio.bets, ...folio.services].map((x) => [x.id, x.name]));
  const setCall = (id: string, call: Call) =>
    change({ ...folio, bets: folio.bets.map((b) => (b.id === id ? { ...b, call } : b)) });
  const calls = folio.bets.filter((b) => b.call !== "auto");
  const price = plan.without_calls ? plan.without_calls.value_k - plan.value_k : 0;
  const max = Math.max(plan.value_k, plan.even.value_k, 1);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(minutes(folio, plan));
      setCopied("Copied.");
    } catch {
      setCopied("This browser does not allow copying.");
    }
  };

  return (
    <>
      <header>
        <p className="brand">Labs to scale gate desk</p>
        <p className="for">For the leader who decides which AI bets get people. The sample data is invented.</p>
        <nav>
          <a className="button" href="#own">Use your own bets</a>
          <button onClick={reset}>Reset sample data</button>
        </nav>
      </header>
      <main aria-busy={busy}>
        <section className="lead">
          <div>
            <h1>{headline(folio, plan)}</h1>
            <p>
              This desk takes each AI pilot through the gate: stop it, continue it once, transfer it to product, or scale it.
              It checks the lead's evidence, then finds the order of work that brings the most in 12 months with the
              people in both hubs.
            </p>
            {!calls.length && plan.rows.some((r) => r.id === "study-reports" && r.verdict === "continue") && (
              <p className="hint">Start here: open <b>Study report drafting</b>, the one everybody loves, and press <b>Start it anyway</b> to see what it costs the others.</p>
            )}
          </div>
          <dl className="compare" aria-label="Benefit in the next 12 months">
            <div>
              <dt>This plan</dt>
              <dd><span className="bar plan" style={{ width: `${(100 * Math.max(0, plan.value_k)) / max}%` }} /><b>{money(plan.value_k)}</b></dd>
            </div>
            <div>
              <dt>Yes to everyone, people shared evenly</dt>
              <dd><span className="bar" style={{ width: `${(100 * Math.max(0, plan.even.value_k)) / max}%` }} /><b>{money(plan.even.value_k)}</b></dd>
            </div>
            <p>
              Benefit in the next 12 months after running cost. An unproven bet counts for {folio.rules.odds_pct}%.
              {!plan.proven && " The search was cut short, so a slightly better plan may exist."}
            </p>
          </dl>
        </section>

        <div role="status" aria-live="polite" className="status">
          {busy ? "Planning again." : error ? <span className="error">{error} Nothing was changed.</span> : calls.length ? (
            <span className="promise">
              <b>{plural(calls.length, "decision")} of yours {calls.length === 1 ? "is" : "are"} in force.</b>{" "}
              {price > 2 ? `The year brings ${money(price)} less. ` : "The year brings the same. "}
              {plan.without_calls!.moved.length > 0 && `${plural(plan.without_calls!.moved.length, "bet")} moved.`}{" "}
              <button onClick={() => change({ ...folio, bets: folio.bets.map((b) => ({ ...b, call: "auto" as const })) })}>
                Back to the gate's decisions
              </button>
            </span>
          ) : null}
        </div>

        <section className="gate" aria-label="Gate decisions">
          <div className="heads" aria-hidden="true">
            <span>Bet</span><span>Lead asks</span><span>What the evidence shows</span>
            <span className="months">{Array.from({ length: 12 }, (_, m) => <i key={m}>{m + 1}</i>)}</span>
          </div>
          {GROUPS.flatMap((g) => {
            const rows = plan.rows.filter((r) => group(r, bets.get(r.id)?.call ?? "auto") === g.key);
            // Rows and headings are one flat list, so an open row keeps its state when it changes group.
            return rows.length === 0 ? [] : [
                <h2 key={g.key} className={g.key}>{g.title} <small>{g.key === "now" && rows.some((r) => bets.get(r.id)?.call === "now") ? "The people are free, or you promised it." : g.says}</small></h2>,
                ...rows.map((r) => {
                  const bet = bets.get(r.id);
                  return bet && (
                    <BetRow key={`${round} ${r.id}`} bet={bet} row={r} plan={plan} names={names} busy={busy} open={open === r.id} group={g.key}
                      onToggle={() => setOpen(open === r.id ? null : r.id)} onCall={(c) => setCall(r.id, c)}
                      onEvidence={(update, evidence) =>
                        change({ ...latest.current!, bets: latest.current!.bets.map((b) => (b.id === r.id ? { ...b, update, evidence } : b)) })} />
                  );
                }),
            ];
          })}
          {plan.services.length > 0 && (
            <div>
              <h2>Shared services, built once <small>Ready before the first bet that needs them goes live.</small></h2>
              {plan.services.map((s) => {
                const users = plan.rows.filter((r) => r.live !== null && !r.own_copies.includes(s.id) && bets.get(r.id)?.needs.includes(s.id));
                return (
                  <div key={s.id} className="row service">
                    <div className="line">
                      <span className="name">{names.get(s.id)}</span>
                      <span className="asks">For {plural(users.length, "bet")}</span>
                      <span className="proof">{users.map((u) => names.get(u.id)).join(", ")}</span>
                      <span className="strip" aria-label={`Built in ${s.hub}, months ${s.start + 1} to ${s.live}`}>
                        {Array.from({ length: 12 }, (_, m) => (
                          <i key={m} className={m >= s.live ? `live ${s.hub}` : m >= s.start ? `build ${s.hub}` : ""} />
                        ))}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
          <ul className="legend">
            <li><i className="build West" />Build in the West hub</li><li><i className="build East" />Build in the East hub</li>
            <li><i className="trial" />Extension, small squad</li><li><i className="held" />People held for its build if it passes</li>
            <li><i className="live West" />Live</li>
          </ul>
          <p className="copy"><button onClick={copy}>Copy gate minutes</button> <span role="status">{copied}</span></p>
        </section>

        <Team folio={folio} plan={plan} hires={hires} hireError={hireError} busy={busy} onChange={change} />

        <section className="rules">
          <h2>Gate rules</h2>
          <p>Change a rule and the decisions above are taken again.</p>
          <div className="fields">
            {RULES.map(([key, label, top]) => (
              <label key={key}>{label}
                <input type="number" min={key === "min_cases" ? 1 : 0} max={top} disabled={busy} key={folio.rules[key]} defaultValue={folio.rules[key]}
                  onBlur={(e) => {
                    const v = e.target.valueAsNumber;
                    if (v === folio.rules[key]) return;
                    if (!e.target.checkValidity() || Number.isNaN(v)) e.target.value = String(folio.rules[key]);
                    else change({ ...folio, rules: { ...folio.rules, [key]: v } });
                  }}
                  onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} />
              </label>
            ))}
          </div>
        </section>

        <Own folio={folio} onTake={async (p) => { setOpen(null); const ok = await change(p); if (ok) setRound((n) => n + 1); return ok; }} />
      </main>
    </>
  );
}
