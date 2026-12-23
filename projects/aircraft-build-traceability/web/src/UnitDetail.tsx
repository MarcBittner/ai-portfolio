import { useState } from "react";
import { call } from "./api";
import type { Run } from "./App";
import type { Draft, Ncr, Unit } from "./types";
import { STATUS_LABEL, nextStep, openNcr, words } from "./view";

export function UnitDetail({ unit, badge, run }: { unit: Unit; badge: string; run: Run }) {
  const [lot, setLot] = useState("");
  const [torque, setTorque] = useState("");
  const next = nextStep(unit);
  const base = `/units/${unit.serial}`;

  return (
    <section className="card">
      <h2>{unit.serial} <span className={`tag ${unit.status}`}>{STATUS_LABEL[unit.status]}</span></h2>
      {unit.blockers.length > 0 && <ul className="blockers">{unit.blockers.map((b) => <li key={b}>{b}</li>)}</ul>}
      {unit.released_by && <p>Released by {unit.released_by}.</p>}

      <h3>Parts installed</h3>
      <div className="scroll"><table>
        <thead><tr><th>Part</th><th>Lot</th><th>Rev</th><th>Certificate</th><th>Lot status</th></tr></thead>
        <tbody>{unit.installs.map((i) => (
          <tr key={i.pn}>
            <td>{i.name} <small>{i.pn}</small></td>
            <td>{i.lot ?? "not installed"}</td>
            <td>{i.rev ?? `needs ${i.required_rev}`}</td>
            <td>{i.cert ?? "none"}</td>
            <td>{i.status ? words(i.status) : ""}</td>
          </tr>
        ))}</tbody>
      </table></div>
      {!unit.released_by && (
        <form className="row" onSubmit={(e) => { e.preventDefault(); run(() => call(`${base}/install`, { badge, lot }), `Lot ${lot.toUpperCase()} installed.`); }}>
          <label>Scan lot number <input value={lot} onChange={(e) => setLot(e.target.value)} placeholder="TB-5541" required /></label>
          <button>Install part</button>
        </form>
      )}

      <h3>Operations</h3>
      <div className="scroll"><table>
        <thead><tr><th>#</th><th>Step</th><th>Measured</th><th>Signed by</th></tr></thead>
        <tbody>{unit.steps.map((s) => (
          <tr key={s.seq}>
            <td>{s.seq}</td>
            <td>{s.name}{s.lo !== null && <small> limit {s.lo} to {s.hi}</small>}</td>
            <td>{s.value ?? ""}</td>
            <td>{s.signed_by ?? (openNcr(unit, s.seq) ? "held by NCR" : "")}</td>
          </tr>
        ))}</tbody>
      </table></div>
      {next && !openNcr(unit, next.seq) && (
        <form className="row" onSubmit={(e) => {
          e.preventDefault();
          run(async () => {
            const r = await call<{ ncr: number | null }>(`${base}/steps/${next.seq}`, { badge, value: next.kind === "torque" ? Number(torque) : null });
            if (r.ncr) throw new Error(`Torque is out of limits. NCR-${r.ncr} opened and the step is left unsigned.`);
          }, `Step ${next.seq} signed.`);
        }}>
          {next.kind === "torque" && <label>Measured torque (Nm) <input type="number" step="0.1" min="0" value={torque} onChange={(e) => setTorque(e.target.value)} required /></label>}
          <button>Sign step {next.seq}</button>
        </form>
      )}

      {unit.ncrs.length > 0 && <h3>Nonconformances</h3>}
      {unit.ncrs.map((n) => <NcrCard key={n.id} ncr={n} badge={badge} run={run} />)}

      <div className="row end">
        {!unit.released_by && <button onClick={() => run(() => call(`${base}/release`, { badge }), `${unit.serial} released.`)}>Release unit</button>}
        <a href={`/api${base}/record`}>Download as-built record</a>
      </div>
    </section>
  );
}

function NcrCard({ ncr, badge, run }: { ncr: Ncr; badge: string; run: Run }) {
  const [reason, setReason] = useState("");
  const [draft, setDraft] = useState<Draft>();
  const close = (choice: "rework" | "use_as_is") =>
    run(() => call(`/ncrs/${ncr.id}/disposition`, { badge, choice, reason }), `NCR-${ncr.id} closed: ${words(choice)}.`);
  return (
    <div className="ncr">
      <p><strong>NCR-{ncr.id}</strong> step {ncr.seq}, measured {ncr.value}, opened by {ncr.opened_by}.</p>
      {ncr.disposition ? (
        <p>Closed by {ncr.closed_by}: {words(ncr.disposition)}. {ncr.reason}</p>
      ) : (
        <>
          <button className="quiet" onClick={() => run(async () => setDraft(await call<Draft>(`/ncrs/${ncr.id}/draft`, {})))}>Draft write-up with AI</button>
          {draft && <blockquote>{draft.text}<footer>{draft.source}. {draft.checked}.</footer></blockquote>}
          <label className="block">Engineering reason
            <input value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Why this disposition is safe" />
          </label>
          <div className="row">
            <button onClick={() => close("rework")}>Send to rework</button>
            <button className="quiet" onClick={() => close("use_as_is")}>Use as is</button>
          </div>
        </>
      )}
    </div>
  );
}
