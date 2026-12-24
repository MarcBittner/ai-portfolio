import { useEffect, useState } from "react";
import { call } from "./api";
import type { Acceptance, Ask, Case, Group, Repair } from "./types";

interface Props {
  group?: Group; failing?: Case; ask: Ask; busy: boolean;
  onRepair: (policy: string) => void; onSign: (a: Acceptance) => void; onUnsign: (caller: string) => void;
}

const answer = (r: boolean | null) => (r === null ? "cannot tell" : r ? "true" : "false");

export function Detail({ group, failing, ask, busy, onRepair, onSign, onUnsign }: Props) {
  const [repairs, setRepairs] = useState<Repair[]>();
  const [error, setError] = useState("");
  const [by, setBy] = useState("");
  const [reason, setReason] = useState("");
  const wanted = failing ? true : group?.status === "refused" && group.listed;
  const id = failing?.name ?? group?.id ?? "";

  useEffect(() => {
    if (!wanted) return;
    let live = true;
    call<Repair[]>("/api/repairs", { ...ask, kind: failing ? "case" : "caller", id })
      .then((r) => live && setRepairs(r), (e: Error) => live && setError(e.message));
    return () => { live = false; };
    // The parent remounts this panel whenever the caller or the policy changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ask.target, ask.days, ask.log, ask.org, id]);

  return (
    <section className="detail">
      <h2>{group?.name ?? failing?.name}</h2>
      <p>{group?.why ?? failing?.why}{group?.impact && ` If it stops: ${group.impact}`}</p>
      {group && <p className="fine">{group.caller}</p>}
      {failing && <p className="fine">{failing.stopped_by}</p>}

      {group && group.trace.length > 0 && <>
        <h3>How {group.sid} reads this call</h3>
        <p className="fine">{group.actions.join(", ")}. A deny applies when every line is true. Attached at {group.node}.</p>
        <div className="scroll"><table className="trace">
          <thead><tr><th>Test</th><th>Policy says</th><th>The call has</th><th>Result</th></tr></thead>
          <tbody>{group.trace.map((t) => <tr key={t.operator + t.key}>
            <td data-label="Test">{t.key}<small>{t.operator}</small></td><td data-label="Policy says" className="mono">{t.wanted.join(", ")}</td>
            <td data-label="The call has" className="mono">{t.logged}</td><td data-label="Result">{answer(t.result)}</td></tr>)}</tbody>
        </table></div>
        <details><summary>The logged record</summary><pre>{JSON.stringify(group.example, null, 2)}</pre></details>
      </>}

      {wanted && <>
        <h3>Repairs, each one tested on this log window and the listed cases</h3>
        {error && <p role="alert">{error}</p>}
        {!repairs && !error && <p role="status">Testing the repairs...</p>}
        {repairs?.length === 0 && <p>No repair this tool knows makes this call work. Edit the policy below and replay it.</p>}
        <div className="repairs">{repairs?.map((r) => (
          <article key={r.kind} className={r.safe ? "safe" : "costly"}>
            <h4>{r.label}</h4>
            <p>{r.detail}</p>
            <p>{r.fixes.length ? `Repairs: ${r.fixes.join(", ")}.` : "Gets past this rule, but another rule still refuses the call."}</p>
            {r.opens.length > 0 && <p className="bad">Reopens: {r.opens.join("; ")}.</p>}
            {r.breaks.length > 0 && <p className="bad">Newly breaks: {r.breaks.join("; ")}.</p>}
            {r.safe && <p className="ok">Reopens no listed theft path. Breaks no logged call that works.</p>}
            {r.wide && !r.opens.length && !r.breaks.length
              && <p className="warn">No listed case catches this one, but it trusts more than this job needs. Your call.</p>}
            <button disabled={busy} className={r.safe ? "" : "quiet"} onClick={() => onRepair(r.policy)}>
              {r.safe ? "Use this repair" : "Use it anyway"}</button>
          </article>))}</div>
      </>}

      {group?.status === "unknown" && <p>Add the missing fact to the organization map below, or change the rule so that it does
        not depend on it. A signature cannot settle this.</p>}

      {group?.status === "accepted" && <>
        <p className="ok">{group.note}</p>
        <button className="quiet" onClick={() => onUnsign(group.caller)}>Withdraw the signature</button></>}

      {group?.status === "refused" && group.note && <p className="warn">{group.note}</p>}
      {group?.status === "refused" && !group.listed && <form onSubmit={(e) => {
        e.preventDefault();
        if (by.trim().length < 2 || reason.trim().length < 10)
          return setError("Write who signs, and a reason of at least 10 characters.");
        setError("");
        onSign({ caller: group.caller, actions: group.actions, by: by.trim(), reason: reason.trim() });
      }}>
        <h3>Nobody owns this caller, so no repair is offered</h3>
        <p>Either it should stop, and someone signs for that, or it is real work and belongs on the workload list in the
          organization map. The signature covers {group.actions.join(", ")} and lapses if the rule later refuses more.</p>
        <label>Signed by <input required minLength={2} maxLength={80} value={by} onChange={(e) => setBy(e.target.value)} /></label>
        <label>Reason <input required minLength={10} maxLength={400} value={reason}
          onChange={(e) => setReason(e.target.value)} /></label>
        {error && <p role="alert">{error}</p>}
        <div className="row">
          <button disabled={busy}>Refuse on purpose</button>
          <button type="button" className="quiet" onClick={() => {
            setBy("Platform on call"); setReason("Unowned long-lived key used from an unknown address. It should stop working.");
          }}>Fill in an example</button>
        </div>
      </form>}
    </section>
  );
}
