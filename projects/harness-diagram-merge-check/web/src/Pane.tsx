import { useEffect, useRef, useState, type PointerEvent } from "react";
import { makeId, overlay, type SeatLink } from "./link";
import type { Doc, Node, Value, Wire } from "./types";

export const SEATS = { harness: "Harness engineer", payload: "Payload engineer" } as const;
const GAUGES = [22, 20, 18, 16, 14, 12, 10, 8];
const FUSES = [3, 5, 7.5, 10, 15, 20, 25, 30, 40, 50, 60];
const STATUS = { connecting: "Connecting", live: "Live", offline: "Working offline", lost: "Connection lost, retrying" };

function NumberField({ label, value, step, onSave }: { label: string; value: number; step: number; onSave: (v: number) => void }) {
  const [draft, setDraft] = useState<string | null>(null);
  const save = () => {
    const n = Number(draft);
    if (draft !== null && draft.trim() && Number.isFinite(n) && n !== value) onSave(n);
    setDraft(null);
  };
  return (
    <label>{label}
      <input type="number" step={step} value={draft ?? value} onChange={(e) => setDraft(e.target.value)} onBlur={save}
        onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur(); }} />
    </label>
  );
}

function path(doc: Doc, w: Wire): { d: string; mid: [number, number] } {
  const [x1, y1] = doc.nodes[w.a].pos, [x2, y2] = doc.nodes[w.b].pos;
  const twins = Object.values(doc.wires).filter((o) => [o.a, o.b].sort().join() === [w.a, w.b].sort().join());
  const bend = twins.indexOf(w) * 80 * (w.a < w.b ? 1 : -1);
  const len = Math.hypot(x2 - x1, y2 - y1) || 1;
  const cx = (x1 + x2) / 2 - ((y2 - y1) / len) * bend, cy = (y1 + y2) / 2 + ((x2 - x1) / len) * bend;
  return { d: `M${x1} ${y1} Q${cx} ${cy} ${x2} ${y2}`, mid: [(x1 + x2) / 4 + cx / 2, (y1 + y2) / 4 + cy / 2] };
}

export function Pane({ link, selected, onSelect }: { link: SeatLink; selected: string | null; onSelect: (key: string | null) => void }) {
  const svg = useRef<SVGSVGElement>(null);
  const [drag, setDrag] = useState<{ key: string; pos: [number, number]; moved: boolean } | null>(null);
  const state = link.state!;
  let doc = overlay(state.doc, link.pending);
  if (drag) doc = { ...doc, nodes: { ...doc.nodes, [drag.key]: { ...doc.nodes[drag.key], pos: drag.pos } } };
  const waiting = new Set(link.pending.map((op) => (op.kind === "add" ? op.wire.id : op.key)));
  const unsolved = link.pending.some((op) => op.kind !== "set" || op.field !== "pos");
  const bad = new Set(state.solved.findings.map((f) => f.target));
  const others = new Set(state.peers.filter((p) => p.seat !== link.seat).map((p) => p.selected));

  const focus = Object.values(doc.nodes).find((n) => bad.has(n.id))?.pos[0] ?? 340;
  // Narrow screens scroll the drawing sideways; keep the failing part in view.
  useEffect(() => {
    const box = svg.current!.parentElement!;
    box.scrollLeft = (focus / 620) * box.scrollWidth - box.clientWidth / 2;
  }, [focus]);

  const point = (e: PointerEvent): [number, number] => {
    const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.current!.getScreenCTM()!.inverse());
    return [Math.round(Math.min(590, Math.max(50, p.x))), Math.round(Math.min(320, Math.max(20, p.y)))];
  };
  const drop = () => {
    if (drag?.moved) link.edit({ kind: "set", target: "node", key: drag.key, field: "pos", value: drag.pos });
    setDrag(null);
  };
  const wire = selected ? doc.wires[selected] : undefined;
  const node = selected ? doc.nodes[selected] : undefined;
  const set = (target: "wire" | "node", field: string) => (value: Value) =>
    link.edit({ kind: "set", target, key: selected!, field, value });

  return (
    <section className={`pane ${link.seat} ${link.status}`} aria-label={SEATS[link.seat]}>
      <header>
        <h2>{SEATS[link.seat]}</h2>
        <span className="status" role="status">{STATUS[link.status]}{link.pending.length > 0 && `, ${link.pending.length} ${link.pending.length === 1 ? "edit" : "edits"} waiting`}</span>
        {link.status === "offline" ? <button onClick={() => link.connect()}>Reconnect</button>
          : <button onClick={() => link.goOffline()}>Work offline</button>}
      </header>
      {link.notice && <p className="notice" role="alert">{link.notice}</p>}
      <div className="canvas">
        <svg ref={svg} viewBox="0 0 620 340" role="group" aria-label="Harness drawing"
          onPointerMove={(e) => { if (drag) setDrag({ ...drag, pos: point(e), moved: true }); }}
          onPointerUp={drop} onPointerCancel={() => setDrag(null)}>
          {Object.values(doc.wires).map((w) => {
            const { d } = path(doc, w);
            const cls = ["wire", bad.has(w.id) && "bad", waiting.has(w.id) && "waiting", selected === w.id && "selected"].filter(Boolean).join(" ");
            return (
              <g key={w.id} className={cls}>
                {others.has(w.id) && <path d={d} className="other" />}
                <path d={d} className="copper" style={{ strokeWidth: 1.6 + (22 - w.awg) * 0.4 }} />
              </g>
            );
          })}
          {Object.values(doc.wires).map((w) => {
            const [x, y] = path(doc, w).mid;
            const s = state.solved.wires[w.id];
            const [dx, dy] = [0, 1].map((i) => Math.abs(doc.nodes[w.a].pos[i] - doc.nodes[w.b].pos[i]));
            // A label would hide a level wire: long ones carry it below, short ones above the parts.
            const flat = dy < 30 ? (dx > 200 ? -26 : 38) : 0;
            return (
              <g key={w.id} className={`tag${selected === w.id ? " selected" : ""}`} transform={`translate(${x} ${y - flat})`}
                role="button" tabIndex={0} aria-label={`Wire ${w.label}`} onClick={() => onSelect(w.id)}
                onKeyDown={(e) => { if (e.key === "Enter") onSelect(w.id); }}>
                <rect x={-41} y={-16} width={82} height={32} rx={3} />
                <text y={-3}>{w.label} · {w.awg} AWG</text>
                <text y={11} className="reading">{unsolved || !s ? "not solved yet" : state.solved.ok ? `${Math.abs(s.amps).toFixed(1)} A · ${s.temp.toFixed(0)} °C` : "no solution"}</text>
              </g>
            );
          })}
          {Object.values(doc.nodes).map((n: Node) => {
            const volts = state.solved.nodes[n.id]?.volts;
            const cls = ["node", n.kind, bad.has(n.id) && !unsolved && "bad", waiting.has(n.id) && "waiting",
              selected === n.id && "selected", others.has(n.id) && "watched"].filter(Boolean).join(" ");
            return (
              <g key={n.id} className={cls} transform={`translate(${n.pos[0]} ${n.pos[1]})`} role="button" tabIndex={0}
                aria-label={n.label} onKeyDown={(e) => { if (e.key === "Enter") onSelect(n.id); }}
                onPointerDown={(e) => { onSelect(n.id); svg.current!.setPointerCapture(e.pointerId); setDrag({ key: n.id, pos: doc.nodes[n.id].pos, moved: false }); }}>
                <rect x={-46} y={-19} width={92} height={38} rx={n.kind === "load" ? 3 : 10} />
                <text y={-4}>{n.label}</text>
                <text y={11} className="reading">{n.power ? `${n.power} W · ` : ""}{unsolved ? "? V" : volts === undefined ? "no supply" : `${volts.toFixed(1)} V`}</text>
              </g>
            );
          })}
        </svg>
      </div>
      <div className="inspector" key={selected}>
        {wire && <>
          <strong>{wire.label}</strong>
          <label>Gauge
            <select value={wire.awg} onChange={(e) => set("wire", "awg")(Number(e.target.value))}>
              {GAUGES.map((g) => <option key={g} value={g}>{g} AWG</option>)}
            </select>
          </label>
          <NumberField label="Length, m" value={wire.length} step={0.1} onSave={set("wire", "length")} />
          <label>Fuse
            <select value={wire.fuse ?? ""} onChange={(e) => set("wire", "fuse")(e.target.value ? Number(e.target.value) : null)}>
              <option value="">none</option>
              {FUSES.map((f) => <option key={f} value={f}>{f} A</option>)}
            </select>
          </label>
          <label>Bundle
            <select value={wire.bundle ?? ""} onChange={(e) => set("wire", "bundle")(e.target.value || null)}>
              <option value="">none</option><option>mast</option><option>deck</option>
            </select>
          </label>
          <button onClick={() => { link.edit({ kind: "remove", key: wire.id }); onSelect(null); }}>Delete wire</button>
        </>}
        {node && <>
          <strong>{node.label}</strong>
          {node.kind === "load" && <>
            <NumberField label="Power, W" value={node.power!} step={5} onSave={set("node", "power")} />
            <NumberField label="Minimum, V" value={node.min_v!} step={0.5} onSave={set("node", "min_v")} />
          </>}
          <label>New wire to
            <select value="" onChange={(e) => {
              const id = `w-${makeId(8)}`;
              link.edit({ kind: "add", wire: { id, a: node.id, b: e.target.value, awg: 16, length: 3, fuse: 7.5, bundle: null } });
              onSelect(id);
            }}>
              <option value="" disabled>choose a part</option>
              {Object.values(doc.nodes).filter((n) => n.id !== node.id).map((n) => <option key={n.id} value={n.id}>{n.label}</option>)}
            </select>
          </label>
        </>}
        {!wire && !node && <span>Select a wire label or a part to edit it. Drag a part to move it.</span>}
      </div>
    </section>
  );
}
