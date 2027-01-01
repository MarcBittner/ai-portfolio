const $ = (id) => document.getElementById(id);
const form = $("plan");
const visitor = (() => {
  let id = null;
  try { id = localStorage.getItem("visitor"); } catch { /* storage can be switched off */ }
  if (!id) {
    id = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");
    try { localStorage.setItem("visitor", id); } catch { /* one visit only, then */ }
  }
  return id;
})();

async function api(path, body) {
  const response = await fetch(path, {
    method: body === undefined ? "GET" : "POST",
    headers: { "X-Visitor": visitor, "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "The request was not accepted.");
  return data;
}

const plan = () => {
  const values = Object.fromEntries(new FormData(form));
  for (const key of ["batch", "drain", "watch", "limit"]) values[key] = Number(values[key]);
  return values;
};

function fleet(boxes) {
  $("fleet").replaceChildren(...boxes.map((box) => {
    const item = document.createElement("li");
    item.className = !box.serving ? "out" : box.version === "2.3" ? "" : "new";
    const version = document.createElement("b");
    version.textContent = box.version;
    item.append(box.name, version, box.serving ? "serving" : "out");
    return item;
  }));
}

function chart(id, values, color, unit) {
  const box = $(id);
  const width = Math.max(box.clientWidth, 200), height = 130, left = 30, bottom = 16;
  const top = Math.max(5, ...values);
  const x = (i) => left + (i / Math.max(values.length - 1, 1)) * (width - left - 6);
  const y = (v) => 6 + (1 - v / top) * (height - bottom - 10);
  const line = values.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
  const grid = [0, top].map((v) => `<line x1="${left}" x2="${width}" y1="${y(v)}" y2="${y(v)}" stroke="#dfe2e7"/>` +
    `<text x="${left - 5}" y="${y(v) + 4}" text-anchor="end">${v}</text>`).join("");
  const end = values.length ? `<text x="${width - 4}" y="${height - 3}" text-anchor="end">${values.length} s</text>` : "";
  const empty = values.length ? "" : `<text x="${width / 2}" y="${height / 2}" text-anchor="middle">no traffic yet</text>`;
  box.innerHTML = `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${values.reduce((a, b) => a + b, 0)} ${unit} in total">` +
    `${grid}<polyline points="${line}" fill="none" stroke="${color}" stroke-width="2" stroke-linejoin="round"/>` +
    `<line class="cross" y1="6" y2="${height - bottom - 4}" stroke="#16181d" stroke-width="1" visibility="hidden"/>` +
    `<text x="${left}" y="${height - 3}">0 s</text>${end}${empty}</svg>`;
  const svg = box.firstChild, cross = svg.querySelector(".cross");
  let tip = null;
  svg.onpointermove = (event) => {
    if (!values.length) return;
    const at = ((event.clientX - svg.getBoundingClientRect().left) / svg.clientWidth) * width;
    const i = Math.max(0, Math.min(values.length - 1, Math.round(((at - left) / (width - left - 6)) * (values.length - 1))));
    cross.setAttribute("x1", x(i)); cross.setAttribute("x2", x(i)); cross.setAttribute("visibility", "visible");
    if (!tip) { tip = document.createElement("div"); tip.className = "tip"; box.append(tip); }
    tip.textContent = `second ${i + 1}: ${values[i]} ${unit}`;
  };
  svg.onpointerleave = () => { cross.setAttribute("visibility", "hidden"); tip?.remove(); tip = null; };
}

let shown = [];
function charts(series) {
  shown = series;
  chart("chart-failed", series.map((row) => row[1]), "#d03b3b", "failed");
  chart("chart-slow", series.map((row) => row[2]), "#2a78d6", "slow");
}
addEventListener("resize", () => charts(shown));

function say(headline, detail, ok) {
  $("headline").textContent = headline;
  $("detail").textContent = detail;
  $("verdict").className = "verdict" + (ok === undefined ? "" : ok ? " ok" : " bad");
}

function fact(name, value, code) {
  const term = document.createElement("dt"), text = document.createElement("dd");
  term.textContent = name;
  const inner = code ? document.createElement("code") : text;
  inner.textContent = value;
  if (code) text.append(inner);
  $("facts").append(term, text);
}

const ALERTS = {
  NewVersionErrorRate: "NewVersionErrorRate: the new version fails more than the old one",
  MemoryGrowing: "MemoryGrowing: a server holds more than 1.9 MB it never gives back",
};

function show(result) {
  say(result.verdict.headline, result.verdict.detail, result.verdict.ok);
  charts(result.series);
  $("facts").replaceChildren();
  const alerts = result.failure ? result.failure.alerts : result.after_alerts;
  fact("Alert", alerts.length ? alerts.map((a) => ALERTS[a] || a).join("; ") : "none stopped this run");
  fact("Playbook task", result.failure && result.failure.task
    ? result.failure.task.replace("Roll out the release in batches : ", "") : "no task failed");
  fact("First log line", result.log_line || "no failed request", Boolean(result.log_line));
  const last = result.gates[result.gates.length - 1];
  if (last) {
    const of = (failed, all) => `${failed.toLocaleString("en-US")} failed of ${all.toLocaleString("en-US")}`;
    const old = last.old_requests ? `old version ${of(last.old_failed, last.old_requests)}`
      : "no old version left to compare with";
    fact("Last check", `new version ${of(last.new_failed, last.new_requests)}, ${old}, ` +
      `in the ${result.settings.watch} s watched (Prometheus)`);
  }
  const same = result.prometheus.requests === result.requests && result.prometheus.failed === result.failed;
  fact("Counts", `traffic log ${result.failed.toLocaleString("en-US")} failed of ${result.requests.toLocaleString("en-US")}; ` +
    `Prometheus ${result.prometheus.failed.toLocaleString("en-US")} of ${result.prometheus.requests.toLocaleString("en-US")}` +
    (same ? ", the same" : ", not the same"));
  fact("Fewest serving", `${result.serving_low} of 8 servers, sampled ten times a second`);
  $("evidence").hidden = false;
}

function compared(data) {
  for (const [id, result] of [["c-all", data.all_at_once], ["c-plan", data.plan]]) {
    $(id).textContent = result.failed.toLocaleString("en-US");
    $(`${id}-note`).textContent = `of ${result.requests.toLocaleString("en-US")} requests. ` +
      `Fewest servers serving: ${result.serving_low}.`;
  }
  $("compared").hidden = false;
  $("compared").scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function busy(on) {
  for (const element of [$("go"), $("compare"), $("reset"), ...form.elements]) element.disabled = on;
}

async function follow(path) {
  const chosen = plan(); // read first: a disabled control is left out of the form's data
  busy(true);
  $("compared").hidden = true;
  try {
    const { run } = await api(path, chosen);
    say("Running", "A real playbook is working through the servers. The buttons come back when it ends, usually after one to two minutes.");
    $("stage").textContent = "Starting";
    for (;;) {
      await new Promise((resolve) => setTimeout(resolve, 600));
      const body = await api(`/api/run/${run}`);
      if (body.stage) $("stage").textContent = body.stage;
      if (body.boxes) fleet(body.boxes);
      if (body.series) charts(body.series);
      if (!body.done) continue;
      if (body.error) throw new Error(body.error);
      $("stage").textContent = "";
      if (body.result) show(body.result);
      if (body.compare) { await load(); compared(body.compare); }
      break;
    }
  } catch (error) {
    $("stage").textContent = "";
    say("Not run", error.message, false);
  } finally {
    busy(false);
  }
}

async function load() {
  const state = await api("/api/state");
  const select = form.elements.fault;
  if (!select.options.length) {
    for (const [value, text] of Object.entries(state.faults)) select.add(new Option(text, value));
    select.value = "orders";
  }
  if (state.plan) for (const [key, value] of Object.entries(state.plan)) form.elements[key].value = value;
  fleet(state.boxes);
  if (state.last) show(state.last); else charts([]);
}

form.addEventListener("submit", (event) => { event.preventDefault(); follow("/api/rollout"); });
$("compare").addEventListener("click", () => follow("/api/compare"));
$("reset").addEventListener("click", async () => {
  try {
    await api("/api/reset", null);
    location.reload();
  } catch (error) {
    say("Not reset", error.message, false);
  }
});

const TOUR = [
  "Choose what is wrong with release 2.4. Try the one where the health check passes but orders fail.",
  "Press Roll out and watch the boxes. A server with a dashed border is out of service while it is updated.",
  "Read the answer above the boxes. Below it are the alert, the playbook task and the log line behind it.",
  "Press Compare with all at once to see what the same release would cost without batches.",
];
let step = 0;
function tour(at) {
  step = at;
  $("tour").hidden = at >= TOUR.length;
  if (at >= TOUR.length) return;
  $("tour-text").textContent = `Step ${at + 1} of ${TOUR.length}. ${TOUR[at]}`;
  $("tour-next").textContent = at === TOUR.length - 1 ? "Close" : "Next";
}
$("tour-start").addEventListener("click", () => tour(0));
$("tour-next").addEventListener("click", () => tour(step + 1));

load().catch((error) => say("Could not load the page", error.message, false));
