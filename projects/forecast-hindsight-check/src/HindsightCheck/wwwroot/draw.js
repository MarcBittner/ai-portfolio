const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const two = (n) => String(n).padStart(2, '0');
const parts = (t) => { const d = new Date(t); return [d.getUTCDate(), MONTHS[d.getUTCMonth()], two(d.getUTCHours()), two(d.getUTCMinutes())]; };

export const stamp = (t) => { const [d, m, h, n] = parts(t); return `${d} ${m} ${h}:${n}Z`; };
/** A run or a whole hour reads 4 Mar 06Z; anything else keeps its minutes. */
export const day = (t) => { const [d, m, h, n] = parts(t); return n === '00' ? `${d} ${m} ${h}Z` : stamp(t); };
export const span = (min) => (min < 60 ? `${min} min` : min < 2880 ? `${Math.floor(min / 60)} h${min % 60 ? ` ${min % 60} min` : ''}` : `${Math.floor(min / 1440)} days`);
export const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);

/** Run start to arrival on one scale, with the decision as the line that must not be crossed. */
export function lane(r, from) {
  const used = r.candidates.filter((c) => c.claimed);
  if (!used.length) return '<span class="quiet">no stored file</span>';
  const to = 6, x = (h) => 6 + ((Math.min(Math.max(h, from), to) - from) / (to - from)) * 250;
  const hours = (t) => (new Date(t) - new Date(r.decision)) / 36e5;
  const version = r.verdict === 'future_revision' ? used.at(-1) : used[0];
  const a = hours(version.init), b = hours(version.knownAt), late = b > 0, cut = b > to;
  const color = late ? 'var(--bad)' : 'var(--blue)';
  const words = `${span(Math.round(Math.abs(b) * 60))} ${late ? 'after' : 'before'}`;
  const ticks = []; for (let h = -6; h > from; h -= 6) ticks.push(h);
  return `<svg class="lane" viewBox="0 0 376 22" role="img" aria-label="Run start ${a.toFixed(1)} h from the decision, arrival ${words}">
    ${ticks.map((h) => `<path d="M${x(h)} 3V19" stroke="#e7e7e7"/>`).join('')}
    <path d="M${x(0)} 0V22" stroke="#191919" stroke-width="1.5"/>
    <path d="M${x(a)} 11H${x(b)}" stroke="${color}" stroke-width="3" stroke-linecap="round"/>
    <circle cx="${x(a)}" cy="11" r="3.5" fill="#fff" stroke="${color}" stroke-width="2"/>
    ${cut ? `<path d="M${x(b) - 6} 5L${x(b) + 2} 11L${x(b) - 6} 17Z" fill="${color}"/>` : `<circle cx="${x(b)}" cy="11" r="5" fill="${color}" stroke="#fff" stroke-width="1.5"/>`}
    <text x="266" y="15">${words}</text>
  </svg>`;
}

/** Left edge shared by all rows: the oldest run start, on a six-hour step. */
export const laneStart = (rows) => Math.max(-48, Math.min(-12, ...rows.map((r) => Math.floor((new Date(r.init) - new Date(r.decision)) / 216e5) * 6)));

export function sweep(delays, chosen) {
  const top = Math.max(1, ...delays.map((d) => d.leaks + d.stale));
  const bar = (n, cls) => (n ? `<i class="${cls}" style="height:${(n / top) * 84}px"></i>` : '');
  return `<div class="key"><b>Every fixed delay on these days</b><span><i style="background:var(--bad)"></i>rows that saw the future</span>
      <span><i style="background:var(--warn)"></i>rows that ignored a newer run</span><span>Press a bar to use that delay.</span></div>
    <div class="sweep">${delays.map((d) => {
      const label = `${span(d.minutes)}: ${d.leaks} saw the future, ${d.stale} ignored a newer run`;
      return `<button type="button" data-delay="${d.minutes}" aria-pressed="${d.minutes === chosen}" title="${label}" aria-label="${label}">
        ${bar(d.leaks, 'l')}${bar(d.stale, 's')}<span>${d.minutes % 60 ? '&nbsp;' : d.minutes / 60 + ' h'}</span></button>`;
    }).join('')}</div>`;
}

export function lines(box, hours, unit) {
  const W = 1000, H = 270, L = 44, R = 24, T = 14, B = 28;
  const values = hours.flatMap((h) => [h.known?.value, h.archive?.value, h.observed]).filter((v) => v != null);
  if (!values.length) { box.textContent = 'No stored run covers these hours.'; return; }
  const low = Math.floor(Math.min(...values)), high = Math.ceil(Math.max(...values)) + 0.5;
  const x = (i) => L + (i / (hours.length - 1)) * (W - L - R), y = (v) => T + ((high - v) / (high - low)) * (H - T - B);
  const path = (get) => hours.reduce((d, h, i) => { const v = get(h); return v == null ? d : `${d}${d ? 'L' : 'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)}`; }, '');
  const step = Math.max(1, Math.ceil((high - low) / 5));
  const ticks = []; for (let v = low; v <= high; v += step) ticks.push(v);
  box.innerHTML = `<div class="key"><span><i style="background:var(--blue)"></i>known then</span><span><i style="background:var(--orange)"></i>archive today</span>
      <span><i style="background:#5c6166;border-radius:50%"></i>observed</span><span>${unit}</span></div>
    <svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Forecast as known then, archive today and observed values">
    ${ticks.map((v) => `<path d="M${L} ${y(v)}H${W - R}" stroke="#e7e7e7"/><text x="${L - 8}" y="${y(v) + 4}" text-anchor="end">${v}</text>`).join('')}
    ${hours.map((h, i) => (i % 6 ? '' : `<text x="${x(i)}" y="${H - 8}" text-anchor="middle">${day(h.valid)}</text>`)).join('')}
    <path d="${path((h) => h.archive?.value)}" fill="none" stroke="var(--orange)" stroke-width="2"/>
    <path d="${path((h) => h.known?.value)}" fill="none" stroke="var(--blue)" stroke-width="2"/>
    ${hours.map((h, i) => (h.observed == null ? '' : `<circle cx="${x(i)}" cy="${y(h.observed)}" r="3.5" fill="#5c6166" stroke="#fff"/>`)).join('')}
    <path id="cross" stroke="#c2c2c2"/></svg><div id="tip" hidden></div>`;
  const svg = box.querySelector('svg'), tip = box.querySelector('#tip'), cross = box.querySelector('#cross');
  svg.addEventListener('pointermove', (e) => {
    const r = svg.getBoundingClientRect(), i = Math.round((((e.clientX - r.left) / r.width) * W - L) / (W - L - R) * (hours.length - 1));
    const h = hours[i];
    if (!h) return;
    cross.setAttribute('d', `M${x(i)} ${T}V${H - B}`);
    tip.hidden = false;
    tip.style.left = `${Math.min((x(i) / W) * r.width + 12, r.width - 190)}px`;
    const say = (p) => (p ? `${p.value.toFixed(2)} from ${day(p.init)}` : 'none');
    tip.textContent = `${day(h.valid)}\nknown then ${say(h.known)}\narchive ${say(h.archive)}\nobserved ${h.observed?.toFixed(1) ?? 'none'}`;
  });
  svg.addEventListener('pointerleave', () => { tip.hidden = true; cross.removeAttribute('d'); });
}
