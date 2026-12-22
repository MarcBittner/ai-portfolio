import { useEffect, useState } from "react";
import { call } from "./api.js";

interface State {
  serviceDown: boolean; deliverTwice: boolean; publish: string; lost: number; duplicatesIgnored: number; readsFrom: string;
  missing: number[]; waiting: number; monolithRows: number; serviceRows: number; message?: string;
}

export function Cutover() {
  const [s, setS] = useState<State>();
  const send = (body: object) => void call<State>("/api/cutover", body).then(setS);
  useEffect(() => {
    void call<State>("/api/cutover").then(setS);
  }, []);
  if (!s) return <p>Loading…</p>;
  const settings = (change: Partial<State>) => {
    const next = { ...s, ...change };
    setS(next);
    send({ action: "settings", serviceDown: next.serviceDown, deliverTwice: next.deliverTwice, publish: next.publish });
  };

  return (
    <div className="card">
      <h2>Move bug reports into their own service</h2>
      <p className="muted">Bug reports are the hardest module to separate (see the first tab), so this is the case worth proving. The monolith still takes every write. The new service has its own database and is fed by events. Reads move only when the two copies match.</p>
      <div className="row">
        <label>How the monolith publishes{" "}
          <select value={s.publish} onChange={(e) => settings({ publish: e.target.value })}>
            <option value="outbox">Outbox in the same transaction</option>
            <option value="direct">Direct call after saving</option>
          </select>
        </label>
        <label><input type="checkbox" checked={s.serviceDown} onChange={(e) => settings({ serviceDown: e.target.checked })} /> Bug service is down</label>
        <label><input type="checkbox" checked={s.deliverTwice} onChange={(e) => settings({ deliverTwice: e.target.checked })} /> Deliver every event twice</label>
      </div>
      <div className="row">
        <button onClick={() => send({ action: "file" })}>File 10 bug reports</button>
        <button onClick={() => send({ action: "relay" })}>Run the relay</button>
        <button onClick={() => send({ action: "switch" })}>Switch reads</button>
        <button onClick={() => send({ action: "reset" })}>Start over</button>
      </div>
      <p role="status" className="message">{s.message}</p>
      <dl>
        {[["In the monolith", s.monolithRows], ["In the bug service", s.serviceRows], ["Missing or different", s.missing.length], ["Events waiting", s.waiting], ["Updates lost for good", s.lost], ["Repeats ignored", s.duplicatesIgnored], ["Reads come from", s.readsFrom]].map(([k, v]) => (
          <div key={k}><dt>{k}</dt><dd>{v}</dd></div>))}
      </dl>
    </div>
  );
}
