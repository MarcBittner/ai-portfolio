import { Fragment, useState, type ReactNode } from "react";
import type { Cell, Finding, PlanSearch, Row, Sample, State, Worker } from "./types";
import { clock, crosses, dedent, disagreement, mark, percent, tone } from "./view";

/** Text with `code` in backticks. */
export const Prose = ({ text }: { text: string }) => (
  <>{text.split("`").map((part, i) => (i % 2 ? <code key={i}>{part}</code> : <Fragment key={i}>{part}</Fragment>))}</>
);

export const Scroll = ({ children }: { children: ReactNode }) => <div className="scroll">{children}</div>;

export function Grid({ state, sample, layout, busy, onBreak }: {
  state: State; sample: Sample; layout: "one" | "slices"; busy: boolean; onBreak: (area: string) => void;
}) {
  const areas = Object.keys(state.areas);
  const rows = state.grids[layout];
  const live = state.live && state.live.layout === layout && !state.live.limited ? state.live : null;
  return (
    <Scroll>
      <table className="grid">
        <thead>
          <tr><th className="corner">If this breaks</th><th colSpan={6} className="over">requests this part still answers within one second</th></tr>
          <tr><th />{areas.map((a) => <th key={a} scope="col"><span>{state.areas[a]}</span></th>)}</tr>
        </thead>
        <tbody>
          {areas.map((broken) => {
            const row: Row | undefined = rows[broken];
            const now = live?.area === broken ? live : null;
            return (
              <tr key={broken} className={now ? "running" : ""}>
                <th scope="row">
                  <button className="rowbreak" data-tour={broken === "notes" ? "notes" : undefined} disabled={busy} onClick={() => onBreak(broken)} title={`Break ${state.areas[broken]} for 20 seconds`}>
                    {state.areas[broken]}
                  </button>
                  <small>{now ? (now.counted ? "measuring" : "filling up") : row ? clock(row.at) : "not measured"}</small>
                </th>
                {areas.map((area) => {
                  const box = (now ?? row)?.boxes[area];
                  const cell = sample.check.fate.grid[broken][area];
                  const off = now ? null : disagreement(box, cell, crosses(row?.slices ?? [], broken, area));
                  const t = tone(box?.share);
                  return (
                    <td key={area} className={`box ${t}${broken === area ? " self" : ""}`}
                      title={box ? `${box.good} of ${box.sent} requests answered in time${off ? `, ${off}` : ""}` : "not measured yet"}>
                      <span className="share">{percent(box?.share)}</span>
                      <span className="mark" aria-hidden="true">{mark[t]}</span>
                      {off && <span className="off" aria-label={off}>≠ code</span>}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </Scroll>
  );
}

export function Predicted({ grid, areas, names, slices }: {
  grid: Record<string, Record<string, Cell>>; areas: string[]; names?: Record<string, string>; slices?: string[][];
}) {
  return (
    <Scroll>
      <table className="grid predicted">
        <thead><tr><th>If this breaks</th>{areas.map((a) => <th key={a}>{names?.[a] ?? a}</th>)}</tr></thead>
        <tbody>
          {areas.map((a) => (
            <tr key={a}>
              <th scope="row">{names?.[a] ?? a}</th>
              {areas.map((b) => {
                const cell = grid[a][b];
                const lost = crosses(slices ?? [], a, b) ? cell.stays : cell.lost;
                return (
                  <td key={b} className="guess">
                    {lost ? <><b>{Math.round(lost * 100)}% lost</b><small>{cell.via.join(", ")}</small></> : <span className="quiet">safe</span>}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </Scroll>
  );
}

const LIMITS = [
  ["Event loop", (w: Worker) => Math.min(1, (w.loop_blocked ?? 0) / 1), (w: Worker) => ((w.loop_blocked ?? 0) > 0.5 ? `stuck ${(w.loop_blocked ?? 0).toFixed(1)} s` : "runs")],
  ["Threads", (w: Worker) => (w.threads ?? 0) / (w.threads_max || 1), (w: Worker) => `${w.threads ?? 0} of ${w.threads_max ?? "?"}`],
  ["Connections", (w: Worker) => (w.connections ?? 0) / (w.connections_max || 1), (w: Worker) => `${w.connections ?? 0} of ${w.connections_max ?? "?"}`],
] as const;

export function Processes({ state }: { state: State }) {
  const all = Object.keys(state.areas).length;
  return (
    <div className="processes">
      {state.workers.map((w) => (
        <div className="process" key={w.name}>
          <b>Process {w.pid}</b>
          <small>{w.areas.length === all ? "serves all six" : w.areas.length ? w.areas.map((a) => state.areas[a]).join(", ") : "starting or draining"}</small>
          {LIMITS.map(([name, level, text]) => (
            <div className="meter" key={name}>
              <span>{name}</span>
              <i className={level(w) >= 0.99 && name !== "Event loop" || level(w) >= 0.9 ? "full" : ""}><u style={{ width: `${Math.min(100, level(w) * 100)}%` }} /></i>
              <span className="num">{text(w)}</span>
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}

export function Source({ text, line }: { text: string; line: number }) {
  const lines = text.split("\n");
  const from = Math.max(0, line - 4);
  return (
    <pre className="source">
      {dedent(lines.slice(from, line + 2)).map((l, i) => (
        <span key={i} className={from + i + 1 === line ? "hit" : ""}><em>{from + i + 1}</em>{l || " "}</span>
      ))}
    </pre>
  );
}

export function FindingItem({ finding, rules, file }: { finding: Finding; rules: Record<string, string>; file?: string }) {
  return (
    <li className="finding">
      <b>{finding.file}:{finding.line}</b> <span className="rule">{rules[finding.rule]}</span>
      <p><Prose text={finding.message} /></p>
      {finding.chain.length > 1 && <p className="chain">{finding.chain.map((s) => `${s.function} (${s.file}:${s.line})`).join(" → ")}</p>}
      {file && <Source text={file} line={finding.line} />}
      <small>{finding.routes.length ? `${finding.rule === "lock-no-limit" ? "The table is used by" : "Reached from"} ${finding.routes.join(", ")}` : "No route was found that uses it."}</small>
    </li>
  );
}

export function Plans({ plan, names, action }: { plan: PlanSearch; names?: Record<string, string>; action?: (index: number) => ReactNode }) {
  const [shown, setShown] = useState(false);
  return (
    <>
      <p>{names ? Object.entries(names).reduce((t, [k, v]) => t.replace(new RegExp(`\\b${k}\\b`, "g"), v), plan.reason) : plan.reason}</p>
      <div className="plans">
        {plan.plans.map((p, i) => (
          <article key={i} className={i ? "plan" : "plan best"}>
            <h4>Plan {i + 1}{i ? "" : ": loses the least"}</h4>
            <ul>
              {p.slices.map((s) => (
                <li key={s.areas.join()}><b>{s.areas.map((a) => names?.[a] ?? a).join(" + ")}</b><small>{s.processes} process{s.processes > 1 ? "es" : ""}, {s.connections} connections, {s.requests_per_minute.toLocaleString()} requests a minute</small></li>
              ))}
            </ul>
            <p className="score"><b>{Math.round(p.score).toLocaleString()}</b> requests lost if each part breaks once for a minute</p>
            {action?.(i)}
          </article>
        ))}
      </div>
      <button className="link" onClick={() => setShown(!shown)}>{shown ? "Hide" : "Show"} how the score is made</button>
      {shown && (
        <div className="note">
          <p>Score = requests lost in other areas if every area breaks once for a minute, plus requests that wait too long during one minute of three times the usual traffic.{plan.today && ` One service scores ${Math.round(plan.today.score).toLocaleString()}.`} The second part is {plan.plans[0]?.peak_loss.toFixed(2)} for plan 1.</p>
          <p><code>{plan.formula}</code></p>
          <p>c is the number of servers of the slice, counted once as processes and once as database connections. {plan.connections.steady} connections in use plus one more copy of the largest slice during a release must fit in {plan.connections.limit} minus {plan.connections.reserved} kept free. {plan.refused} of {plan.groupings} groupings were refused.</p>
        </div>
      )}
    </>
  );
}

export function Terraform({ text }: { text: string }) {
  return (
    <details>
      <summary>Routing rules and service definitions (Terraform, written, never applied)</summary>
      <p><a download="slices.tf" href={`data:text/plain;charset=utf-8,${encodeURIComponent(text)}`}>Download slices.tf</a></p>
      <pre className="source tall">{text}</pre>
    </details>
  );
}
