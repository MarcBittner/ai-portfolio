import { useState } from "react";
import { call } from "./api";
import type { Run } from "./App";
import type { Chain, Event, Lot, Message, Unit } from "./types";
import { STATUS_LABEL, describe, words } from "./view";

export function Trace({ lots, units, badge, run }: { lots: Lot[]; units: Unit[]; badge: string; run: Run }) {
  const [picked, setPicked] = useState("CG-7731");
  const lot = lots.find((l) => l.lot === picked) ?? lots[0];
  return (
    <section className="card">
      <h2>A supplier reports a bad lot. Which modules contain it?</h2>
      <label className="block">Lot
        <select value={lot.lot} onChange={(e) => setPicked(e.target.value)}>
          {lots.map((l) => <option key={l.lot} value={l.lot}>{l.lot} ({l.name})</option>)}
        </select>
      </label>
      <p>{lot.name} {lot.pn} rev {lot.rev} from {lot.supplier}. Certificate {lot.cert ?? "missing"}. Status: <strong>{words(lot.status)}</strong>.</p>
      <h3>{lot.used_in.length} module{lot.used_in.length === 1 ? "" : "s"} contain this lot</h3>
      <div className="scroll"><table>
        <thead><tr><th>Serial</th><th>State</th></tr></thead>
        <tbody>{units.filter((u) => lot.used_in.includes(u.serial)).map((u) => (
          <tr key={u.serial}><td>{u.serial}</td><td><span className={`tag ${u.status}`}>{STATUS_LABEL[u.status]}</span></td></tr>
        ))}</tbody>
      </table></div>
      <button onClick={() => run(() => call(`/lots/${lot.lot}/quarantine`, { badge }), `Lot ${lot.lot} quarantined.`)}>Quarantine lot</button>
    </section>
  );
}

export function Feed({ inbox, left, run }: { inbox: Message[]; left: number; run: Run }) {
  return (
    <section className="card">
      <h2>The supplier system is unreliable. The records must not be.</h2>
      <p>It times out, resends, sends old news late and sends junk. Every message is stored once and ends in a visible state.</p>
      <div className="row">
        <button disabled={left === 0} onClick={() => run(() => call("/feed/next", {}))}>Receive next message ({left} left)</button>
        <button className="quiet" onClick={() => run(() => call("/feed/retry", {}))}>Retry failed</button>
      </div>
      <div className="scroll"><table>
        <thead><tr><th>Message</th><th>State</th><th>Tries</th><th>What happened</th></tr></thead>
        <tbody>{inbox.map((m) => (
          <tr key={m.msg_id}><td>{m.msg_id}</td><td>{words(m.status)}</td><td>{m.attempts}</td><td>{m.note}</td></tr>
        ))}</tbody>
      </table></div>
      <p><small>A resent message changes nothing and is noted in Record history.</small></p>
    </section>
  );
}

export function History({ events, run }: { events: Event[]; run: Run }) {
  const [chain, setChain] = useState<Chain>();
  const verify = () => run(async () => setChain(await call<Chain>("/history/verify")));
  return (
    <section className="card">
      <h2>Record history</h2>
      <p>Every action and every refusal. Each record carries a fingerprint of the one before it.</p>
      <div className="row">
        <button onClick={verify}>Verify history</button>
        <button className="quiet" onClick={() => run(async () => { await call("/history/tamper", {}); setChain(undefined); }, "A torque value was edited directly in the database. Now verify.")}>Simulate a database edit</button>
      </div>
      {chain && (
        <p className={`notice ${chain.ok ? "ok" : "bad"}`}>
          {chain.ok ? `All ${chain.records} records match. Latest fingerprint ${chain.head.slice(0, 12)}.` : `History was altered: record ${chain.broken_at} no longer matches its fingerprint.`}
        </p>
      )}
      <div className="scroll"><table>
        <thead><tr><th>#</th><th>Time (UTC)</th><th>Who</th><th>Action</th><th>Unit</th><th>Detail</th></tr></thead>
        <tbody>{events.map((e) => (
          <tr key={e.seq}>
            <td>{e.seq}</td><td>{e.at.slice(11, 19)}</td><td>{e.actor}</td><td>{words(e.action)}</td><td>{e.serial ?? ""}</td><td>{describe(e)}</td>
          </tr>
        ))}</tbody>
      </table></div>
    </section>
  );
}
