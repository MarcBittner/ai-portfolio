import { useState } from "react";
import type { Finding, State } from "./types";
import { classes, queue } from "./view";

const LABEL: Record<string, string> = { reproduce: "Confirm", fix: "Fix shipped", pass: "Retest passed", fail: "Retest failed" };

function Row({ f, send }: { f: Finding; send: (path: string, body?: unknown) => void }) {
  const [severity, setSeverity] = useState("high");
  return (
    <tr className={f.status === "closed" ? "done" : ""}>
      <td><strong>{f.id}</strong><small>{f.source}</small></td>
      <td>{f.title}<small>{f.bug_class}</small></td>
      <td>{f.platform}<small>{f.team} team</small></td>
      <td>{f.severity ?? "not set"}</td>
      <td className={f.days_late ? "warn" : ""}>
        {f.status === "closed" ? (f.paid ? `closed, paid $${f.paid}` : "closed") : f.days_late ? `${f.days_late} ${f.days_late === 1 ? "day" : "days"} late` : (f.due ?? "triage now")}
      </td>
      <td className="modes">
        {f.status === "new" && (
          <select aria-label={`${f.id} severity`} value={severity} onChange={(e) => setSeverity(e.target.value)}>
            {["critical", "high", "medium", "low"].map((s) => <option key={s}>{s}</option>)}
          </select>
        )}
        {f.actions.map((a) => (
          <button key={a} aria-label={`${f.id}: ${LABEL[a]}`}
            onClick={() => send(`/api/findings/${f.id}`, { action: a, severity })}>{LABEL[a]}</button>
        ))}
      </td>
    </tr>
  );
}

export function Findings({ state, send }: { state: State; send: (path: string, body?: unknown) => void }) {
  const late = state.findings.filter((f) => f.days_late > 0).length;
  const open = state.findings.filter((f) => f.status !== "closed").length;
  return (
    <>
      <h2>Bug bounty, dependency and code scanning backlog</h2>
      <p className="hint">
        {open} open, {late} past deadline. Fix within 2 days (critical), 7 (high), 30 (medium), 90 (low). Only a passing
        retest closes a finding and releases the payout.
      </p>
      <table>
        <thead><tr><th>ID</th><th>Finding</th><th>Owner</th><th>Severity</th><th>Deadline</th><th>Next step</th></tr></thead>
        <tbody>{queue(state.findings).map((f) => <Row key={f.id} f={f} send={send} />)}</tbody>
      </table>

      <h2>Remove the whole class</h2>
      <p className="hint">
        Repeating now: {classes(state.findings).map(([c, n]) => `${c} (${n})`).join(", ") || "nothing"}. This pre-merge check
        reads the route code and fails on any password route with no bot check.
      </p>
      <p className={state.gate.missing.length ? "gate fail" : "gate pass"}>
        {state.gate.missing.length ? `Merge blocked: ${state.gate.missing.join("; ")}` : "Check passed: every password route has a bot check."}
      </p>
      <button className="primary" disabled={!state.gate.missing.length} onClick={() => send("/api/gate/fix")}>Apply the fix</button>
      <div className="code">
        {Object.entries(state.gate.sources).map(([name, code]) => (
          <div key={name}><small>{name}</small><pre>{code}</pre></div>
        ))}
      </div>
    </>
  );
}
