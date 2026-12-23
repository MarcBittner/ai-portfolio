"use strict";
const $ = (id) => document.getElementById(id);
let data, env = "dev", state;

const app = () => data.apps.find((a) => a.id === $("app").value);

function freshState() {
  state = { values: { ...app().values }, planned: {}, synced: [], reports: {} };
}

async function post(url, body) {
  const res = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const out = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof out.detail === "string" ? out.detail : "The request was not accepted.");
  return out;
}

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function drawEnvs() {
  $("envs").replaceChildren(...data.envs.map((e, i) => {
    const b = el("button", `${i + 1}. ${e}`, e === env ? "on" : "");
    b.dataset.env = e;
    const r = state.reports[e];
    const status = state.synced.includes(e) ? "Synced" : !r ? "Not checked" : r.blockers ? `${r.blockers} blocker(s)` : "Ready";
    b.append(el("small", status));
    b.onclick = () => { env = e; $("syncMsg").textContent = ""; draw(); };
    return b;
  }));
}

function diffPane(text, other, cls) {
  const theirs = new Set(other.split("\n"));
  const pre = el("pre");
  pre.append(...text.split("\n").map((line) => el("span", line, line && !theirs.has(line) ? cls : "")));
  return pre;
}

function draw() {
  drawEnvs();
  const a = app();
  $("version").textContent = `chart ${a.current} to ${a.target}`;
  $("valuesTitle").textContent = `Values file: ${env}`;
  $("values").value = state.values[env];
  const r = state.reports[env];
  $("findings").replaceChildren(...(r ? r.findings : []).map((f) => {
    const li = el("li", undefined, f.level);
    const tag = { block: "Blocker", warn: "Warning", planned: "Planned" }[f.level];
    li.append(el("b", `${tag}: ${f.title.replaceAll("`", "")}`), el("div", f.detail), el("div", f.fix.replaceAll("`", ""), "fix"));
    return li;
  }));
  $("summary").textContent = !r ? "Press Run preflight to render both chart versions."
    : r.blockers ? `${r.blockers} blocker(s). This upgrade must not be synced yet.`
    : `No blockers. ${env} can be synced.`;
  const immutable = r && r.findings.some((f) => f.code === "immutable");
  $("planBox").hidden = !immutable;
  $("planned").checked = (state.planned[env] || []).includes("immutable");
  $("sync").disabled = !r || r.blockers > 0;
  $("diffCard").hidden = !r;
  if (r) {
    $("diff").replaceChildren(...r.changes.map((c) => {
      const box = el("div");
      box.append(el("h2", `${c.kind} ${c.name}`));
      const pair = el("div", undefined, "pair");
      pair.append(diffPane(c.before, c.after, "del"), diffPane(c.after, c.before, "add"));
      box.append(pair);
      return box;
    }));
  }
}

function invalidate(from) {
  for (const e of data.envs.slice(data.envs.indexOf(from))) {
    state.synced = state.synced.filter((s) => s !== e);
  }
  delete state.reports[from];
  $("outCard").hidden = true;
  $("syncMsg").textContent = "";
}

async function run() {
  const at = env;
  $("syncMsg").textContent = "";
  $("summary").textContent = "Rendering with helm...";
  try {
    state.reports[at] = await post("/api/preflight", {
      app: app().id, env: at, gke: $("gke").value, values: state.values[at], planned: state.planned[at] || [],
    });
    draw();
  } catch (err) {
    delete state.reports[at];
    draw();
    $("summary").textContent = err.message;
  }
}

async function init() {
  data = await (await fetch("/api/apps")).json();
  $("app").append(...data.apps.map((a) => new Option(a.title, a.id)));
  $("gke").append(...data.gke.map((v) => new Option(v, v)));
  $("gke").value = data.gke.at(-1);
  const restart = () => { env = "dev"; freshState(); $("outCard").hidden = true; $("syncMsg").textContent = ""; draw(); };
  $("app").onchange = restart;
  $("gke").onchange = restart;
  $("values").oninput = () => {
    state.values[env] = $("values").value;
    invalidate(env);
    $("sync").disabled = true;
    $("summary").textContent = "Values changed. Run preflight again.";
    $("findings").replaceChildren();
    $("diffCard").hidden = true;
    drawEnvs();
  };
  $("run").onclick = run;
  $("reset").onclick = () => { state.values[env] = app().values[env]; invalidate(env); state.planned[env] = []; draw(); };
  $("move").onclick = async () => {
    const at = env;
    try {
      state.values[at] = (await post("/api/fix", { app: app().id, values: state.values[at] })).values;
      invalidate(at);
      draw();
      await run();
    } catch (err) {
      $("summary").textContent = err.message;
    }
  };
  $("planned").onchange = () => { state.planned[env] = $("planned").checked ? ["immutable"] : []; run(); };
  $("sync").onclick = async () => {
    try {
      const out = await post("/api/sync", {
        app: app().id, env, gke: $("gke").value, values: state.values, planned: state.planned, synced: state.synced,
      });
      state.synced = out.synced;
      drawEnvs();
      $("syncMsg").textContent = `${env} synced (simulated). The runbook and Application are below.`;
      $("runbook").textContent = out.runbook;
      $("application").textContent = out.application;
      $("outCard").hidden = false;
    } catch (err) {
      $("syncMsg").textContent = err.message;
    }
  };
  restart();
}

init();
