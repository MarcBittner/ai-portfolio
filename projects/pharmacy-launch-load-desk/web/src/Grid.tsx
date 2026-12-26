import { useEffect, useRef, useState } from "react";
import { band, num } from "./fmt";
import type { Result, Scenario, View } from "./types";

export function Grid({ s, r, view, letters }: { s: Scenario; r: Result; view: View; letters: Record<string, string> }) {
  const [at, setAt] = useState<[number, number] | null>(null);
  const box = useRef<HTMLDivElement>(null);
  const hot = s.steps.map((_, i) => (view.load[i] ?? []).findIndex((x) => band(x, s.reserve_pct) !== "ok")).filter((x) => x >= 0);
  const focus = hot.length ? Math.min(...hot) : Math.max(0, ...view.launches.filter((l) => l.weeks_late).map((l) => l.live_week ?? 0));
  useEffect(() => {
    const el = box.current;
    if (el && el.scrollWidth > el.clientWidth) el.scrollLeft = Math.max(0, focus - 1) * ((el.scrollWidth - 88) / r.weeks.length);
  }, [focus, r.weeks.length]);
  const [n, w] = at ?? [0, 0];
  const said = at && s.steps[n]
    ? `${s.steps[n].name}, week of ${r.weeks[w]}: ${num(view.need[n][w])} a week arrive, the limit is ${num(view.limit[n][w])}. That is ${(view.load[n][w] * 100).toFixed(1)}%.`
    : "Press a week to see the prescriptions behind it.";
  return (
    <>
      <div ref={box} className="scroll" tabIndex={0} role="region" aria-label="Load on each step by week">
        <table className="grid">
          <thead>
            <tr><th scope="col">Week of</th>{r.weeks.map((x) => <th key={x} scope="col">{x.split(" ")[0]}<br /><span>{x.split(" ")[1]}</span></th>)}</tr>
          </thead>
          <tbody>
            <tr className="starts">
              <th scope="row">Launches start</th>
              {r.weeks.map((x, i) => (
                <td key={x}>{view.launches.filter((l) => l.live_week === i || (l.small_running && l.first_week === i)).map((l) => (
                  <b key={l.id} className={l.live_week === i ? "flag" : "flag part"}
                    title={l.live_week === i ? `${l.name} runs in full from ${x}` : `${l.name} starts at ${l.offer_pct}%`}>{letters[l.id]}</b>))}</td>))}
            </tr>
            {s.steps.map((step, i) => view.load[i] && (
              <tr key={step.id}>
                <th scope="row">{step.name}</th>
                {view.load[i].map((x, k) => {
                  const raised = k > 0 && view.limit[i][k] > view.limit[i][k - 1];
                  const pct = Math.round(x * 100);
                  return (
                    <td key={k}>
                      <button type="button" className={`cell ${band(x, s.reserve_pct)}${at && n === i && w === k ? " on" : ""}`}
                        style={{ ["--fill" as string]: `${Math.min(100, pct)}%` }} onClick={() => setAt([i, k])}
                        onMouseEnter={() => setAt([i, k])} onFocus={() => setAt([i, k])}
                        aria-label={`${step.name}, week of ${r.weeks[k]}, ${pct}% of its limit${raised ? ", limit rises" : ""}`}>
                        {raised && <i aria-hidden="true">▲</i>}{pct}
                      </button>
                    </td>);
                })}
              </tr>))}
          </tbody>
        </table>
      </div>
      <p className="said" aria-live="polite">{said}</p>
      <p className="legend">
        <span><b className="key ok" />within the safe line of {100 - s.reserve_pct}%</span>
        <span><b className="key tight" />over the safe line</span>
        <span><b className="key over" />over the limit, prescriptions wait</span>
        <span>▲ a fix raises the limit</span>
        {[...view.launches].sort((a, b) => letters[a.id].localeCompare(letters[b.id])).map((l) => <span key={l.id}><b className="flag">{letters[l.id]}</b>{l.name}</span>)}
      </p>
    </>
  );
}
