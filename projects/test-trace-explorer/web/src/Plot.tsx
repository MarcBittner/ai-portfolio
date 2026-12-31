import { useEffect, useRef, useState } from "react";
import type { Mark } from "./data";
import { envelope, formatTime, type Channel } from "./signal";

export const COLORS = ["#6ee7ff", "#ffb454", "#b48cff", "#7ee787", "#ff7b9c", "#e3d26f"];
export interface Series { channel: Channel; color: string; shift: number; dashed?: boolean; thin?: boolean }

interface Props {
  series: Series[];
  t0: number;
  t1: number;
  marks: Mark[];
  cursor: number | null;
  label: string;
  onCursor: (t: number) => void;
  onRange: (t0: number, t1: number) => void;
  onDrawn: (ms: number) => void;
}

export function Plot({ series, t0, t1, marks, cursor, label, onCursor, onRange, onDrawn }: Props) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [width, setWidth] = useState(0);
  const [drag, setDrag] = useState<[number, number] | null>(null);
  const height = series.length > 100 ? 260 : 150;

  useEffect(() => {
    const watch = new ResizeObserver(([e]) => setWidth(Math.floor(e.contentRect.width)));
    watch.observe(canvas.current!);
    return () => watch.disconnect();
  }, []);

  const base = useRef<ImageData | null>(null);
  useEffect(() => {
    const el = canvas.current;
    if (!el || !width) return;
    const start = performance.now();
    const ratio = Math.min(2, window.devicePixelRatio || 1);
    el.width = width * ratio;
    el.height = height * ratio;
    const g = el.getContext("2d")!;
    g.scale(ratio, ratio);
    const drawn = series.map((s) => envelope(s.channel, t0, t1, width, s.shift));
    let lo = Infinity, hi = -Infinity;
    for (const cols of drawn)
      for (const c of cols) {
        if (c.min < lo) lo = c.min;
        if (c.max > hi) hi = c.max;
      }
    if (!(hi > lo)) [lo, hi] = Number.isFinite(lo) ? [lo - 1, hi + 1] : [0, 1];
    const pad = (hi - lo) * 0.08;
    lo -= pad;
    hi += pad;
    const y = (v: number) => height - ((v - lo) / (hi - lo)) * height;
    g.strokeStyle = "#263044";
    g.fillStyle = "#8b98ad";
    g.font = "11px system-ui";
    for (let i = 1; i < 4; i++) {
      g.beginPath();
      g.moveTo(0, (height * i) / 4);
      g.lineTo(width, (height * i) / 4);
      g.stroke();
    }
    series.forEach((s, i) => {
      g.strokeStyle = s.color;
      g.globalAlpha = s.thin ? 0.12 : 1;
      g.lineWidth = s.thin ? 0.5 : series.length > 100 ? 2 : 1.3;
      g.setLineDash(s.dashed ? [5, 3] : []);
      g.beginPath();
      drawn[i].forEach((c, k) => {
        if (k) g.lineTo(c.x, y(c.min));
        else g.moveTo(c.x, y(c.min));
        if (c.max !== c.min) g.lineTo(c.x, y(c.max));
      });
      g.stroke();
    });
    g.globalAlpha = 1;
    g.setLineDash([]);
    for (const m of marks) {
      const x = ((m.t - t0) / (t1 - t0)) * width;
      if (x < 0 || x > width) continue;
      g.strokeStyle = "#566179";
      g.beginPath();
      g.moveTo(x, 0);
      g.lineTo(x, height);
      g.stroke();
    }
    g.fillText(Number(hi.toPrecision(3)).toString(), 3, 11);
    g.fillText(Number(lo.toPrecision(3)).toString(), 3, height - 4);
    base.current = g.getImageData(0, 0, el.width, el.height);
    onDrawn(performance.now() - start);
  }, [series, t0, t1, marks, width, height]);

  useEffect(() => {
    const el = canvas.current;
    if (!el || !base.current || !width) return;
    const g = el.getContext("2d")!;
    g.putImageData(base.current, 0, 0);
    const x = (t: number) => ((t - t0) / (t1 - t0)) * width;
    if (drag) {
      g.fillStyle = "rgba(110,231,255,0.18)";
      g.fillRect(Math.min(...drag), 0, Math.abs(drag[1] - drag[0]), height);
    }
    if (cursor !== null) {
      g.fillStyle = "#fff";
      g.fillRect(x(cursor), 0, 1, height);
    }
  }, [cursor, drag, series, t0, t1, marks, width, height]);

  const at = (clientX: number) => Math.max(0, Math.min(width, clientX - canvas.current!.getBoundingClientRect().left));
  const time = (x: number) => t0 + (x / width) * (t1 - t0);
  const span = t1 - t0;

  return (
    <canvas
      ref={canvas}
      style={{ height }}
      tabIndex={0}
      role="img"
      aria-label={`${label}, ${formatTime(t0, span)} to ${formatTime(t1, span)}. Arrow keys move the cursor, plus and minus zoom.`}
      onPointerDown={(e) => {
        e.currentTarget.setPointerCapture(e.pointerId);
        setDrag([at(e.clientX), at(e.clientX)]);
        onCursor(time(at(e.clientX)));
      }}
      onPointerMove={(e) => {
        if (drag) setDrag([drag[0], at(e.clientX)]);
        onCursor(time(at(e.clientX)));
      }}
      onPointerUp={() => {
        if (drag && Math.abs(drag[1] - drag[0]) > 12) onRange(time(Math.min(...drag)), time(Math.max(...drag)));
        setDrag(null);
      }}
      onPointerCancel={() => setDrag(null)}
      onKeyDown={(e) => {
        const c = cursor ?? (t0 + t1) / 2;
        if (e.key === "ArrowLeft" || e.key === "ArrowRight") onCursor(Math.max(t0, Math.min(t1, c + (e.key === "ArrowLeft" ? -1 : 1) * (span / 100))));
        else if (e.key === "+" || e.key === "=") onRange(c - span / 4, c + span / 4);
        else if (e.key === "-") onRange(c - span, c + span);
        else return;
        e.preventDefault();
      }}
    />
  );
}
