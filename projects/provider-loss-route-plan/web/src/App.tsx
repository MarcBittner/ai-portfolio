import { useCallback, useEffect, useRef, useState } from "react";
import { get, post, save } from "./api";
import Evidence from "./Evidence";
import { accepted, broken, Desk, dollars, FRESH, lost, nextStep, percent, Recording, restore, runOf, State, Which } from "./lib";
import Matrix from "./Matrix";

const KEY = "provider-loss-route-plan";
type OrderStep = { route: string; now: number; worst: number };
const jump = (id: string, block: ScrollLogicalPosition = "start") => setTimeout(() => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block }), 40);
const list = (o: Record<string, number>) => Object.entries(o).map(([t, n]) => `${t} ${n}%`).join(", ");

export default function App() {
  const [state, setState] = useState<State>(FRESH);
  const [desk, setDesk] = useState<Desk | null>(null);
  const [which, setWhich] = useState<Which>("today");
  const [down, setDown] = useState<string | null>(null);
  const [route, setRoute] = useState<string | null>(null);
  const [provider, setProvider] = useState<string | null>(null);
  const [steps, setSteps] = useState<OrderStep[] | null>(null);
  const [own, setOwn] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [survive, setSurvive] = useState("100");
  const [spare, setSpare] = useState("5");
  const working = useRef(false);

  /** One change at a time: a second click while one is under way does nothing. */
  const act = useCallback(async (job: () => Promise<void>) => {
    if (working.current) return;
    working.current = true;
    setBusy(true);
    setError("");
    try { await job(); } catch (e) { setError((e as Error).message); }
    working.current = false;
    setBusy(false);
  }, []);
  const show = useCallback(async (next: State) => {
    const got = await post<Desk>("/api/desk", next);
    setDesk(got);
    setState(next);
    setSurvive(String(next.survive));
    setSpare(String(next.spare));
    setSteps(null);
    setDown((d) => (d && got.providers.some((p) => p.id === d) ? d : null));
    setProvider((p) => (p && got.providers.some((x) => x.id === p) ? p : null));
    setRoute((r) => (r && got.routes.some((x) => x.id === r) ? r : null));
    try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* a full store only costs the reload */ }
  }, []);
  useEffect(() => {
    let kept = FRESH;
    try { kept = restore(localStorage.getItem(KEY)); } catch { /* storage closed */ }
    act(async () => { try { await show(kept); } catch (e) { if (kept === FRESH) throw e; await show(FRESH); } });
  }, [act, show]);

  if (!desk) return <main><h1>If one provider goes down at peak, who still gets an answer?</h1>{error ? <p className="error" role="alert">{error} <button className="link" onClick={() => act(() => show(FRESH))}>Try again</button></p> : <p className="dim">Loading the route table.</p>}</main>;

  const run = runOf(desk, which, down);
  const table = desk[which];
  const step = nextStep(desk, which, down, provider, steps !== null);
  const picked = desk.routes.find((r) => r.id === route);
  const why = broken(run, desk.routes);
  const day = desk.plan.normal.cost_day, extra = day - desk.cheapest_day;

  const use = (id: string, r: Recording) => act(async () => { await show({ ...state, recordings: { ...state.recordings, [id]: r } }); setWhich("plan"); });
  const showOrder = () => act(async () => { setSteps(await post<OrderStep[]>("/api/order", state)); jump("order"); });
  const follow = () => {
    if (step.go === "lose") setDown(step.id!);
    if (step.go === "plan") { setWhich("plan"); setDown(down ?? desk.plan.worst); }
    if (step.go === "provider") { setProvider(step.id!); jump("evidence"); }
    if (step.go === "fix") { use(step.id!, desk.after_fix[step.id!]); window.scrollTo({ top: 0, behavior: "smooth" }); }
    if (step.go === "order") showOrder();
  };
  const settle = (key: "survive" | "spare", typed: string, high: number) => {
    const value = Number(typed);
    if (value === state[key] && typed.trim()) return;
    if (!typed.trim() || !(value >= 0 && value <= high)) {
      setError(`Use a number from 0 to ${high}. It is still ${state[key]}.`);
      (key === "survive" ? setSurvive : setSpare)(String(state[key]));
      return;
    }
    act(async () => { await show({ ...state, [key]: value }); setWhich("plan"); });
  };

  return (
    <main>
      <p className="kicker">For the person who owns inference routing, its uptime and its margin</p>
      <h1>If one provider goes down at peak, who still gets an answer?</h1>
      <p className="lead">Every route has a fallback. But when a provider fails, all its routes fall back at the same minute, onto the same few limits. This page takes each provider away in turn and works out the cheapest route table that loses as little as possible. {desk.sample ? "All sample data is invented." : "These are your own routes."}</p>

      <div className="losses" role="group" aria-label="Lose a provider">
        {desk.providers.map((p) => {
          const now = lost(desk.today.losses[p.id]), then = lost(desk.plan.losses[p.id]);
          return <button key={p.id} aria-pressed={down === p.id} onClick={() => setDown(down === p.id ? null : p.id)}>
            <b>{down === p.id ? `${p.id} is down` : `Lose ${p.id}`}</b>
            <span><small>today</small><i className="was" style={{ ["--w" as string]: `${now}%` }} /><em>{percent(now)}</em></span>
            <span><small>plan</small><i style={{ ["--w" as string]: `${then}%` }} /><em>{percent(then)}</em></span>
          </button>;
        })}
      </div>
      <p className="dim">Share of tokens at the busiest minute that get no answer or a broken one, if that provider is lost.</p>

      <div className="step" role="status">{busy ? <span>Working.</span> : step.go ? <button onClick={follow}>{step.text}</button> : <b>{step.text}</b>}</div>
      {error && <p className="error" role="alert">{error}</p>}

      <div className="head">
        <div className="tabs" role="group" aria-label="Which table">
          <button aria-pressed={which === "today"} onClick={() => setWhich("today")}>Today’s route table</button>
          <button aria-pressed={which === "plan"} onClick={() => setWhich("plan")}>The plan</button>
        </div>
        <div className="settings"><label>Must survive any one loss, % of peak <input inputMode="decimal" value={survive} onChange={(e) => setSurvive(e.target.value)} onBlur={(e) => settle("survive", e.target.value, 100)} onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} /></label>
        <label>Keep free at each provider, % <input inputMode="decimal" value={spare} onChange={(e) => setSpare(e.target.value)} onBlur={(e) => settle("spare", e.target.value, 50)} onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} /></label></div>
      <p className={lost(run) > 0.05 ? "verdict bad" : "verdict"}>
        <b>{which === "today" ? "Today’s table" : "The plan"}, {down ? `${down} down` : "all providers up"}:</b>{" "}
        {lost(run) <= 0.05 ? "every token at the busiest minute gets a whole answer." : <>{run.unserved > 0.05 && `${percent(run.unserved)} of tokens get no answer`}{run.unserved > 0.05 && why.length > 0 && ". "}{why.length > 0 && `${why.join(", ")}`}.</>}
        {run.refusing.length > 0 && ` ${run.refusing.join(" and ")} ${run.refusing.length > 1 ? "are" : "is"} over the limit and refuses requests of old and new routes alike.`}
      </p>
      </div>
      <Matrix desk={desk} which={which} down={down} chosen={route} onChoose={(id) => { setRoute(id === route ? null : id); if (id !== route) jump("route", "nearest"); }} />
      <p className="dim">✕ may not serve this route. · could serve it. Margin counts each provider’s real bill, with overcounted tokens and missing cache prices. A broken answer still counts as sold. Under {desk.low_margin}% it is marked low.</p>

      {picked && <section className="panel route" id="route">
        <h2>{picked.id}</h2>
        <p>Earns ${picked.earns.toFixed(2)} for a million tokens. {desk.targets.filter((t) => picked.cells[t.id].cost !== null).map((t) => `${t.id} ${t.dedicated ? "is paid by the day" : `costs $${picked.cells[t.id].cost!.toFixed(2)}`}${picked.cells[t.id].why_not ? ` (${picked.cells[t.id].why_not})` : ""}`).join(", ")}.</p>
        <p><b>Today:</b> {list(picked.today.weights)}. Falls back to {picked.today.fallbacks.join(", then ") || "nothing"}.</p>
        <p><b>Plan:</b> {list(picked.plan.weights) || "no traffic can be served"}. {Object.entries(picked.plan.if_down).map(([p, to]) => {
          const sum = Object.values(to).reduce((a, b) => a + b, 0);
          return `If ${p} is lost, its share goes to ${list(to) || "nobody"}${sum < 100 && sum > 0 ? `, and ${100 - sum}% gets no answer` : ""}.`;
        }).join(" ")}</p>
      </section>}

      <section className="money">
        <div><span>Bill a day, today</span><b>{dollars(desk.today.normal.cost_day)}</b></div>
        <div><span>Bill a day, plan</span><b>{dollars(day)}</b></div>
        <div><span>Of that, for surviving a loss</span><b>{dollars(Math.max(0, extra))}</b></div>
        <p>{table === desk.plan && desk.plan.worst_lost > 0.05 ? `Losing ${desk.plan.worst} still costs ${percent(desk.plan.worst_lost)}. ${accepted(state.survive, desk.plan.worst_lost) ? "You accepted that with the share you set. " : `You asked for ${state.survive}%. These limits, this free room and these recordings do not allow it while the other traffic stays where it is. `}` : ""}
          The cheapest table without any care for a loss would cost {dollars(desk.cheapest_day)}.
          {desk.dedicated.map((d) => ` ${d.id} is ${d.used}% used at ${dollars(d.cost_day)} a day. The same tokens bought by the token would cost ${dollars(d.by_token)}${d.by_token < d.cost_day ? " where there is room. Ask before you renew it" : ""}.`).join("")}</p>
      </section>

      <Evidence desk={desk} provider={provider ?? desk.providers[0].id} busy={busy} onProvider={setProvider} onUse={use} />

      <section className="panel" id="order">
        <h2>Carry it out</h2>
        <p>One route at a time. Each step is run through the same losses, with the other routes still on today’s table.</p>
        <div className="actions">
          <button disabled={busy} onClick={showOrder}>Show the order of changes</button>
          <button className="quiet" disabled={busy} onClick={() => act(async () => save(JSON.stringify(await post("/api/config", state), null, 2), "route-table.json"))}>Download the route table</button>
        </div>
        {steps && <div className="scroll"><table className="order"><thead><tr><th>Step</th><th>Change this route</th><th>Broken or lost, all up</th><th>Worst single loss</th></tr></thead><tbody>
          <tr><td>0</td><td className="dim">Today</td><td>{percent(lost(desk.today.normal))}</td><td>{percent(desk.today.worst_lost)}</td></tr>
          {steps.map((s, i) => <tr key={s.route}><td>{i + 1}</td><td><button className="link" onClick={() => { setRoute(s.route); setWhich("plan"); jump("route", "center"); }}>{s.route}</button></td><td>{percent(s.now)}</td><td>{percent(s.worst)}</td></tr>)}
        </tbody></table></div>}
      </section>

      <section className="panel">
        <h2>Your own routes</h2>
        <p>One JSON document: providers with their limits, offers with prices, routes with traffic, weights and fallbacks. The server works on it and keeps no copy. Your browser keeps it until you press “Reset sample data”.</p>
        <div className="actions">
          <button className="quiet" disabled={busy} onClick={() => own === null ? act(async () => setOwn(state.catalog ?? JSON.stringify(await get("/api/sample"), null, 2))) : setOwn(null)}>{own === null ? "Edit the routes as JSON" : "Close the editor"}</button>
          <button className="quiet" disabled={busy} onClick={() => act(async () => { await show(FRESH); setWhich("today"); setDown(null); setRoute(null); setProvider(null); setOwn(null); window.scrollTo({ top: 0 }); })}>Reset sample data</button>
        </div>
        {own !== null && <><textarea aria-label="Routes as JSON" rows={16} spellCheck={false} value={own} onChange={(e) => setOwn(e.target.value)} />
          <button disabled={busy || !own.trim()} onClick={() => act(async () => { await show({ ...state, catalog: own, recordings: own === state.catalog ? state.recordings : Object.fromEntries(desk.providers.filter((p) => p.recording).map((p) => [p.id, p.recording!])) }); setWhich("today"); setDown(null); window.scrollTo({ top: 0, behavior: "smooth" }); })}>Work out these routes</button>
          {error && <p className="error">{error}</p>}</>}
        <p className="dim">{desk.sample ? "The sample’s providers, models, prices and recordings are invented." : "This is your own document."}</p>
      </section>
    </main>
  );
}
