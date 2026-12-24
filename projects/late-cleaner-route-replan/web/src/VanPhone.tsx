import { useState } from "react";
import type { Night, Offline, QueuedScan, ScanResult } from "./api";
import { keepVan, readVan } from "./store";

const newId = () => ("randomUUID" in crypto ? crypto.randomUUID()
  : "10000000-1000-4000-8000-100000000000".replace(/[018]/g, (c) => (+c ^ (crypto.getRandomValues(new Uint8Array(1))[0] & (15 >> (+c / 4)))).toString(16)));

export function VanPhone({ night, busy, onScans }: {
  night: Night; busy: boolean; onScans: (van: string, scans: QueuedScan[]) => Promise<ScanResult[] | null>;
}) {
  const vans = [...new Set(night.steps.map((s) => s.van))];
  const [picked, setPicked] = useState("");
  const [off, setKept] = useState<Offline | null>(() => readVan(localStorage));
  const setOff = (o: Offline | null) => { setKept(o); keepVan(localStorage, o); };
  const [last, setLast] = useState<{ van: string; scans: QueuedScan[] } | null>(null);
  const [results, setResults] = useState<ScanResult[]>([]);
  const van = off?.van ?? (vans.includes(picked) ? picked : vans[0]);
  const names = new Map(night.orders.map((o) => [o.code, o.customer]));

  if (!van) return <section className="phone"><h3>The van's phone</h3><p className="empty">No route yet. Send one of the options to the vans first.</p></section>;

  // Without signal the phone shows the route it had when the signal went, plus what the driver tapped since.
  const steps = off ? off.steps.map((s) => (off.queue.some((q) => q.position === s.position) ? { ...s, state: "done" as const } : s))
    : night.steps.filter((s) => s.van === van);
  const next = steps.find((s) => s.state === "open");

  const deliver = async (v: string, scans: QueuedScan[]) => {
    const r = await onScans(v, scans);
    if (r) { setResults(r); setLast({ van: v, scans }); }
    return !!r;
  };
  const tap = async () => {
    if (!next) return;
    const scan: QueuedScan = { id: newId(), position: next.position, at: next.at };
    if (next.kind === "stop") scan.order = next.order;
    else {
      const after = steps.filter((s) => s.position > next.position);
      const until = after.findIndex((s) => s.kind === "load");
      scan.orders = (until < 0 ? after : after.slice(0, until)).filter((s) => s.state === "open").map((s) => s.order);
    }
    if (off) setOff({ ...off, queue: [...off.queue, scan] });
    else await deliver(van, [scan]);
  };
  const signal = async () => {
    if (!off) { setOff({ van, steps: night.steps.filter((s) => s.van === van), queue: [] }); setResults([]); return; }
    if (!off.queue.length || (await deliver(off.van, off.queue))) setOff(null);
  };

  return (
    <section className="phone">
      <h3>The van's phone</h3>
      <div className="row">
        <label>Van<select value={van} disabled={!!off} onChange={(e) => { setPicked(e.target.value); setResults([]); }}>
          {vans.map((v) => <option key={v}>{v}</option>)}</select></label>
        <button onClick={signal} disabled={busy} className={off ? "primary" : ""}>{off ? "Signal is back" : "Lose signal"}</button>
      </div>
      {off && <p className="nosignal" role="status">No signal. {off.queue.length} {off.queue.length === 1 ? "scan waits" : "scans wait"} on this phone.</p>}
      <ol className="stops">
        {steps.map((s) => (
          <li key={s.position} className={s.state}>
            <span>{s.clock}</span>
            <span>{s.kind === "load" ? (s.position ? "Back at the hub, load" : "Load at the hub") : `${s.order} ${names.get(s.order) ?? ""}${s.part ? " (part)" : ""}`}</span>
            <small>{s.state === "done" ? "Done" : s.state === "skipped" ? "Skip" : ""}</small>
          </li>
        ))}
      </ol>
      {next ? <button className="primary" disabled={busy} onClick={tap}>{next.kind === "load" ? "Bags loaded" : `Delivered ${next.order}`}</button>
        : <p className="empty">The route is finished.</p>}
      {results.length > 0 && <ul className="results" aria-live="polite">{results.map((r) => <li key={r.id} className={r.result}>{r.text}</li>)}</ul>}
      {last && !off && <button className="link" disabled={busy} onClick={() => deliver(last.van, last.scans)}>Send the last scans a second time</button>}
    </section>
  );
}
