type Signals = { name: string; rps: number; saturation: number; p95Ms: number; errorRate: number; ok: boolean };
type View = {
  error?: string;
  budgets: { label: string; target: number; remaining: number }[];
  costPerHour: number;
  limits: { costPerHour: number; saturation: number };
  changes: { id: string; author: string; title: string; why: string; shipped: boolean; verdict: null | { safe: boolean; checks: { name: string; pass: boolean; detail: string }[] } }[];
  report: null | { ready: boolean; costPerHour: number; stages: { share: number; viewers: number; services: Signals[] }[] };
  night: null | {
    viewers: number; signals: Signals[]; healthy: boolean; over: boolean;
    log: { call: string; by: string; result: string; ok: boolean }[];
    next: null | { text: string; needsApproval: boolean };
  };
};

const $ = (id: string) => document.getElementById(id)!;
const esc = (s: string) => s.replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`);
const pct = (n: number) => `${Math.round(n * 100)}%`;
const num = (n: number) => n.toLocaleString("en-US");

function table(signals: Signals[]): string {
  const rows = signals
    .map((s) => `<tr><td>${esc(s.name)}</td><td>${num(s.rps)}</td><td>${pct(s.saturation)}</td><td>${num(s.p95Ms)} ms</td><td>${(s.errorRate * 100).toFixed(1)}%</td><td class="${s.ok ? "good" : "bad"}">${s.ok ? "OK" : "Over limit"}</td></tr>`)
    .join("");
  return `<div class="scroll"><table><tr><th>Service</th><th>Requests/s</th><th>Saturation</th><th>p95 latency</th><th>Errors</th><th></th></tr>${rows}</table></div>`;
}

function render(v: View) {
  $("status").textContent = v.error ? `Not done: ${v.error}` : "";
  $("budgets").innerHTML = `<p class="muted">${v.budgets.map((b) => `${esc(b.label)} (target ${b.target}%): ${pct(b.remaining)} error budget left`).join(" · ")} · Running cost $${v.costPerHour.toFixed(2)} an hour, ceiling $${v.limits.costPerHour}</p>`;

  const r = v.report;
  if (!r) $("report").innerHTML = `<p class="muted">Not tested with the current settings.</p>`;
  else {
    const at = r.stages.find((s) => s.share === 1)!;
    const steps = r.stages.map((s) => `${num(s.viewers)} viewers: ${s.services.filter((x) => !x.ok).length} over limit`).join(" · ");
    $("report").innerHTML = `<p class="${r.ready ? "good" : "bad"}">${r.ready ? "Ready for the final" : "Not ready for the final"} <span class="muted">at ${num(at.viewers)} forecast viewers, saturation limit ${pct(v.limits.saturation)}</span></p>${table(at.services)}<p class="muted">Ramp: ${steps}</p>`;
  }

  $("changes").innerHTML = v.changes
    .map((c) => {
      const verdict = c.verdict
        ? `<p class="${c.verdict.safe ? "good" : "bad"}">${c.shipped ? "Shipped" : c.verdict.safe ? "Safe to ship" : "Blocked"}</p><ul>${c.verdict.checks.map((k) => `<li class="${k.pass ? "" : "bad"}">${k.pass ? "Pass" : "Fail"}: ${esc(k.name)}. ${esc(k.detail)}</li>`).join("")}</ul>`
        : "";
      return `<article><h3>${c.id} ${esc(c.title)} <span class="tag">${c.author}</span></h3><p class="muted">${esc(c.why)}</p><div class="row">
        <button class="quiet" data-act="check" data-id="${c.id}" ${c.shipped ? "disabled" : ""}>Run checks on ${c.id}</button>
        <button data-act="ship" data-id="${c.id}" ${c.shipped || !c.verdict?.safe ? "disabled" : ""}>Ship ${c.id}</button></div>${verdict}</article>`;
    })
    .join("");

  const n = v.night;
  if (!n) { $("night").innerHTML = `<p class="muted">Uses whatever you have shipped above.</p>`; return; }
  const head = n.over && n.healthy
    ? `<p class="good">All three incidents handled. The stream held.</p>`
    : `<p class="${n.healthy ? "good" : "bad"}">${n.healthy ? "Healthy" : "Incident in progress"} · ${num(n.viewers)} viewers</p>`;
  const button = n.next
    ? n.next.needsApproval
      ? `<p>The agent wants <code>${esc(n.next.text)}</code>. This one waits for you.</p><div class="row"><button class="quiet" data-act="agent">Let the agent try it alone</button><button data-act="approve">Approve rollback</button></div>`
      : `<p>Next: <code>${esc(n.next.text)}</code></p><button data-act="agent">Let the agent act</button>`
    : "";
  const log = n.log.map((l) => `<li class="${l.by === "Alarm" || !l.ok ? "bad" : ""}">${l.by === "Alarm" ? "Alarm: " : `${l.by}: `}${esc(l.call)}${l.result ? ` → ${esc(l.result)}` : ""}</li>`).join("");
  $("night").innerHTML = `${head}${table(n.signals)}${button}
    <p class="muted">Try to break the guardrails:</p>
    <div class="row"><button class="quiet" data-act="unsafe" data-id="too-many">Ask for 500 replicas</button><button class="quiet" data-act="unsafe" data-id="shell">Ask for a shell command</button><button class="quiet" data-act="unsafe" data-id="rollback">Roll back without approval</button></div>
    <h3>Tool log</h3><ul>${log}</ul>`;
}

async function call(path: string, method = "GET") {
  try {
    const res = await fetch(path, { method });
    render((await res.json()) as View);
  } catch {
    $("status").textContent = "The server did not answer. Try again.";
  }
}

document.addEventListener("click", (e) => {
  const b = (e.target as HTMLElement).closest("button");
  if (!b) return;
  const act = b.id === "reset" ? "reset" : b.dataset.act;
  if (act) void call(`/api/${act}${b.dataset.id ? `/${b.dataset.id}` : ""}`, "POST");
});

void call("/api/state");
export {};
