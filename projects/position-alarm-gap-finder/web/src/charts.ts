import { ALARMS, type Point, type Run, type Scenario } from "./model";

const NS = "http://www.w3.org/2000/svg";
function el(tag: string, attrs: Record<string, string | number>, text?: string): SVGElement {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, String(v));
  if (text !== undefined) e.textContent = text;
  return e;
}
const PAD = { left: 44, right: 14, top: 22, bottom: 40 };

function frame(box: HTMLElement, height: number, label: string) {
  const width = Math.max(280, box.clientWidth);
  const svg = el("svg", { width, height, viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": label });
  box.replaceChildren(svg);
  return { svg, width, w: width - PAD.left - PAD.right, h: height - PAD.top - PAD.bottom };
}
function yAxis(svg: SVGElement, w: number, h: number, top: number, title: string) {
  const step = top <= 2 ? 0.5 : top <= 5 ? 1 : top <= 12 ? 2 : 5;
  for (let v = 0; v <= top + 1e-9; v += step) {
    const y = PAD.top + h * (1 - v / top);
    svg.append(el("line", { x1: PAD.left, x2: PAD.left + w, y1: y, y2: y, class: "grid" }), el("text", { x: PAD.left - 7, y: y + 4, "text-anchor": "end" }, String(v)));
  }
  svg.append(el("text", { x: 4, y: 13 }, title));
}

export function sweepChart(box: HTMLElement, points: Point[], tests: { id: string; size: number }[], limit: number, unit: string, chosen: number | null, pick: (p: Point) => void) {
  const { svg, w, h } = frame(box, 300, "Largest error before an alarm, for each size of the fault");
  const top = Math.max(limit * 1.5, ...points.map((p) => p.batch.worst)) * 1.08;
  const [lo, hi] = [Math.log(points[0].size), Math.log(points.at(-1)!.size)];
  const x = (s: number) => PAD.left + 8 + ((w - 16) * (Math.log(s) - lo)) / (hi - lo);
  const y = (v: number) => PAD.top + h * (1 - v / top);
  yAxis(svg, w, h, top, "Largest error before an alarm, m");
  const step = points.length > 1 ? x(points[1].size) - x(points[0].size) : 10;
  points.forEach((p, i) => {
    if (!p.batch.missed) return;
    const from = i ? (x(points[i - 1].size) + x(p.size)) / 2 : x(p.size), to = i < points.length - 1 ? (x(p.size) + x(points[i + 1].size)) / 2 : x(p.size);
    svg.append(el("rect", { x: from, width: to - from + 0.5, y: PAD.top, height: h, class: "danger" }));
  });
  svg.append(el("line", { x1: PAD.left, x2: PAD.left + w, y1: y(limit), y2: y(limit), class: "limit" }), el("text", { x: PAD.left + w, y: y(limit) - 5, "text-anchor": "end", class: "limit-text" }, `alert limit ${limit} m`));
  tests.forEach((t, i) => {
    if (t.size < points[0].size || t.size > points.at(-1)!.size) return;
    svg.append(el("line", { x1: x(t.size), x2: x(t.size), y1: PAD.top, y2: PAD.top + h, class: "tested" }), el("text", { x: x(t.size) + 4, y: PAD.top + 12 + (i % 3) * 14, class: "tested-text" }, t.id));
  });
  svg.append(el("polyline", { points: points.map((p) => `${x(p.size)},${y(p.batch.worst)}`).join(" "), class: "line" }));
  for (const p of points) {
    const dot = el("circle", { cx: x(p.size), cy: y(p.batch.worst), r: p.size === chosen ? 7 : 5, class: p.batch.missed ? "dot bad" : "dot" });
    const hit = el("rect", { x: x(p.size) - step / 2, width: step, y: PAD.top, height: h, class: "hit" });
    hit.append(el("title", {}, `${p.size} ${unit}: ${p.batch.missed} of ${p.batch.runs} missed, largest error ${p.batch.worst.toFixed(2)} m`));
    hit.addEventListener("click", () => pick(p));
    svg.append(dot, hit);
  }
  const ticks = [0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50].filter((v) => v >= points[0].size * 0.99 && v <= points.at(-1)!.size * 1.01);
  for (const v of ticks) svg.append(el("text", { x: x(v), y: PAD.top + h + 17, "text-anchor": "middle" }, String(v)));
  svg.append(el("text", { x: PAD.left + w / 2, y: PAD.top + h + 35, "text-anchor": "middle" }, `Size of the fault, ${unit}`));
}

export function traceChart(box: HTMLElement, run: Run, limit: number, scenario: Scenario | null) {
  const { svg, w, h } = frame(box, 300, "Position error and claimed bound over time");
  const r = run.rows, n = r.length / 4, t0 = r[0], t1 = r[(n - 1) * 4];
  let most = limit * 1.4;
  const every = Math.max(1, Math.floor(n / 600));
  // After the alarm the vehicle stops, so what follows does not set the scale.
  for (let i = 0; i < n; i++) if (run.alarmAt < 0 || r[i * 4] <= run.alarmAt) most = Math.max(most, Math.abs(r[i * 4 + 1]));
  const top = most * 1.08;
  const x = (t: number) => PAD.left + (w * (t - t0)) / (t1 - t0 || 1);
  const y = (v: number) => PAD.top + h * (1 - Math.min(v, top) / top);
  yAxis(svg, w, h, top, "Metres");
  if (scenario) {
    svg.append(el("rect", { x: x(scenario.gapStart), width: x(Math.min(t1, scenario.gapStart + scenario.gapLength)) - x(scenario.gapStart), y: PAD.top, height: h, class: "nolidar" }),
      el("text", { x: x(scenario.gapStart) + 5, y: PAD.top + 12, class: "soft" }, "no lidar"));
    if (scenario.fault) svg.append(el("rect", { x: x(scenario.start), width: Math.max(2, x(Math.min(t1, scenario.start + scenario.length)) - x(scenario.start)), y: PAD.top + h, height: 5, class: "fault" }));
  }
  svg.append(el("line", { x1: PAD.left, x2: PAD.left + w, y1: y(limit), y2: y(limit), class: "limit" }), el("text", { x: PAD.left + 4, y: y(limit) - 5, class: "limit-text" }, "alert limit"));
  const line = (k: number) => {
    const out: string[] = [];
    for (let i = 0; i < n; i += every) if (Math.abs(r[i * 4 + k]) <= top) out.push(`${x(r[i * 4]).toFixed(1)},${y(Math.abs(r[i * 4 + k])).toFixed(1)}`);
    return out.join(" ");
  };
  svg.append(el("polyline", { points: line(2), class: "bound" }), el("polyline", { points: line(1), class: "error-line" }));
  if (run.alarmAt >= 0) {
    const right = x(run.alarmAt) > PAD.left + w * 0.7;
    svg.append(el("line", { x1: x(run.alarmAt), x2: x(run.alarmAt), y1: PAD.top, y2: PAD.top + h, class: "alarm" }),
      el("text", { x: x(run.alarmAt) + (right ? -5 : 5), y: PAD.top + 12, "text-anchor": right ? "end" : "start", class: "alarm-text" }, `alarm ${run.alarmAt.toFixed(1)} s`));
  }
  for (let k = 0; k <= 6; k++) {
    const t = t0 + ((t1 - t0) * k) / 6;
    svg.append(el("text", { x: x(t), y: PAD.top + h + 20, "text-anchor": k === 6 ? "end" : "middle" }, String(+t.toFixed(t1 - t0 < 12 ? 1 : 0))));
  }
  svg.append(el("text", { x: PAD.left + w / 2, y: PAD.top + h + 36, "text-anchor": "middle" }, "Seconds"));
}

export function alarmReason(run: Run): string {
  for (let i = 0; i < run.rows.length; i += 4) if (run.rows[i + 3]) return ALARMS[run.rows[i + 3]] ?? "";
  return "";
}
