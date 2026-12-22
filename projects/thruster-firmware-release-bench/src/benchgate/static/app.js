const $ = (id) => document.getElementById(id);
const PARAMS = ["KP", "KI", "DUTY_SLEW_PER_S", "ANTI_WINDUP"];
let meta, current;

async function api(path, body) {
  const options = body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {};
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Check the settings and try again.");
  return data;
}

function table(id, head, rows) {
  const node = $(id);
  node.replaceChildren();
  [head, ...rows].forEach((cells, i) => {
    const tr = node.insertRow();
    cells.forEach((cell) => {
      const td = document.createElement(i ? "td" : "th");
      const [text, cls] = Array.isArray(cell) ? cell : [cell];
      td.textContent = text;
      if (cls) td.className = cls;
      tr.append(td);
    });
  });
}

const mark = (ok) => (ok ? ["pass", "pass"] : ["FAIL", "fail"]);

function chart(bench) {
  const x = (t) => 36 + (t / 5) * 556;
  const top = Math.max(bench.target * 1.6, ...bench.step.map((p) => p[1]), ...bench.jam.map((p) => p[1]));
  const y = (w) => 220 - (w / top) * 205;
  const line = (pts, colour) =>
    `<polyline fill="none" stroke="${colour}" stroke-width="2" points="${pts.map(([t, w]) => `${x(t)},${y(w)}`).join(" ")}"/>`;
  const axis = [0, 1, 2, 3, 4, 5].map((t) => `<text x="${x(t)}" y="236" fill="#8b9aab" font-size="11" text-anchor="middle">${t}s</text>`).join("");
  $("chart").innerHTML =
    `<rect x="${x(1)}" y="15" width="${x(2) - x(1)}" height="205" fill="#f0b35a" opacity=".08"/>` +
    `<line x1="36" x2="592" y1="${y(bench.target)}" y2="${y(bench.target)}" stroke="#8b9aab" stroke-dasharray="4 4"/>` +
    `<text x="2" y="${y(bench.target) + 4}" fill="#8b9aab" font-size="11">${bench.target}</text>` +
    line(bench.step, "#58a6ff") + line(bench.jam, "#f0b35a") + axis;
}

function ampsChart(bench) {
  const x = (t) => 36 + (t / 5) * 556;
  const top = Math.max(bench.current_limit * 1.3, ...bench.current.map((p) => p[1]));
  const y = (a) => 150 - (a / top) * 140;
  $("amps").innerHTML =
    `<line x1="36" x2="592" y1="${y(bench.current_limit)}" y2="${y(bench.current_limit)}" stroke="#ff7b72" stroke-dasharray="4 4"/>` +
    `<text x="2" y="${y(bench.current_limit) + 4}" fill="#ff7b72" font-size="11">${bench.current_limit} A</text>` +
    `<polyline fill="none" stroke="#58a6ff" stroke-width="2" points="${bench.current.map(([t, a]) => `${x(t)},${y(a)}`).join(" ")}"/>`;
}

function show(run) {
  current = run;
  $("result").hidden = false;
  $("releaseBox").hidden = !Object.keys(run.artifacts).length;
  $("verdict").textContent = run.passed ? `Run ${run.id} passed: ${run.title}` : `Run ${run.id} blocked: ${run.title}`;
  $("verdict").className = run.passed ? "pass" : "fail";
  $("reasons").replaceChildren(...run.reasons.map((r) => Object.assign(document.createElement("li"), { textContent: r })));
  if (run.bench) {
    chart(run.bench);
    ampsChart(run.bench);
    table("bench", ["Check", "Measured", "Limit", "Result"],
      run.bench.cases.map((c) => [c.name, `${c.value} ${c.unit}`, `${c.limit} ${c.unit}`, mark(c.passed)]));
  }
  table("builds", ["Target", "Cache", "Time", "Cache key"],
    run.builds.map((b) => [b.target, b.cached ? "reused" : ["rebuilt", "b"], `${b.ms} ms`, b.key]));
  table("tests", ["Test", "Result"], run.tests.map((t) => [t.name, mark(t.passed)]));
  $("downloads").replaceChildren(...Object.entries(run.artifacts).map(([name, a]) => {
    const button = document.createElement("button");
    button.className = "quiet";
    button.textContent = `Download ${name}${a.controlled ? " (controlled)" : ""}`;
    button.onclick = () => download(name);
    return button;
  }));
  $("manifest").hidden = !run.release;
  $("manifest").textContent = run.release ? JSON.stringify(run.release, null, 2) : "";
}

function say(id, text, ok) {
  $(id).textContent = text;
  $(id).className = ok ? "pass" : "fail";
}

async function audit() {
  const state = await api("api/state");
  $("chain").textContent = state.audit_intact ? "(hash chain intact)" : "(hash chain BROKEN)";
  table("audit", ["#", "UTC", "Who", "Action", "Outcome", "Detail"],
    state.audit.map((e) => [e.n, e.time, e.user, e.action, e.allowed ? ["allowed", "pass"] : ["refused", "fail"], e.detail]));
  return state;
}

async function download(name) {
  const response = await fetch(`api/runs/${current.id}/artifacts/${name}?user=${$("user").value}`);
  if (response.ok) {
    const link = Object.assign(document.createElement("a"), { href: URL.createObjectURL(await response.blob()), download: `${name}.so` });
    link.click();
    say("releaseMessage", `Downloaded ${name}.so`, true);
  } else {
    say("releaseMessage", (await response.json()).detail, false);
  }
  await audit();
}

function fill() {
  const params = meta.changes[$("change").value].params;
  PARAMS.forEach((p) => ($(p).value = params[p]));
}

$("change").onchange = fill;

$("run").onclick = async () => {
  $("run").disabled = true;
  say("message", "Building and testing...", true);
  say("releaseMessage", "", true);
  try {
    const tune = Object.fromEntries(PARAMS.map((p) => [p, Number($(p).value)]));
    show(await api("api/runs", { user: $("user").value, change: $("change").value, tune }));
    say("message", "Done. Result below.", true);
  } catch (error) {
    say("message", error.message, false);
  }
  $("run").disabled = false;
  await audit();
};

$("release").onclick = async () => {
  try {
    show(await api(`api/runs/${current.id}/release`, { user: $("user").value }));
    say("releaseMessage", "Release signed.", true);
  } catch (error) {
    say("releaseMessage", error.message, false);
  }
  await audit();
};

$("reset").onclick = async () => {
  await api("api/reset", {});
  location.reload();
};

(async () => {
  meta = await api("api/meta");
  $("user").replaceChildren(...Object.entries(meta.users).map(([k, u]) =>
    new Option(`${u.label}${u.us_person ? "" : " (not a U.S. person)"}`, k)));
  $("change").replaceChildren(...Object.entries(meta.changes).map(([k, c]) => new Option(c.title, k)));
  fill();
  const state = await audit();
  if (state.runs.length) show(state.runs[0]);
})();
