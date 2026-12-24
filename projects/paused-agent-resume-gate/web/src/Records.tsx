import { useState } from "react";
import type { Act } from "./App";
import type { Member, State } from "./types";
import { cents, money } from "./view";

function Row({ m, run, busy, act }: { m: Member; run: number; busy: boolean; act: Act }) {
  const [f, setF] = useState({ dues: (m.dues_cents / 100).toFixed(2), pays: m.pays, status: m.status, desk: m.desk_credit });
  const dues = cents(f.dues);
  const dirty = dues !== m.dues_cents || f.pays !== m.pays || f.status !== m.status || f.desk !== m.desk_credit;
  const pick = (k: "pays" | "status" | "desk", label: string, options: string[]) =>
    <select aria-label={`${label} for ${m.id}`} value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })}>
      {options.map((o) => <option key={o} value={o}>{o || "none"}</option>)}</select>;
  return <tr>
    <td><span className="id">{m.id}</span><small>{m.plan}</small></td>
    <td data-label="Monthly dues"><input aria-label={`Monthly dues for ${m.id}`} aria-invalid={dues === null} inputMode="decimal" size={7} value={f.dues}
      onChange={(e) => setF({ ...f, dues: e.target.value })} /></td>
    <td data-label="Pays by">{pick("pays", "Pays by", ["autopay", "till"])}</td>
    <td data-label="Status">{pick("status", "Status", ["active", "paused", "cancelled"])}</td>
    <td data-label="Front desk credit">{pick("desk", "Front desk credit", ["", "Pool", "Courts", "Gym floor"])}</td>
    <td><button disabled={busy || !dirty || dues === null} onClick={() => act(`/api/members/${m.id}?run=${run}`,
      { dues_cents: dues, pays: f.pays, status: f.status, desk_credit: f.desk })}>Save</button></td>
  </tr>;
}

export function Records({ state, busy, act }: { state: State; busy: boolean; act: Act }) {
  const { policy, run, members } = state;
  const [text, setText] = useState(policy.text);
  const t = policy.terms;
  const terms: [string, string, string][] = [
    ["Closure must last", `${t.min_days.value} days`, t.min_days.quote],
    ["Share of daily dues", `${t.percent.value}%`, t.percent.quote],
    ["Largest credit", t.cap_cents.value === null ? "no limit" : money(t.cap_cents.value), t.cap_cents.quote],
    ["Approval valid for", `${t.approval_hours.value} hours`, t.approval_hours.quote],
  ];
  return <>
    <section>
      <h2>Member records</h2>
      <p>Change a record while run {run.id} is paused, then look at that run again. Its verdicts are worked out fresh each time.</p>
      <div className="scroll"><table className="cards">
        <thead><tr><th>Member</th><th>Monthly dues</th><th>Pays by</th><th>Status</th><th>Front desk credit</th><th></th></tr></thead>
        <tbody>{members.map((m) => <Row key={m.id + JSON.stringify(m)} m={m} run={run.id} busy={busy} act={act} />)}</tbody>
      </table></div>
    </section>
    <section>
      <h2>Credit policy, version {policy.version}</h2>
      <label htmlFor="policy">The text the policy reader works from</label>
      <textarea id="policy" rows={5} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)} />
      <div className="row"><button className="main" disabled={busy || !text.trim()}
        onClick={() => act(`/api/policy?run=${run.id}`, { text })}>{busy ? "Reading" : "Save and read policy"}</button></div>
      <p className="msg">{policy.reader === "rules" ? <><b>Read by plain rules.</b> {policy.note}.</>
        : <><b>Read by {policy.reader}</b> in {policy.ms} ms. {policy.note}.</>}
        {" "}{state.model_connected && policy.note === "No model is connected"
          ? "A model address is set now. Save the policy to have it read." : ""} Resuming a run never reads the policy again.</p>
      <div className="scroll"><table className="cards"><thead><tr><th>Term</th><th>Value</th><th>Found in</th></tr></thead>
        <tbody>{terms.map(([k, v, quote]) => <tr key={k}><td>{k}</td><td data-label="Value"><b>{v}</b></td><td className="why" data-label="Found in">{quote}</td></tr>)}</tbody>
      </table></div>
    </section>
  </>;
}
