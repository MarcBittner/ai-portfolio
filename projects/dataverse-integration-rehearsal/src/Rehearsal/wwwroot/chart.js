import { clock, esc, num } from "./text.js";

const H = 260, L = 62, R = 16, T = 22, B = 30;

function at(run, minute) {
  const s = run.series, i = minute / run.step;
  if (i >= s.length - 1) return s[s.length - 1] ?? 0;
  const low = Math.floor(i);
  return s[low] + (s[low + 1] - s[low]) * (i - low);
}

function tickStep(max, most) {
  return [1, 2, 5, 10, 15, 30, 60, 120, 240, 480, 720, 1440].find((s) => max / s <= most) ?? 1440;
}

export function draw(box, job, run, before) {
  const W = Math.min(860, Math.max(280, box.clientWidth || 860));
  const stream = job.arriveOverMinutes > 0;
  const goal = job.changes - job.changedTwice;
  const paceEnd = stream ? job.arriveOverMinutes : job.deadlineMinutes;
  const ends = [paceEnd, run.end, before?.end ?? 0];
  const max = Math.max(1, Math.min(Math.max(...ends), paceEnd * 3) * 1.04);
  const x = (m) => L + (m / max) * (W - L - R);
  const y = (v) => H - B - (v / goal) * (H - T - B);
  const path = (r) => {
    let d = "";
    for (let i = 0; i < r.series.length; i++) {
      const m = Math.min(i * r.step, Math.max(r.end, 0.001));
      if (m > max) { d += `L${x(max).toFixed(1)},${y(at(r, max)).toFixed(1)}`; break; }
      d += `${i ? "L" : "M"}${x(m).toFixed(1)},${y(r.series[i]).toFixed(1)}`;
    }
    if (r.end < max) d += `L${x(max).toFixed(1)},${y(r.series.at(-1) ?? 0).toFixed(1)}`;
    return d;
  };
  const step = tickStep(max, W < 500 ? 5 : 8), ticks = [];
  for (let m = 0; m <= max; m += step) ticks.push(m);
  const pace = stream ? "Changes made" : "Slowest pace that is still in time";
  const outage = job.outageMinutes > 0 && job.outageAtMinute < max;

  box.innerHTML = `
    <div class="legend"><span><i style="border-color:var(--series)"></i>This design</span>
      ${before ? `<span><i style="border-color:var(--before)"></i>Design before</span>` : ""}
      <span><i style="border-color:var(--pace);border-top-style:dashed"></i>${pace}</span></div>
    <div class="plot"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Records up to date over time. This design ends at ${num(run.series.at(-1) ?? 0)} of ${num(goal)} records up to date.">
      ${[0, 0.25, 0.5, 0.75, 1].map((f) => `<line x1="${L}" x2="${W - R}" y1="${y(goal * f)}" y2="${y(goal * f)}" stroke="var(--grid)"/>
        <text x="${L - 8}" y="${y(goal * f) + 4}" text-anchor="end">${num(Math.round(goal * f))}</text>`).join("")}
      ${ticks.map((m) => `<text x="${x(m)}" y="${H - 9}" text-anchor="middle">${clock(job, m)}</text>`).join("")}
      ${outage ? `<rect x="${x(job.outageAtMinute)}" width="${Math.max(3, x(Math.min(max, job.outageAtMinute + job.outageMinutes)) - x(job.outageAtMinute))}" y="${T}" height="${H - T - B}" fill="var(--pace)" opacity=".3"/>
        <text x="${x(job.outageAtMinute) + 2}" y="${T - 7}">outage</text>` : ""}
      ${stream ? "" : `<line x1="${x(job.deadlineMinutes)}" x2="${x(job.deadlineMinutes)}" y1="${T}" y2="${H - B}" stroke="var(--ink)" stroke-width="1.5"/>
        <text x="${x(job.deadlineMinutes) - 5}" y="${T - 7}" text-anchor="end">due ${clock(job, job.deadlineMinutes)}</text>`}
      <line x1="${x(0)}" y1="${y(0)}" x2="${x(paceEnd)}" y2="${y(goal)}" stroke="var(--pace)" stroke-width="2" stroke-dasharray="5 5"/>
      ${before ? `<path d="${path(before)}" fill="none" stroke="var(--before)" stroke-width="2" stroke-linejoin="round"/>` : ""}
      <path d="${path(run)}" fill="none" stroke="var(--series)" stroke-width="2.5" stroke-linejoin="round"/>
      <line class="cross" y1="${T}" y2="${H - B}" stroke="var(--soft)" visibility="hidden"/>
    </svg><div class="tip" hidden></div></div>
    <details><summary>Show as a table</summary><div class="wide"><table><tr><th>Time</th><th class="num">This design</th>${before ? `<th class="num">Design before</th>` : ""}</tr>
      ${ticks.map((m) => `<tr><td>${clock(job, m)}</td><td class="num">${num(Math.round(at(run, m)))}</td>${before ? `<td class="num">${num(Math.round(at(before, m)))}</td>` : ""}</tr>`).join("")}</table></div></details>`;

  const plot = box.querySelector(".plot"), svg = plot.querySelector("svg"), tip = plot.querySelector(".tip"), cross = plot.querySelector(".cross");
  svg.addEventListener("pointermove", (e) => {
    const r = svg.getBoundingClientRect();
    const px = Math.min(W - R, Math.max(L, ((e.clientX - r.left) / r.width) * W));
    const m = ((px - L) / (W - L - R)) * max;
    cross.setAttribute("x1", px); cross.setAttribute("x2", px); cross.setAttribute("visibility", "visible");
    tip.hidden = false;
    tip.innerHTML = `<b>${esc(clock(job, m))}</b><br>This design: ${num(Math.round(at(run, m)))}${before ? `<br>Design before: ${num(Math.round(at(before, m)))}` : ""}`;
    const left = (px / W) * r.width;
    tip.style.left = `${left > r.width / 2 ? Math.max(0, left - tip.offsetWidth - 12) : left + 12}px`;
  });
  svg.addEventListener("pointerleave", () => { tip.hidden = true; cross.setAttribute("visibility", "hidden"); });
}
