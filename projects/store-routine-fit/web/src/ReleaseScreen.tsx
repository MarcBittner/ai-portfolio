import { useEffect, useState } from "react";
import { call, download, Problem } from "./api";
import type { Advice, Evaluation, Released, Scenario } from "./types";
import { breaks, chosen, HOLD, money, STATUS, totals, type Picks } from "./view";

type Props = {
  scenario: Scenario; evals: Record<string, Evaluation>; advice: Advice | null; picks: Picks; own: Picks;
  limits: (c: Partial<Scenario>) => void; pick: (store: string, id: string | null) => void;
  openDay: (store: string) => void; clear: () => void;
};

function Limit(p: { label: string; unit: string; value: number; max: number; set: (n: number) => void }) {
  const [text, setText] = useState(String(p.value));
  const n = Number(text);
  const ok = text.trim() !== "" && Number.isInteger(n) && n >= 0 && n <= p.max;
  useEffect(() => {
    if (!ok || n === p.value) return;
    const t = setTimeout(() => p.set(n), 400);
    return () => clearTimeout(t);
  });
  return (
    <label className="limit">{p.label}
      <span><input type="number" min={0} max={p.max} value={text} aria-invalid={!ok}
        onChange={(e) => setText(e.target.value)} /> {p.unit}</span>
      {!ok && <em>A whole number from 0 to {p.max}</em>}
    </label>
  );
}

export function ReleaseScreen({ scenario, evals, advice, picks, own, limits, pick, openDay, clear }: Props) {
  const [released, setReleased] = useState<Released | null>(null);
  const [refused, setRefused] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const names = scenario.stores.map((s) => s.name);
  const done = names.filter((n) => evals[n]).length;
  const t = totals(names, evals, picks);
  const ready = names.filter((n) => evals[n]?.status === "go").length;
  const overBudget = t.hours > scenario.hours_budget;

  // A result on screen must belong to the choices on screen.
  const choice = JSON.stringify([picks, scenario.hours_budget, scenario.live_within_days]);
  useEffect(() => { setReleased(null); setRefused([]); }, [choice]);

  const release = async () => {
    setBusy(true);
    setRefused([]);
    setReleased(null);
    try {
      setReleased(await call<Released>("/api/release", { scenario, picks }));
    } catch (e) {
      setRefused(e instanceof Problem ? e.lines : [String(e)]);
    }
    setBusy(false);
  };

  return (
    <>
      <h1>{done < names.length
        ? `Checking store ${done + 1} of ${names.length}: does the new routine fit the day?`
        : ready === names.length ? `The new routine fits all ${names.length} stores as written`
          : `Sent out as written, ${names.length - ready} of ${names.length} stores would drop steps`}</h1>
      <p className="lead">A step that does not fit into the morning is skipped without a word, and head office only sees the short
        ships later. This desk builds the day of every store, finds what breaks, and tests which fix makes the routine fit.</p>

      <section className="band">
        <Limit label="Extra paid hours you can fund" unit="a week, all stores" value={scenario.hours_budget} max={500}
          set={(n) => limits({ hours_budget: n })} />
        <Limit label="Must be live within" unit="days" value={scenario.live_within_days} max={120}
          set={(n) => limits({ live_within_days: n })} />
        <dl>
          <div><dt>Release to</dt><dd>{advice ? `${t.live} of ${names.length}` : "…"}</dd></div>
          <div><dt>Short ship rate</dt><dd>{advice ? `${t.before.toFixed(1)}% → ${t.after.toFixed(1)}%` : "…"}</dd></div>
          <div><dt>Net a week</dt><dd>{advice ? money(t.net) : "…"}</dd></div>
          <div className={overBudget ? "over" : ""}><dt>Extra hours used</dt>
            <dd>{advice ? `${t.hours} of ${scenario.hours_budget}` : "…"}</dd></div>
        </dl>
      </section>

      <div className="scroll"><table className="stores">
        <thead><tr><th>Store</th><th>As written</th><th>What breaks</th><th>Decision</th><th className="n">Short ship</th>
          <th className="n">Net a week</th><th className="n">Live in</th></tr></thead>
        <tbody>
          {names.map((name) => {
            const e = evals[name];
            if (!e) return <tr key={name}><th>{name}</th><td colSpan={6} className="muted">Building its day…</td></tr>;
            const o = chosen(e, picks[name]);
            const reason = advice?.picks.find((p) => p.store === name)?.reason;
            return (
              <tr key={name}>
                <th><button className="link" onClick={() => openDay(name)}>{name}</button></th>
                <td><span className={`badge ${e.status}`}>{STATUS[e.status].mark} {STATUS[e.status].text}</span></td>
                <td className="wide">{breaks(e)}
                  {e.today.length > 0 && <small>Already happens today, without the new count.</small>}</td>
                <td className="wide">
                  <select aria-label={`Decision for ${name}`} value={advice ? picks[name] : ""} disabled={!advice}
                    onChange={(ev) => pick(name, ev.target.value)}>
                    {!advice && <option value="">…</option>}
                    <option value={HOLD}>Hold: keep today's routine</option>
                    {e.options.map((x) => <option key={x.id} value={x.id}>{x.label}{x.passes ? "" : " (does not fit)"}</option>)}
                  </select>
                  <small>{own[name] !== undefined && advice
                    ? <>Your choice. <button className="link" onClick={() => pick(name, null)}>Back to the advice</button></>
                    : o ? o.detail : reason}</small>
                </td>
                <td className="n">{o?.passes ? `${o.value.short_before.toFixed(1)}% → ${o.value.short_after.toFixed(1)}%`
                  : `${e.options[0].value.short_before.toFixed(1)}%`}</td>
                <td className="n">{o?.passes ? money(o.value.net) : "–"}</td>
                <td className="n">{o?.passes ? (o.lead_days ? `${o.lead_days} days` : "now") : "–"}</td>
              </tr>
            );
          })}
        </tbody>
      </table></div>

      <div className="actions">
        <button className="main" disabled={!advice || busy} onClick={release}>
          {busy ? "Checking…" : `Release to ${t.live} ${t.live === 1 ? "store" : "stores"}`}</button>
        {Object.keys(own).length > 0 && <button className="quiet" onClick={clear}>Take all advice</button>}
        <span className="muted">The server works every store out again before it makes the store day cards.</span>
      </div>

      {refused.length > 0 && <div className="alert" role="alert"><h2>Release refused. No store card was made.</h2>
        {refused.map((r) => <p key={r}>{r}</p>)}</div>}
      {released && (
        <div className="ok" role="status">
          <h2>Released: {released.routine}</h2>
          <ul>{released.cards.map((c) => (
            <li key={c.store}><b>{c.store}</b>, {c.live_from_day ? `live from day ${c.live_from_day}` : "live now"}: {c.change}
              {c.detail && ` (${c.detail})`}</li>
          ))}</ul>
          {released.held.length > 0 && <p>Held on today's routine: {released.held.join("; ")}.</p>}
          <button onClick={() => download("store-day-cards.csv", released.csv)}>Download store day cards</button>
          <p className="muted">One line per step: start, end, who, and which step has to be finished before the handheld may open it.</p>
        </div>
      )}
    </>
  );
}
