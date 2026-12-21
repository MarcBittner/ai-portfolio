interface Task { name: string; kind: string; deps: string[]; secs: number; items: number; retries: number; timeoutSecs: number }
interface Spec { name: string; parallelism: number; tasks: Task[] }
interface Finding { level: string; task: string; rule: string; text: string }
interface Unit { task: string; item: number; start: number; end: number; slot: number }
interface Plan { wall: number; criticalSecs: number; critical: string[]; queueSecs: number; units: Unit[] }
interface Saving { id: string; title: string; text: string; saved: number; wall: number }
interface PipelineView { spec: Spec; lint: Finding[]; plan?: Plan; planError?: string; savings?: Saving[] }
interface PlanResult { before: Plan; after: Plan; spec: Spec }
interface Scenario { id: string; title: string; story: string }
interface Ev { seq: number; kind: string; cmd: number; name: string; attempt?: number; result?: string; err?: string; at: number }
interface Replay { version: string; replayed: number; executed: number; error?: string }
interface RunView {
  id: string; service: string; scenario: Scenario; status: string; waiting: string; result: string; error: string
  clock: number; history: Ev[]; executed: Record<string, number>; replays: Replay[]; zones: { name: string; state: string }[]
}

const $ = (id: string): HTMLElement => {
  const el = document.getElementById(id);
  if (!el) throw new Error("missing #" + id);
  return el;
};

const esc = (s: string): string =>
  s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c] as string);

const mins = (s: number): string => {
  const m = Math.floor(s / 60);
  const r = s % 60;
  return m === 0 ? `${r}s` : r === 0 ? `${m} min` : `${m} min ${r}s`;
};

async function api<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error((data as { error?: string }).error ?? res.statusText);
  return data as T;
}

let pipelines: PipelineView[] = [];
let current = "checkout-api";
const chosen = new Set<string>();

function gantt(plan: Plan): string {
  const crit = new Set(plan.critical);
  const rows = new Map<string, Unit[]>();
  for (const u of plan.units) rows.set(u.task, [...(rows.get(u.task) ?? []), u]);
  let html = "";
  for (const [task, units] of rows) {
    const bars = units
      .map((u) => `<div class="bar${crit.has(task) ? " crit" : ""}" style="left:${(u.start / plan.wall) * 100}%;width:${Math.max(((u.end - u.start) / plan.wall) * 100, 0.6)}%" title="${esc(task)} #${u.item + 1}: ${mins(u.start)} to ${mins(u.end)} on runner ${u.slot + 1}"></div>`)
      .join("");
    html += `<div class="grow"><div class="glabel">${esc(task)}${units.length > 1 ? " ×" + units.length : ""}</div><div class="gtrack">${bars}</div></div>`;
  }
  return `<div class="gantt" id="gantt">${html}</div>`;
}

function stats(plan: Plan, label: string): string {
  return `<div class="stat"><b>${mins(plan.wall)}</b><span>${label}</span></div>`;
}

async function renderPipelines(): Promise<void> {
  const host = $("pipelines");
  const pv = pipelines.find((p) => p.spec.name === current);
  if (!pv) return;
  const picks = pipelines.map((p) => `<button class="pick${p.spec.name === current ? " on" : ""}" data-pipe="${esc(p.spec.name)}">${esc(p.spec.name)}</button>`).join("");
  let body = `<p>Pick a pipeline. The template is linted, scheduled on its runner pool, and each improvement is measured before anyone changes the pipeline.</p><div class="row" id="pipe-picks">${picks}</div>`;
  const lint = pv.lint.length
    ? pv.lint.map((f) => `<div class="find ${f.level}"><b>${esc(f.rule)}</b> · ${esc(f.task)} — ${esc(f.text)}</div>`).join("")
    : `<div class="find">No findings: dependencies resolve, images are pinned, deploy and test steps have timeouts.</div>`;
  body += `<h3>Template check (${pv.lint.length} finding${pv.lint.length === 1 ? "" : "s"})</h3><div id="lint">${lint}</div>`;
  if (pv.planError || !pv.plan) {
    body += `<h3>Schedule</h3><div class="find error" id="plan-error"><b>cannot schedule</b> — ${esc(pv.planError ?? "")}. Fix the template first; a cycle means the workflow can never start these tasks.</div>`;
    host.innerHTML = body;
    bindPipes();
    return;
  }
  let result: PlanResult;
  try {
    result = await api<PlanResult>("/api/plan", { name: current, options: [...chosen] });
  } catch (e) {
    host.innerHTML = body + `<p class="err">${esc(String(e))}</p>`;
    return;
  }
  const saved = result.before.wall - result.after.wall;
  body += `<h3>Where the time goes</h3><div class="stats">${stats(result.before, "wall clock today")}${stats(result.after, chosen.size ? "with the changes ticked below" : "no changes ticked")}`;
  body += `<div class="stat"><b id="saved">${saved > 0 ? "−" + mins(saved) : "0"}</b><span>saved</span></div>`;
  body += `<div class="stat"><b>${mins(result.after.criticalSecs)}</b><span>critical path (${result.after.critical.length} tasks)</span></div>`;
  body += `<div class="stat"><b>${mins(result.after.queueSecs)}</b><span>waiting for a runner</span></div></div>`;
  body += gantt(result.after);
  body += `<p class="note">Orange bars are the critical path: the chain that sets the minimum time however many runners exist. Blue bars run beside it and do not slow the release unless they wait for a runner.</p>`;
  body += `<h3>Changes, ranked by what each saves on its own</h3>`;
  body += (pv.savings ?? [])
    .map((s) => `<label class="opt"><input type="checkbox" data-opt="${esc(s.id)}"${chosen.has(s.id) ? " checked" : ""}><span><b>${esc(s.title)}</b><br><small>${esc(s.text)}</small></span><span class="save${s.saved === 0 ? " zero" : ""}">${s.saved > 0 ? "−" + mins(s.saved) : "no gain alone"}</span></label>`)
    .join("");
  body += `<p class="note">Tick two together: doubling the shards only pays off once there are runners for them.</p>`;
  host.innerHTML = body;
  bindPipes();
  host.querySelectorAll<HTMLInputElement>("input[data-opt]").forEach((cb) =>
    cb.addEventListener("change", () => {
      const id = cb.dataset.opt as string;
      if (cb.checked) chosen.add(id);
      else chosen.delete(id);
      void renderPipelines();
    }),
  );
}

function bindPipes(): void {
  $("pipelines").querySelectorAll<HTMLButtonElement>("button[data-pipe]").forEach((b) =>
    b.addEventListener("click", () => {
      current = b.dataset.pipe as string;
      chosen.clear();
      void renderPipelines();
    }),
  );
}

let scenarios: Scenario[] = [];
let scenario = "clean";
let run: RunView | null = null;
let message = "";

function evDetail(e: Ev): string {
  if (e.err) return esc(e.err);
  if (e.kind === "ActivityCompleted") return `${esc(e.result ?? "")}${e.attempt && e.attempt > 1 ? ` (attempt ${e.attempt})` : ""}`;
  if (e.kind === "SignalReceived" || e.kind === "SignalConsumed") return esc(e.result ?? "");
  if (e.kind === "TimerFired") return "timer fired";
  return esc(e.result ?? "");
}

function runPanel(r: RunView): string {
  let html = `<h3>${esc(r.id)} · ${esc(r.service)} <span class="badge ${esc(r.status)}" id="status">${esc(r.status)}</span></h3>`;
  html += `<p>${esc(r.scenario.story)}</p>`;
  if (r.result) html += `<p><b>Result:</b> <span id="result">${esc(r.result)}</span></p>`;
  if (r.error) html += `<p class="err"><b>Refused:</b> <span id="run-error">${esc(r.error)}</span></p>`;
  if (message) html += `<p class="err">${esc(message)}</p>`;
  html += `<div class="zones">${r.zones.map((z) => `<div class="zone"><b>${esc(z.name)}</b><br><span class="badge ${esc(z.state)}">${esc(z.state)}</span></div>`).join("")}</div>`;
  const over = r.status === "completed" || r.status === "failed";
  html += `<div class="row">
    <button class="btn" data-act="approve"${r.status === "waiting" || r.status === "worker-down" ? "" : " disabled"}>Approve promotion</button>
    <button class="btn bad" data-act="reject"${r.status === "waiting" || r.status === "worker-down" ? "" : " disabled"}>Reject</button>
    <button class="btn alt" data-act="worker-v1"${over ? " disabled" : ""}>Start a new worker (same code)</button>
    <button class="btn alt" data-act="worker-v2"${over ? " disabled" : ""}>Start a worker with reordered code</button></div>`;
  if (r.waiting) html += `<p class="note">Waiting for signal <b>${esc(r.waiting)}</b> from a person.</p>`;
  html += `<h3>Workers</h3><table id="workers"><tr><th>#</th><th>code</th><th>replayed from history</th><th>ran new work</th><th>outcome</th></tr>`;
  html += r.replays.map((w, i) => `<tr><td>${i + 1}</td><td>${esc(w.version)}</td><td>${w.replayed}</td><td>${w.executed}</td><td>${w.error ? `<span class="err">${esc(w.error)}</span>` : "ok"}</td></tr>`).join("");
  html += `</table><h3>Event history (${r.history.length} events, virtual clock ${mins(r.clock)})</h3><table id="history"><tr><th>#</th><th>at</th><th>event</th><th>name</th><th>detail</th></tr>`;
  html += r.history
    .map((e) => `<tr class="${e.kind === "ActivityAttemptFailed" || e.kind === "ActivityFailed" ? "ev-fail" : e.kind.startsWith("Signal") ? "ev-sig" : ""}"><td>${e.seq}</td><td>${mins(e.at)}</td><td>${esc(e.kind)}</td><td>${esc(e.name)}</td><td>${evDetail(e)}</td></tr>`)
    .join("");
  return html + "</table>";
}

function renderReleases(): void {
  const host = $("releases");
  let html = `<p>Start a release of a pipeline and pick what goes wrong. The run executes on the workflow engine; every step lands in the event history below.</p><div class="row" id="scenarios">`;
  html += scenarios.map((s) => `<button class="pick scen${s.id === scenario ? " on" : ""}" data-scen="${esc(s.id)}"><b>${esc(s.title)}</b><small>${esc(s.story)}</small></button>`).join("");
  html += `</div><div class="row"><label>Service <select id="service">${pipelines.map((p) => `<option${p.spec.name === current ? " selected" : ""}>${esc(p.spec.name)}</option>`).join("")}</select></label><button class="btn" id="start">Start release</button></div>`;
  if (run) html += `<div id="run">${runPanel(run)}</div>`;
  host.innerHTML = html;
  host.querySelectorAll<HTMLButtonElement>("button[data-scen]").forEach((b) =>
    b.addEventListener("click", () => {
      scenario = b.dataset.scen as string;
      renderReleases();
    }),
  );
  $("start").addEventListener("click", () => {
    const service = (document.getElementById("service") as HTMLSelectElement).value;
    void act(() => api<RunView>("/api/runs", { service, scenario }));
  });
  host.querySelectorAll<HTMLButtonElement>("button[data-act]").forEach((b) =>
    b.addEventListener("click", () => {
      if (!run) return;
      const id = run.id;
      const a = b.dataset.act as string;
      if (a === "approve" || a === "reject") {
        void act(async () => {
          await api<RunView>(`/api/runs/${id}/signal`, { name: "approve-promotion", payload: a });
          return api<RunView>(`/api/runs/${id}/worker`, { version: "v1" });
        });
      } else {
        void act(() => api<RunView>(`/api/runs/${id}/worker`, { version: a === "worker-v2" ? "v2" : "v1" }));
      }
    }),
  );
}

async function act(f: () => Promise<RunView>): Promise<void> {
  message = "";
  try {
    run = await f();
  } catch (e) {
    message = String(e instanceof Error ? e.message : e);
  }
  renderReleases();
}

function showTab(name: string): void {
  for (const id of ["pipelines", "releases", "about"]) $(id).hidden = id !== name;
  document.querySelectorAll<HTMLButtonElement>("#tabs button").forEach((b) => b.classList.toggle("on", b.dataset.tab === name));
}

async function boot(): Promise<void> {
  document.querySelectorAll<HTMLButtonElement>("#tabs button").forEach((b) => b.addEventListener("click", () => showTab(b.dataset.tab as string)));
  [pipelines, scenarios] = await Promise.all([api<PipelineView[]>("/api/pipelines"), api<Scenario[]>("/api/scenarios")]);
  await renderPipelines();
  renderReleases();
}

boot().catch((e) => {
  $("pipelines").innerHTML = `<p class="err">Could not load: ${esc(String(e))}</p>`;
});
