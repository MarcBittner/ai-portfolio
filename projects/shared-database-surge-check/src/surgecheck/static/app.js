const $ = (id) => document.getElementById(id);
const FIELDS = ["max_replicas", "learners", "seconds_between_pages", "page_ms", "database_ms"];
const FILES = ["sites", "database", "pgbouncer", "config"];
const KEY = "surge-check-1";
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const num = (n) => Number(n).toLocaleString("en-US");

let state, view, sites = [], asked = 0, rehearsed = null, busy = false;

async function call(path, body) {
  let res;
  try {
    res = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : {});
  } catch {
    throw new Error("The server did not answer. Check the connection and press the button again.");
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || "The server could not do this. Try again in a moment.");
  return data;
}

function fail(message) {
  $("error").textContent = message || "";
  $("error").hidden = !message;
}

const save = () => { try { sessionStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private mode */ } };
const body = () => ({ files: state.files, original: state.original, ...state.request });

function readForm() {
  const request = { site: $("site").value };
  for (const f of FIELDS) request[f] = $(f).value.trim() === "" ? null : Number($(f).value);
  return request;
}

function fillForm() {
  $("site").innerHTML = sites.map((s) => `<option>${esc(s.name)}</option>`).join("");
  $("site").value = state.request.site;
  for (const f of FIELDS) $(f).value = state.request[f];
  for (const f of FILES) $(`f-${f}`).value = state.files[f];
}

async function refresh() {
  const mine = ++asked;
  try {
    const got = await call("/api/check", body());
    if (mine === asked) show(got);
  } catch (e) {
    if (mine !== asked) return;
    fail(e.message);
    $("answer").classList.add("stale");
  }
}

function show(got) {
  view = got;
  state.files = got.files;
  state.request.max_replicas = got.site.pods_max;
  save();
  fail("");
  $("answer").className = `answer ${got.verdict}`;
  $("max_replicas").value = got.site.pods_max;
  $("now").textContent = got.site.pods_before === null ? "" : `(now ${got.site.pods_before})`;
  for (const f of FILES) $(`f-${f}`).value = got.files[f];
  drawVerdict(); drawMeter(); drawCount(); drawOptions(); drawDiff();
  $("fix-site").hidden = !got.site_fix;
  $("rehearse").classList.toggle("primary", !got.site_fix || rehearsed === key());
  markRehearsal();
}

function drawVerdict() {
  const v = view, stops = v.findings.filter((f) => f.blocks), notes = v.findings.filter((f) => !f.blocks);
  const [first, ...rest] = stops;
  const s = v.site;
  let html = `<p class="word">${first ? "HOLD" : "GO"}</p>`;
  html += first
    ? `<p class="big">${esc(first.title)}</p><p>${esc(first.detail)}</p>`
    : `<p class="big">${esc(s.name)} can go to ${s.pods_max} pods</p><p>At most ${v.total} of ${v.server.usable} connections on ${esc(v.server.name)}, counted with the other sites at their smallest size. Room for ${num(v.load.carried)} learners.</p>`;
  for (const f of rest) html += `<div class="finding"><p><strong>Also: ${esc(f.title)}</strong></p><p>${esc(f.detail)}</p></div>`;
  for (const f of notes) html += `<div class="finding note"><p><strong>${esc(f.title)}.</strong> ${esc(f.detail)}</p></div>`;
  $("verdict").innerHTML = html;
}

function drawMeter() {
  const v = view, W = 1000, max = Math.max(v.total, v.server.usable) * 1.04, x = (n) => (n / max) * W;
  const near = x(v.neighbours_smallest), all = x(v.total), lim = x(v.server.usable), over = v.total > v.server.usable;
  $("meter").innerHTML = `<div class="meter"><svg viewBox="0 0 ${W} 74" role="img" aria-label="${v.neighbours_smallest} connections for the other sites plus ${v.site.ceiling} for ${esc(v.site.name)}, limit ${v.server.usable}" preserveAspectRatio="none" style="height:74px">
    <rect x="0" y="14" width="${W}" height="46" fill="#edf1f4"/>
    <rect x="0" y="14" width="${Math.max(0, near - 2)}" height="46" fill="#8492a3"><title>Other sites at their smallest size: ${v.neighbours_smallest}</title></rect>
    <rect x="${near}" y="14" width="${Math.max(1, Math.min(all, lim) - near)}" height="46" fill="#2563c9"><title>${esc(v.site.name)}: ${v.site.ceiling}</title></rect>
    ${over ? `<rect x="${Math.max(lim, near)}" y="14" width="${all - Math.max(lim, near)}" height="46" fill="#b42318"><title>Over the limit: ${v.total - v.server.usable}</title></rect>` : ""}
    <line x1="${lim}" x2="${lim}" y1="4" y2="70" stroke="#15202b" stroke-width="3" vector-effect="non-scaling-stroke"/></svg>
    <ul class="legend"><li><i class="key" style="background:#8492a3"></i>${v.neighbours.length} other sites: ${v.neighbours_smallest}</li>
    <li><i class="key" style="background:#2563c9"></i>${esc(v.site.name)}: ${v.site.ceiling}</li>
    ${over ? `<li><i class="key" style="background:#b42318"></i>Too many: ${v.total - v.server.usable}</li>` : ""}
    <li><i class="key" style="background:#15202b;width:3px"></i>Limit: ${v.server.usable} connections</li></ul></div>`;
}

function drawCount() {
  const v = view, s = v.site, l = v.load;
  const pool = s.pool ? `, at most ${s.pool.size} x ${s.pool.pods} PgBouncer pods` : "";
  const rows = v.neighbours.map((n) => `<tr><td>${esc(n.site)}</td><td>${esc(n.how)}</td><td class="n">${n.connections}</td></tr>`).join("");
  $("count").innerHTML = `<div class="scroll"><table><thead><tr><th>Site</th><th>How it is counted</th><th class="n">Connections</th></tr></thead><tbody>
    <tr><td><strong>${esc(s.name)}</strong></td><td>${s.pods_at_peak} pods x ${s.workers} workers + ${s.cron} cron${esc(pool)}</td><td class="n">${s.ceiling}</td></tr>${rows}
    <tr><td><strong>Total</strong></td><td></td><td class="n"><strong>${v.total}</strong></td></tr>
    <tr><td><strong>Limit</strong></td><td>max_connections ${v.server.max_connections} - ${v.server.reserved} kept for administrators and the cloud provider</td><td class="n"><strong>${v.server.usable}</strong></td></tr></tbody></table></div>
    <p class="hint">${s.pods_at_peak} pods: maxReplicas ${s.pods_max} plus maxSurge ${esc(s.surge)}, rounded up, while a release rolls out.</p>
    <p class="hint">Load: ${l.pages_per_second} pages a second keep ${l.busy_workers} workers busy. At ${l.busy_target * 100}% busy that needs ${l.workers_needed} workers, or ${l.pods_needed} pods.</p>`;
}

function drawOptions() {
  $("options").innerHTML = view.options.map((o) => {
    if (!o.available) return `<div class="option off"><h3>${esc(o.title)}</h3><p>${esc(o.why_not)}</p></div>`;
    const best = o.id === view.recommended;
    return `<div class="option ${best ? "best" : ""}">${best ? '<span class="tag">Smallest change that works</span>' : ""}<h3>${esc(o.title)}</h3>
      <p>${esc(o.change)}</p><p class="hint">${esc(o.cost)}</p><p><strong>Then:</strong> ${esc(o.outcome)}${o.id === "pool" ? " Counted with config.php fixed as well." : ""}</p>
      <button data-option="${o.id}" ${best ? 'class="primary"' : ""}>${{ cap: "Allow fewer pods", pool: "Route through PgBouncer", raise: "Raise max_connections" }[o.id]}</button></div>`;
  }).join("");
}

function drawDiff() {
  const names = [...view.diff.matchAll(/^\+\+\+ b\/(.*)$/gm)].map((m) => m[1]);
  $("diff-lead").textContent = names.length ? `Changed: ${names.join(", ")}. ${view.verdict === "go" ? "The check says go." : "The check says hold."}` : "Nothing is changed yet.";
  $("diff").innerHTML = view.diff.split("\n").map((l) => {
    const c = /^(\+\+\+|---)/.test(l) ? "at" : { "+": "add", "-": "del", "@": "at" }[l[0]];
    return c ? `<span class="${c}">${esc(l)}</span>` : esc(l);
  }).join("\n");
  $("diff").hidden = $("copy").disabled = $("save").disabled = false;
  if (!names.length) { $("diff").hidden = $("copy").disabled = $("save").disabled = true; }
}

async function apply(option) {
  if (busy) return;
  busy = true;
  try {
    const got = await call("/api/apply", { ...body(), option });
    asked++;
    show(got);
    $("answer").scrollIntoView({ behavior: "smooth", block: "center" });
  } catch (e) { fail(e.message); } finally { busy = false; }
}

const key = () => JSON.stringify([state.files, state.request]);

function markRehearsal() {
  const old = rehearsed !== null && rehearsed !== key();
  $("rehearsal").classList.toggle("stale", old);
  $("agree").textContent = old ? "The rehearsal below ran before this change." : "";
}

async function rehearse() {
  if (busy) return;
  busy = true;
  const box = $("rehearsal"), button = $("rehearse"), wanted = key(), began = Date.now();
  button.disabled = true;
  box.hidden = false;
  box.classList.remove("stale");
  box.innerHTML = `<h2>The rehearsal</h2><p>Starting PostgreSQL and PgBouncer, then adding pods. This takes about ten seconds, longer if another visitor is first.</p><progress max="100" value="2" aria-label="Rehearsal"></progress>`;
  box.scrollIntoView({ behavior: "smooth", block: "start" });
  const tick = setInterval(() => { const p = box.querySelector("progress"); if (p) p.value = Math.min(96, (Date.now() - began) / 95); }, 200);
  try {
    const got = await call("/api/rehearse", body());
    rehearsed = wanted;
    drawRehearsal(got);
  } catch (e) {
    box.innerHTML = `<h2>The rehearsal</h2><p>${esc(e.message)}</p>`;
  } finally {
    clearInterval(tick);
    busy = false;
    button.disabled = false;
    if (rehearsed) markRehearsal();
    $("rehearse").classList.toggle("primary", !view.site_fix);
  }
}

function drawRehearsal(r) {
  const n = r.neighbours, c = r.cron, clean = n.refused === 0;
  const fact = (bad, value, text) => `<div class="fact ${bad ? "bad" : "ok"}"><b>${value}</b><span>${text}</span></div>`;
  let facts = fact(!clean, n.refused, `pages refused on neighbour sites, ${n.served} served`);
  if (c) {
    facts += fact(c.twice, c.twice, `of ${c.due} cron tasks ran twice${c.never ? `, ${c.never} did not finish in time` : ""}`);
    facts += fact(c.locks_left, c.locks_left, "task locks never given back");
    facts += fact(c.exports_failed, c.exports_failed, "exports failed halfway");
  }
  const log = r.log.length ? `<p><strong>What the servers logged</strong></p><pre>${r.log.map((l, i) => `${esc(l)}   (${r.log_counts[i]} times)`).join("\n")}</pre>` : "<p>The servers logged no refused connection and no lost cursor or lock.</p>";
  $("rehearsal").innerHTML = `<h2>The rehearsal</h2><p><strong>${esc(r.summary)}</strong></p><div class="facts">${facts}</div>
    <p class="hint">Real PostgreSQL 16 and PgBouncer, scaled down: one connection here stands for ${r.scale}, plus two for cron. The limit is ${r.limit}, the plan needs ${r.needed}. ${r.seconds} seconds, page times as in the request.</p>
    <div class="plot" id="plot"></div>${log}
    <details><summary>Show pages by site</summary><div class="scroll"><table><thead><tr><th>Site</th><th class="n">Served</th><th class="n">Refused</th></tr></thead><tbody>
    <tr><td><strong>${esc(view.site.name)}</strong></td><td class="n">${r.site.served}</td><td class="n">${r.site.refused}</td></tr>
    ${r.by_site.map((s) => `<tr><td>${esc(s.site)}</td><td class="n">${s.served}</td><td class="n">${s.refused}</td></tr>`).join("")}</tbody></table></div></details>`;
  drawPlot(r);
}

function drawPlot(r) {
  const el = $("plot"), W = Math.max(300, el.clientWidth), L = 34, R = 8, T = 22, H = 130, gap = 62, B = 70;
  const x = (t) => L + (t / r.seconds) * (W - L - R), top = Math.max(r.limit, ...r.samples.map((s) => s[1])) * 1.1, y = (v) => T + H - (v / top) * H;
  const most = Math.max(1, ...r.buckets.map((b) => b.served + b.refused)), y0 = T + H + gap, h = (v) => (v / most) * B, bw = x(0.4) - x(0);
  const total = y0 + B + 20;
  const bars = r.buckets.map((b, i) => `<rect x="${x(i * 0.4) + 1}" width="${Math.max(1, bw - 2)}" y="${y0 + B - h(b.served)}" height="${h(b.served)}" fill="#8492a3"/><rect x="${x(i * 0.4) + 1}" width="${Math.max(1, bw - 2)}" y="${y0 + B - h(b.served + b.refused)}" height="${Math.max(0, h(b.refused) - 1)}" fill="#b42318"/>`).join("");
  el.innerHTML = `<svg viewBox="0 0 ${W} ${total}" role="img" aria-label="Open connections over time against the limit of ${r.limit}, and pages of neighbour sites served and refused">
    <g font-size="13" fill="#52606d"><text x="${L}" y="12">Open connections</text><text x="${L}" y="${y0 - 10}">Neighbour pages: grey served, red refused</text>
    <text x="${L - 6}" y="${y(0) + 4}" text-anchor="end">0</text><text x="${L - 6}" y="${y(r.limit) + 4}" text-anchor="end">${r.limit}</text>
    <text x="${L}" y="${total - 4}">0 s</text><text x="${W - R}" y="${total - 4}" text-anchor="end">${r.seconds} s</text></g>
    <line x1="${L}" x2="${W - R}" y1="${y(0)}" y2="${y(0)}" stroke="#d5dce3"/>
    <line x1="${L}" x2="${W - R}" y1="${y(r.limit)}" y2="${y(r.limit)}" stroke="#15202b" stroke-width="1.5" stroke-dasharray="5 4"/>
    <polyline fill="none" stroke="#2563c9" stroke-width="2" stroke-linejoin="round" points="${r.samples.map((s) => `${x(s[0]).toFixed(1)},${y(s[1]).toFixed(1)}`).join(" ")}"/>
    <line x1="${x(r.ramp[0])}" x2="${x(r.ramp[1])}" y1="${y(0) + 9}" y2="${y(0) + 9}" stroke="#2563c9" stroke-width="3"/><text x="${x(r.ramp[0])}" y="${y(0) + 24}" font-size="13" fill="#52606d" ${W < 500 ? 'visibility="hidden"' : ""}>${esc(view.site.name)} grows to ${r.pods} pods</text>
    ${bars}<line id="cross" y1="${T}" y2="${y0 + B}" stroke="#71808f" visibility="hidden"/></svg><div class="tip" hidden></div>`;
  const svg = el.querySelector("svg"), tip = el.querySelector(".tip"), cross = el.querySelector("#cross");
  svg.addEventListener("pointermove", (e) => {
    const box = svg.getBoundingClientRect(), t = Math.min(r.seconds, Math.max(0, ((e.clientX - box.left) / box.width * W - L) / (W - L - R) * r.seconds));
    const s = r.samples.reduce((a, b) => (Math.abs(b[0] - t) < Math.abs(a[0] - t) ? b : a), [0, 0]), b = r.buckets[Math.min(r.buckets.length - 1, Math.floor(t / 0.4))];
    cross.setAttribute("x1", x(t)); cross.setAttribute("x2", x(t)); cross.setAttribute("visibility", "visible");
    tip.hidden = false;
    tip.textContent = `${t.toFixed(1)} s: ${s[1]} open, ${b.served} served, ${b.refused} refused`;
    tip.style.left = `${Math.min(Math.max(0, x(t) + 8), el.clientWidth - tip.offsetWidth)}px`;
  });
  svg.addEventListener("pointerleave", () => { tip.hidden = true; cross.setAttribute("visibility", "hidden"); });
}

let timer;
$("request").addEventListener("input", () => {
  const next = readForm();
  if (next.site !== state.request.site) next.max_replicas = sites.find((s) => s.name === next.site)?.pods_max ?? next.max_replicas;
  state.request = next;
  clearTimeout(timer);
  timer = setTimeout(refresh, 250);
});
$("request").addEventListener("submit", (e) => { e.preventDefault(); refresh(); });
$("options").addEventListener("click", (e) => { const b = e.target.closest("button[data-option]"); if (b) apply(b.dataset.option); });
$("fix-site").addEventListener("click", () => apply("site_settings"));
$("rehearse").addEventListener("click", rehearse);
$("copy").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText(view.diff); $("copied").textContent = "Copied."; } catch { $("copied").textContent = "The browser did not allow copying. Use Save patch file."; }
  setTimeout(() => { $("copied").textContent = ""; }, 4000);
});
$("save").addEventListener("click", () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([view.diff], { type: "text/plain" }));
  a.download = "surge.patch";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
});
for (const input of document.querySelectorAll("input[type=file]")) {
  input.addEventListener("change", async () => {
    const file = input.files[0];
    if (!file) return;
    if (file.size > 200000) { $("files-said").textContent = `${file.name} is longer than 200 kB.`; return; }
    $(input.dataset.for).value = await file.text();
    $("files-said").textContent = `${file.name} is loaded. Press Check these files.`;
  });
}
$("check-files").addEventListener("click", async () => {
  const files = Object.fromEntries(FILES.map((f) => [f, $(`f-${f}`).value]));
  try {
    const found = (await call("/api/sites", files)).sites;
    const site = found.find((s) => s.name === state.request.site) || found[0];
    const request = { ...readForm(), site: site.name, max_replicas: site.pods_max };
    const got = await call("/api/check", { files, original: files, ...request });
    sites = found;
    state = { files, original: files, request };
    asked++;
    fillForm();
    show(got);
    $("files-said").textContent = `Read ${found.length} site${found.length === 1 ? "" : "s"}. Set maxReplicas at the top.`;
    $("request").scrollIntoView({ behavior: "smooth", block: "center" });
  } catch (e) { $("files-said").textContent = e.message; }
});
$("reset").addEventListener("click", () => start(true).catch((e) => fail(e.message)));

async function start(fresh) {
  let kept = null;
  if (!fresh) { try { kept = JSON.parse(sessionStorage.getItem(KEY)); } catch { /* start with the sample */ } }
  if (!kept?.files || !kept.request) {
    const s = await call("/api/sample");
    kept = { files: s.files, original: s.files, request: s.request };
  }
  asked++;
  state = kept;
  rehearsed = null;
  $("rehearsal").hidden = true;
  $("files-said").textContent = "";
  document.querySelectorAll("input[type=file]").forEach((i) => { i.value = ""; });
  sites = (await call("/api/sites", state.files)).sites;
  fillForm();
  await refresh();
}
start(false).catch((e) => fail(e.message));
