'use strict';
const COLORS = ['#1f5f8b', '#b4532a', '#2e7d4f', '#7a4d9e', '#8a6d00', '#4a5560', '#0f7c8c', '#a4232b'];
function esc(s) { return String(s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c])); }
function nice(v) {
  if (!(v > 0)) return 1;
  const p = Math.pow(10, Math.floor(Math.log10(v)));
  for (const m of [1, 2, 2.5, 5, 10]) if (v <= m * p) return m * p;
  return 10 * p;
}
function short(v) {
  if (v >= 1e6) return (v / 1e6).toFixed(v % 1e6 ? 1 : 0) + 'M';
  if (v >= 1e4) return (v / 1e3).toFixed(0) + 'k';
  if (v >= 100 || v === 0) return v.toFixed(0);
  return v >= 10 ? v.toFixed(0) : v.toFixed(v >= 1 ? 1 : 2);
}
// lineChart draws series over a shared x axis. lines: [{name, ys, color}]
function lineChart(el, {title, unit, xs, lines, xLabel, xFmt, marks = [], h = 190, gap = 0}) {
  const w = Math.max(260, Math.min(600, (el.clientWidth || 560) - 34));
  const m = {l: 46, r: 10, t: 8, b: 30}, iw = w - m.l - m.r, ih = h - m.t - m.b;
  const top = nice(Math.max(0, ...lines.flatMap(l => l.ys.filter(Number.isFinite))));
  const x0 = xs.length ? xs[0] : 0, x1 = xs.length > 1 ? xs[xs.length - 1] : x0 + 1;
  const X = v => m.l + (v - x0) / (x1 - x0) * iw, Y = v => m.t + ih - v / top * ih;
  let s = `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(title)}, ${esc(unit)}">`;
  for (let i = 0; i <= 4; i++) {
    const v = top * i / 4;
    s += `<line x1="${m.l}" x2="${w - m.r}" y1="${Y(v)}" y2="${Y(v)}" stroke="#e3e7ea"/><text x="${m.l - 5}" y="${Y(v) + 4}" text-anchor="end" font-size="11" fill="#56646f">${short(v)}</text>`;
  }
  for (let i = 0; i <= 4; i++) {
    const v = x0 + (x1 - x0) * i / 4;
    s += `<text x="${X(v)}" y="${h - 16}" text-anchor="${i === 0 ? 'start' : i === 4 ? 'end' : 'middle'}" font-size="11" fill="#56646f">${esc(xFmt ? xFmt(v) : Math.abs(v) >= 10 || v === 0 ? v.toFixed(0) : v.toFixed(1))}</text>`;
  }
  s += `<text x="${m.l + iw / 2}" y="${h - 3}" text-anchor="middle" font-size="11" fill="#56646f">${esc(xLabel)}</text>`;
  for (const k of marks) if (k.x >= x0 && k.x <= x1) s += `<line x1="${X(k.x)}" x2="${X(k.x)}" y1="${m.t}" y2="${m.t + ih}" stroke="#a4232b" stroke-dasharray="3 3"><title>${esc(k.text)}</title></line>`;
  lines.forEach((l, i) => {
    // A node that stops reporting leaves a gap, not a line across it.
    let run = [];
    const flush = () => {
      if (run.length) s += `<polyline fill="none" stroke="${l.color || COLORS[i % 8]}" stroke-width="1.6" points="${run.join(' ')}"/>`;
      run = [];
    };
    l.ys.forEach((v, j) => {
      if (gap && j && xs[j] - xs[j - 1] > gap) flush();
      Number.isFinite(v) ? run.push(`${X(xs[j]).toFixed(1)},${Y(v).toFixed(1)}`) : flush();
    });
    flush();
  });
  s += '</svg>';
  const legend = lines.map((l, i) => `<span><i style="background:${l.color || COLORS[i % 8]}"></i>${esc(l.name)}</span>`).join('');
  el.innerHTML = `<h2>${esc(title)} <span class="note">(${esc(unit)})</span></h2>${s}<div class="legend">${legend}</div>`;
}
