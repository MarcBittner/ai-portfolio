interface NodeView { name: string; state: string; job?: string; team?: string; utilNow: number; idleFor: number; why?: string; offerHours?: number; trend: number[] }
interface Cluster { id: string; provider: string; region: string; gpu: string; paidRate: number; nodes: NodeView[]; gpus: number; idleGpus: number; utilization: number; weekSpend?: number; idleSpend?: number }
interface Offer { id: string; cluster: string; node: string; gpus: number; gpu: string; hours: number; earns: number; state: string; note: string }
interface Alert { id: string; cluster: string; node: string; severity: string; cause: string; advice: string; count: number; signals: Record<string, number>; firstMinutesAgo: number; handled: boolean }
interface Audit { at: string; who: string; action: string; target: string; result: string }
interface KubeCall { cluster: string; method: string; path: string; body?: string; status: number }
interface Job { name: string; cluster: string; gpus: number; hours: number }
interface State { clusters: Cluster[]; offers: Offer[]; jobs: Job[]; pages: Alert[]; rawAlerts: number; audit: Audit[]; kubeCalls: KubeCall[] }
interface Spec { gpu: string; count: number; hours: number; dataset: string }
interface Verdict { cluster: string; fits: boolean; reason: string; copyHours: number; cost: number }
interface Plan { spec: Spec; verdicts: Verdict[]; pick?: string; recall?: string[]; recallText?: string }
interface Source { by: "model" | "rules"; label: string }
interface Person { id: string; name: string; org: string; orgName: string; roles: string[] }

let token = "";
let people: Person[] = [];
let lastText = "";

const $ = <T extends HTMLElement = HTMLElement>(id: string): T => document.getElementById(id) as T;
const esc = (v: unknown): string => String(v).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const money = (n: number): string => "$" + Math.round(n).toLocaleString("en-US");

function toast(msg: string, bad = false): void {
  const t = $("toast");
  t.textContent = msg;
  t.className = bad ? "err" : "";
  t.style.display = "block";
  window.setTimeout(() => { t.style.display = "none"; }, 5000);
}

async function api<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method,
    headers: { authorization: "Bearer " + token, "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error ?? "request failed");
  return data as T;
}

function act(button: HTMLButtonElement, fn: () => Promise<void>): void {
  button.disabled = true;
  fn().catch((e: Error) => toast(e.message, true)).finally(() => { button.disabled = false; });
}

const source = (s: Source): string =>
  s.by === "model" ? `<div class="src">Read by a model (${esc(s.label)}), checked by code.</div>`
    : `<div class="src">Answered by fixed rules, not a model: ${esc(s.label)}.</div>`;

function spark(values: number[]): string {
  const pts = values.map((v, i) => `${(i / (values.length - 1)) * 100},${21 - v / 5}`).join(" ");
  return `<svg viewBox="0 0 100 22" preserveAspectRatio="none"><polyline points="${pts}" fill="none" stroke="#2f81f7" stroke-width="1.5" vector-effect="non-scaling-stroke"/></svg>`;
}

const stateName: Record<string, string> = { busy: "working", sellable: "can sell", leased: "rented out", idle: "idle", free: "free", stalled: "stalled", broken: "broken", cordoned: "cordoned" };

function nodeRow(n: NodeView): string {
  const detail = n.job ? `${n.job} (${n.team})` : n.state === "leased" ? "marketplace buyer" : n.idleFor ? `idle ${n.idleFor} h` : "";
  return `<div class="node" title="${esc(n.why ?? "")}"><div>${esc(n.name)}<small>${esc(detail)}${n.why && n.state !== "leased" ? ": " + esc(n.why) : ""}</small></div>${spark(n.trend)}<span class="chip ${esc(n.state)}">${esc(stateName[n.state] ?? n.state)}</span></div>`;
}

function render(s: State): void {
  const sum = (f: (c: Cluster) => number): number => s.clusters.reduce((a, c) => a + f(c), 0);
  const gpus = sum(c => c.gpus);
  const rented = s.offers.filter(o => o.state === "rented");
  const showSpend = s.clusters.some(c => c.weekSpend !== undefined);
  const tile = (label: string, value: string): string => `<div class="tile"><span class="dim">${label}</span><b>${value}</b></div>`;
  $("tiles").innerHTML =
    tile("Clusters / GPUs", `${s.clusters.length} / ${gpus}`) +
    tile("GPUs idle right now", String(sum(c => c.idleGpus))) +
    tile("Paid for idle GPUs, 7 days", showSpend ? money(sum(c => c.idleSpend ?? 0)) : "hidden for your role") +
    tile("Expected from rented hours", showSpend ? money(rented.reduce((a, o) => a + o.earns, 0)) : "hidden for your role");

  $("clusters").innerHTML = s.clusters.map(c =>
    `<div class="cluster"><b>${esc(c.id)}</b><div class="src">${esc(c.provider)} · ${esc(c.region)} · ${c.gpus} × ${esc(c.gpu)} · ${c.utilization}% used this week${c.weekSpend !== undefined ? ` · ${money(c.weekSpend)} spend, ${money(c.idleSpend ?? 0)} idle` : ""}</div>${c.nodes.map(nodeRow).join("")}</div>`).join("");

  $("offers").innerHTML = s.offers.length === 0 ? "" :
    `<div class="scroll"><table><tr><th>Node</th><th>GPUs</th><th>Hours</th><th>You earn</th><th>Status</th><th></th></tr>${s.offers.map(o =>
      `<tr><td>${esc(o.node)}</td><td>${o.gpus} × ${esc(o.gpu)}</td><td>${o.hours}</td><td>${showSpend ? money(o.earns) : "hidden"}</td><td>${esc(o.state)}<div class="src">${esc(o.note)}</div></td><td>${o.state === "rented" ? `<button data-recall="${esc(o.id)}">Take back</button>` : ""}</td></tr>`).join("")}</table></div>`;

  const paging = s.pages.filter(p => p.severity === "page").length;
  $("alertsum").textContent = `${s.rawAlerts} raw alerts from your clusters, grouped by cause: ${s.pages.length} problems, ${paging} worth waking someone for.`;
  $("pages").innerHTML = s.pages.map(p =>
    `<div class="alert ${esc(p.severity)}"><b>${p.severity === "page" ? "Page" : "Ticket"}: ${esc(p.node)}</b> · ${esc(p.cause)}<div class="src">${p.count} alerts folded in: ${Object.entries(p.signals).map(([k, v]) => `${esc(k)} ×${v}`).join(", ")} · first seen ${p.firstMinutesAgo} min ago</div><p>${esc(p.advice)}</p>${p.severity === "page" ? (p.handled ? `<span class="chip busy">cordoned</span> ` : `<button data-cordon="${esc(p.id)}">Cordon node</button> `) : ""}<button data-update="${esc(p.id)}">Draft the customer update</button><div id="u-${esc(p.id)}"></div></div>`).join("");

  $("audit").innerHTML = s.audit.length === 0 ? `<p class="src">Nothing yet, or your role cannot read it.</p>` :
    `<table><tr><th>Time (UTC)</th><th>Who</th><th>Action</th><th>Target</th><th>Result</th></tr>${s.audit.slice(0, 12).map(a =>
      `<tr><td>${esc(a.at)}</td><td>${esc(a.who)}</td><td>${esc(a.action)}</td><td>${esc(a.target)}</td><td>${esc(a.result)}</td></tr>`).join("")}</table>`;
  $("calls").textContent = s.kubeCalls.map(c => `${c.status} ${c.method} ${c.cluster}${c.path}\n    ${c.body ?? ""}`).join("\n") || "No writes yet.";
}

async function refresh(): Promise<void> {
  render(await api<State>("GET", "/api/state"));
}

function renderPlan(plan: Plan, src?: Source): void {
  const s = plan.spec;
  $("plan").innerHTML = `<div class="note">${src ? source(src) : ""}<b>${s.count} × ${esc(s.gpu)} for ${s.hours} h${s.dataset ? " on " + esc(s.dataset) : ""}</b>
    <div class="scroll"><table><tr><th>Cluster</th><th>Verdict</th><th>Why</th><th>Cost</th></tr>${plan.verdicts.map(v =>
    `<tr><td>${esc(v.cluster)}</td><td class="${v.fits ? "busy" : "idle"}">${v.cluster === plan.pick ? "best choice" : v.fits ? "fits" : "no"}</td><td>${esc(v.reason)}</td><td>${v.fits ? money(v.cost) : ""}</td></tr>`).join("")}</table></div>
    ${plan.pick ? `<p><button class="go" id="runjob">Run on ${esc(plan.pick)}</button></p>`
      : plan.recall ? `<p>${esc(plan.recallText)}</p><button class="go" id="recover">Take them back</button>`
        : `<p>No cluster can take this job, even with rented nodes returned.</p>`}</div>`;
  document.getElementById("runjob")?.addEventListener("click", e => act(e.target as HTMLButtonElement, async () => {
    const j = await api<Job>("POST", "/api/jobs", s);
    $("plan").innerHTML = `<div class="note">Started <b>${esc(j.name)}</b>: ${j.gpus} GPUs on ${esc(j.cluster)}, as a Kubernetes Job.</div>`;
    await refresh();
  }));
  document.getElementById("recover")?.addEventListener("click", e => act(e.target as HTMLButtonElement, async () => {
    const back = await api<Offer[]>("POST", "/api/recover", s);
    toast(`Took back ${back.map(o => o.node).join(" and ")}`);
    await refresh();
    const again = await api<{ plan: Plan; source: Source }>("POST", "/api/ask", { text: lastText });
    renderPlan(again.plan, again.source);
  }));
}

async function ask(): Promise<void> {
  lastText = $<HTMLTextAreaElement>("text").value;
  $("plan").innerHTML = `<p class="src">Reading your request (a small model can take a few seconds)…</p>`;
  try {
    const r = await api<{ plan: Plan; source: Source }>("POST", "/api/ask", { text: lastText });
    renderPlan(r.plan, r.source);
  } catch (e) {
    $("plan").innerHTML = `<div class="note">${esc((e as Error).message)}</div>`;
  }
  await refresh();
}

async function signIn(id: string): Promise<void> {
  token = (await api<{ token: string }>("POST", "/api/signin", { person: id })).token;
  const p = people.find(x => x.id === id) as Person;
  $("roles").textContent = `${p.orgName} · role: ${p.roles.join(", ")}`;
  $("plan").innerHTML = "";
  $("peekout").innerHTML = "";
  await refresh();
}

async function start(): Promise<void> {
  people = await api<Person[]>("GET", "/api/people");
  const who = $<HTMLSelectElement>("who");
  who.innerHTML = people.map(p => `<option value="${esc(p.id)}">${esc(p.name)}</option>`).join("");
  who.addEventListener("change", () => { signIn(who.value).catch((e: Error) => toast(e.message, true)); });
  $("reset").addEventListener("click", e => act(e.target as HTMLButtonElement, async () => {
    await api("POST", "/api/reset");
    $("plan").innerHTML = "";
    $("peekout").innerHTML = "";
    await refresh();
  }));
  $("sell").addEventListener("click", e => act(e.target as HTMLButtonElement, async () => {
    const made = await api<Offer[]>("POST", "/api/offers").catch(async (err: Error) => { await refresh(); throw err; });
    toast(`Listed ${made.length} idle nodes`);
    await refresh();
  }));
  $("ask").addEventListener("click", e => act(e.target as HTMLButtonElement, ask));
  $("ask2").addEventListener("click", e => act(e.target as HTMLButtonElement, async () => {
    $<HTMLTextAreaElement>("text").value = "8 A100s for 4 hours to retrain on clinic-audio";
    await ask();
  }));
  $("peek").addEventListener("click", e => act(e.target as HTMLButtonElement, async () => {
    const me = people.find(p => p.id === who.value) as Person;
    const target = me.org === "helix" ? "quartz-serving" : "lab-onprem";
    try {
      await api("GET", "/api/clusters/" + target);
      $("peekout").innerHTML = `<div class="note">Opened ${esc(target)}</div>`;
    } catch (err) {
      $("peekout").innerHTML = `<div class="note">GET /api/clusters/${esc(target)} → ${esc((err as Error).message)}</div>`;
    }
    await refresh();
  }));
  document.body.addEventListener("click", e => {
    const b = (e.target as HTMLElement).closest("button");
    if (!b) return;
    const { recall, cordon, update } = b.dataset;
    if (recall) act(b, async () => {
      await api("POST", `/api/offers/${recall}/recall`).finally(refresh);
      toast("Node returned to your fleet");
    });
    if (cordon) act(b, async () => {
      await api("POST", `/api/alerts/${cordon}/cordon`).finally(refresh);
      toast("Node cordoned");
    });
    if (update) act(b, async () => {
      $("u-" + update).innerHTML = `<p class="src">Drafting…</p>`;
      const r = await api<{ text: string; source: Source }>("POST", `/api/alerts/${update}/update`);
      const note = r.source.by === "model" ? `Drafted by a model (${r.source.label}), numbers checked by code.` : `Template text, not a model: ${r.source.label}.`;
      $("u-" + update).innerHTML = `<div class="note">${esc(r.text)}<div class="src">${esc(note)}</div></div>`;
    });
  });
  await signIn(people[0].id);
}

start().catch((e: Error) => toast(e.message, true));
