import { useState } from "react";
import { call } from "./api";
import type { Act } from "./App";
import type { Action, Call, Evidence, Run } from "./types";
import { clock, grouped, LABEL, money, readable } from "./view";

const show = (c: Call | null) => (c ? <>{money(c.amount_cents)}<small>{c.tool}</small></> : "nothing");

function Decide({ run, a, busy, act }: { run: number; a: Action; busy: boolean; act: Act }) {
  const [report, setReport] = useState<Evidence | null>(null);
  const [error, setError] = useState("");
  const base = `/api/runs/${run}/actions/${a.id}`;

  if (a.verdict === "reapprove") {
    return <div className="row">
      <button className="main" disabled={busy}
        onClick={() => act(`/api/runs/${run}/approve`, { items: [{ id: a.id, digest: a.digest }] })}>
        Approve {a.kind === "credit" ? money(a.current_call!.amount_cents) : "message"}</button>
      <button disabled={busy} onClick={() => act(`${base}/reject`, {})}>Reject</button>
    </div>;
  }
  const show = a.sent_call?.tool === "gift_card.load" ? "Show till report" : "Show billing statement";
  return <>
    <div className="row">
      <button disabled={busy} onClick={() => call<Evidence>(`${base}/evidence`).then(setReport, (e) => setError(e.message))}>
        {show}</button>
      <button disabled={busy} onClick={() => act(`${base}/outcome`, { landed: true })}>It went through</button>
      <button disabled={busy} onClick={() => act(`${base}/outcome`, { landed: false })}>It did not go through</button>
    </div>
    {error && <p className="msg bad">{error}</p>}
    {report && <div className="report"><b>{report.title}</b>
      <ul>{report.rows.map((r, i) => <li key={i}>{clock(r.at)} {money(r.amount_cents)}</li>)}
        {!report.rows.length && <li>No entries</li>}</ul>
      <p>{report.note} The call in question was {money(a.sent_call!.amount_cents)} at {clock(a.attempt_at!)}.</p></div>}
  </>;
}

export function RunTable({ run, busy, act }: { run: Run; busy: boolean; act: Act }) {
  const [toggled, setToggled] = useState<Record<string, boolean>>({});
  return <section>
    {grouped(run.actions).map((g) => {
      const open = toggled[g.key] ?? (g.key === "person" || g.key === "worker");
      return <div key={g.key} className={`group ${g.key}`}>
        <h2><button aria-expanded={open} onClick={() => setToggled({ ...toggled, [g.key]: !open })}>
          <span aria-hidden="true">{open ? "−" : "+"}</span> {g.title} <span className="count">{g.items.length}</span></button></h2>
        {open && <div className="scroll"><table className="calls cards">
          <thead><tr><th>Member</th><th>What may happen</th><th>Approved</th><th>As of now</th><th>Journal</th></tr></thead>
          <tbody>{g.items.map((a) => <tr key={a.id}>
            <td><span className="id">{a.member}</span><small>{a.plan} {a.kind}</small></td>
            <td className="why"><b className={`v ${a.verdict}`}>{LABEL[a.verdict]}</b>
              <p>{readable(a.reason)}.</p>
              {a.needs_person && <Decide run={run.id} a={a} busy={busy} act={act} />}</td>
            <td data-label="Approved">{a.approval ? <>{show(a.approval.call)}<small>{clock(a.approval.at)}</small></> : "not yet"}</td>
            <td data-label="As of now">{a.receipt ? <small>settled</small> : show(a.current_call)}
              {!a.receipt && a.changes.map((c) => <small key={c} className="changed">{c}</small>)}</td>
            <td data-label="Journal">{a.receipt ? <>receipt<small>{a.receipt}</small></>
              : a.attempt_at ? <>left, no receipt<small>{clock(a.attempt_at)}</small><small>{a.key}</small></> : "never sent"}</td>
          </tr>)}</tbody></table></div>}
      </div>;
    })}
    {run.left_out.length > 0 && <p className="left">Left out when the run was planned: {run.left_out.map((o) =>
      `${o.member} (${o.reason})`).join(", ")}.</p>}
  </section>;
}
