import { useEffect, useMemo, useRef, useState } from "react";
import type { Design, Finding, Ghost, Layout } from "./types";
import { computeWires, findingNets, kindOf, netsTouching, partSize } from "./wires";

interface Props {
  design: Design;
  layout: Layout;
  findings: Finding[];
  ghost: Ghost | null;
  selected: string | null;
  highlight: string[];
  onSelect: (id: string) => void;
  onHover: (nets: string[]) => void;
}

interface View {
  x: number;
  y: number;
  w: number;
  h: number;
}

function Glyph({ kind, w, h }: { kind: string; w: number; h: number }) {
  if (kind === "C")
    return (
      <g className="glyph">
        <line x1={-10} x2={10} y1={-3} y2={-3} />
        <line x1={-10} x2={10} y1={3} y2={3} />
      </g>
    );
  if (kind === "R")
    return <polyline className="glyph" points={`${-w / 2 + 4},0 -12,0 -8,-5 -2,5 4,-5 10,5 12,0 ${w / 2 - 4},0`} />;
  if (kind === "D")
    return (
      <g className="glyph">
        <polygon points="-7,-6 -7,6 5,0" />
        <line x1={7} x2={7} y1={-6} y2={6} />
      </g>
    );
  return <rect className="glyph" x={-w / 2 + 6} y={-h / 2 + 6} width={w - 12} height={h - 12} rx={2} />;
}

export function Canvas({ design, layout, findings, ghost, selected, highlight, onSelect, onHover }: Props) {
  const shown = ghost ? ghost.design : design;
  const positions = useMemo(() => ({ ...layout.parts, ...(ghost?.positions ?? {}) }), [layout, ghost]);
  const wires = useMemo(() => computeWires(shown, positions, layout.buses), [shown, positions, layout]);
  const home: View = { x: 0, y: 0, w: layout.width, h: layout.height };
  const [view, setView] = useState<View>(home);
  const drag = useRef<{ x: number; y: number; view: View } | null>(null);
  const svg = useRef<SVGSVGElement>(null);

  const zoom = (factor: number, at?: [number, number]) =>
    setView((v) => {
      const cx = at ? v.x + at[0] * v.w : v.x + v.w / 2;
      const cy = at ? v.y + at[1] * v.h : v.y + v.h / 2;
      const w = Math.min(layout.width * 2, Math.max(layout.width / 5, v.w * factor));
      const k = w / v.w;
      return { x: cx - (cx - v.x) * k, y: cy - (cy - v.y) * k, w, h: v.h * k };
    });

  useEffect(() => {
    const el = svg.current;
    if (!el) return;
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const r = el.getBoundingClientRect();
      const at: [number, number] | undefined = r.width ? [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height] : undefined;
      zoom(e.deltaY > 0 ? 1.1 : 0.9, at);
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, [layout.width]);

  const lit = new Set(highlight);
  const selectedFinding = findings.find((f) => f.id === selected) ?? null;
  const selectedRef = selectedFinding?.ref ?? null;
  const litParts = new Set<string>();
  for (const net of lit) for (const p of shown.nets[net] ?? []) litParts.add(p.ref);

  const pinAt = (f: Finding): [number, number] | null => {
    const pos = positions[f.ref];
    if (pos) {
      const { w, h } = partSize(f.ref);
      return [pos[0] + w / 2, pos[1] - h / 2];
    }
    const bus = wires.buses.find((b) => b.net === f.ref || b.net === f.net);
    return bus ? [(bus.x1 + bus.x2) / 2, bus.y] : null;
  };

  return (
    <div className="canvas-wrap" data-t="canvas">
      <div className="canvas-tools">
        <button type="button" aria-label="Zoom in" onClick={() => zoom(0.8)}>
          +
        </button>
        <button type="button" aria-label="Zoom out" onClick={() => zoom(1.25)}>
          -
        </button>
        <button type="button" aria-label="Reset view" onClick={() => setView(home)}>
          Fit
        </button>
        <span className="hint">Drag to pan, scroll to zoom, hover a wire or a finding to light its net.</span>
      </div>
      <svg
        ref={svg}
        className="canvas"
        role="img"
        aria-label="System schematic of the sensor board"
        viewBox={`${view.x} ${view.y} ${view.w} ${view.h}`}
        onPointerDown={(e) => {
          drag.current = { x: e.clientX, y: e.clientY, view };
        }}
        onPointerMove={(e) => {
          const d = drag.current;
          const r = svg.current?.getBoundingClientRect();
          if (!d || !r || !r.width) return;
          setView({
            ...d.view,
            x: d.view.x - ((e.clientX - d.x) / r.width) * d.view.w,
            y: d.view.y - ((e.clientY - d.y) / r.height) * d.view.h,
          });
        }}
        onPointerUp={() => {
          drag.current = null;
        }}
        onPointerLeave={() => {
          drag.current = null;
        }}
      >
        <g className="wires">
          {wires.buses.map((b) => (
            <g
              key={b.net}
              data-net={b.net}
              className={lit.has(b.net) ? "net lit" : "net"}
              onPointerEnter={() => onHover([b.net])}
              onPointerLeave={() => onHover([])}
            >
              <line className="bus-hit" x1={b.x1 - 8} x2={b.x2 + 8} y1={b.y} y2={b.y} />
              <line className="bus" x1={b.x1} x2={b.x2} y1={b.y} y2={b.y} />
              <text className="net-label" x={b.x1} y={b.y - 8}>
                {b.net}
              </text>
              {wires.stubs
                .filter((s) => s.net === b.net)
                .map((s) => (
                  <g key={s.ref}>
                    <line className="stub" x1={s.x} x2={s.x} y1={s.y1} y2={s.y2} />
                    <circle className="junction" cx={s.x} cy={s.y2} r={3} />
                  </g>
                ))}
            </g>
          ))}
        </g>
        <g className="parts">
          {Object.entries(shown.parts).map(([ref, part]) => {
            const pos = positions[ref];
            if (!pos) return null;
            const { w, h } = partSize(ref);
            const added = ghost?.added.includes(ref) ?? false;
            const changed = ghost?.changed.includes(ref) ?? false;
            const note = changed ? ghost?.diff.find((d) => d.ref === ref && d.kind === "changed")?.detail : null;
            const cls = ["part", added || changed ? "ghost" : "", litParts.has(ref) ? "lit" : "", selectedRef === ref ? "sel" : ""]
              .filter(Boolean)
              .join(" ");
            return (
              <g
                key={ref}
                className={cls}
                data-ref={ref}
                data-ghost={added ? "added" : changed ? "changed" : undefined}
                transform={`translate(${pos[0]} ${pos[1]})`}
                onPointerEnter={() => onHover(netsTouching(shown, ref))}
                onPointerLeave={() => onHover([])}
              >
                <rect className="body" x={-w / 2} y={-h / 2} width={w} height={h} rx={4} />
                <Glyph kind={kindOf(ref)} w={w} h={h} />
                <text className="ref" y={-h / 2 - 6} textAnchor="middle">
                  {ref}
                </text>
                <text className="val" y={h / 2 + 14} textAnchor="middle">
                  {part.value}
                </text>
                {added && (
                  <text className="ghost-tag" y={h / 2 + 28} textAnchor="middle">
                    proposed
                  </text>
                )}
                {note && (
                  <text className="ghost-tag" y={h / 2 + 28} textAnchor="middle">
                    {note}
                  </text>
                )}
              </g>
            );
          })}
        </g>
        <g className="pins">
          {findings.map((f, i) => {
            const at = pinAt(f);
            if (!at) return null;
            return (
              <g
                key={f.id}
                className={f.id === selected ? "pin sel" : "pin"}
                data-pin={f.id}
                transform={`translate(${at[0]} ${at[1]})`}
                onClick={() => onSelect(f.id)}
                onPointerEnter={() => onHover(findingNets(shown, f))}
                onPointerLeave={() => onHover([])}
              >
                <circle r={10} />
                <text textAnchor="middle" y={4}>
                  {i + 1}
                </text>
              </g>
            );
          })}
        </g>
      </svg>
    </div>
  );
}
