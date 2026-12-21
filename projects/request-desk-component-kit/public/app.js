const $ = (s) => document.querySelector(s);
const COLS = [
  { key: "id", label: "ID" },
  { key: "title", label: "Title" },
  { key: "status", label: "Status", badge: true },
  { key: "priority", label: "Priority", badge: true },
];
const FIELDS = [
  { name: "title", label: "Title" },
  { name: "detail", label: "Detail", type: "textarea" },
  { name: "priority", label: "Priority", type: "select", options: ["normal", "low", "urgent"] },
  { name: "needsSecurity", label: "Needs security review", type: "checkbox" },
];
const st = { token: null, user: null, page: 1, lastBody: null, lastKey: null, open: null };
const trace = [];

async function api(method, path, body, headers = {}) {
  const res = await fetch(path, {
    method,
    headers: { "content-type": "application/json", ...(st.token ? { authorization: `Bearer ${st.token}` } : {}), ...headers },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json();
  trace.unshift(`${method} ${path} -> ${res.status}${data.error ? "  " + data.error : ""}`);
  $("#trace").textContent = trace.slice(0, 8).join("\n");
  return { status: res.status, data, headers: res.headers };
}

const toast = (m, tone) => $("#toast").show(m, tone);
const table = $("#table");
table.columns = COLS;
const form = $("#form");
form.fields = FIELDS;

async function load() {
  const q = new URLSearchParams({ page: st.page, size: 5 });
  if ($("#statusFilter").value) q.set("status", $("#statusFilter").value);
  if ($("#search").value) q.set("q", $("#search").value);
  const { data } = await api("GET", `/api/requests?${q}`);
  table.rows = data.items;
  table.page = { page: data.page, size: data.size, total: data.total };
}

async function showDetail(id) {
  const { data } = await api("GET", `/api/requests/${id}`);
  st.open = id;
  const next = { new: ["in_review", "rejected"], in_review: ["approved", "rejected"], approved: ["done"] }[data.status] || [];
  $("#detail").innerHTML = `<b>${data.id}</b> ${data.title}<br><span class="hint">${data.detail || ""} · requested by ${data.requester}${data.needsSecurity ? " · security review required" : ""}</span>
    <div class="acts">${next.map((s) => `<button class="alt" data-to="${s}">Move to ${s.replace("_", " ")}</button>`).join("") || "<i>Closed.</i>"}</div>
    <ul>${data.history.map((h) => `<li>${new Date(h.at).toISOString().slice(0, 10)}: ${h.event} by ${h.by}</li>`).join("")}</ul>`;
}

$("#detail").addEventListener("click", async (e) => {
  const to = e.target.dataset.to;
  if (!to) return;
  const r = await api("PATCH", `/api/requests/${st.open}`, { status: to });
  if (r.status === 200) toast(`Moved to ${to.replace("_", " ")}`);
  else toast(`${r.status}: ${r.data.error}`, "err");
  await showDetail(st.open);
  await load();
});

table.addEventListener("row-select", (e) => showDetail(e.detail));
table.addEventListener("page-change", (e) => { st.page = e.detail; load(); });
$("#statusFilter").addEventListener("change", () => { st.page = 1; load(); });
$("#search").addEventListener("input", () => { st.page = 1; load(); });

async function submit(body, key) {
  const r = await api("POST", "/api/requests", body, { "idempotency-key": key });
  if (r.status === 422) {
    form.errors = r.data.fields;
    return toast("Not saved: fix the highlighted fields", "err");
  }
  form.errors = [];
  const replay = r.headers.get("idempotent-replay") === "true";
  toast(replay ? `Retry recognised: ${r.data.id} already exists, nothing duplicated` : `Created ${r.data.id}`);
  st.page = 1;
  await load();
}

form.addEventListener("kit-submit", (e) => {
  st.lastBody = e.detail;
  st.lastKey = crypto.randomUUID();
  submit(st.lastBody, st.lastKey);
});
$("#dupe").addEventListener("click", () => {
  if (!st.lastBody) return toast("Submit a request first", "err");
  submit(st.lastBody, st.lastKey);
});

async function signIn(id) {
  const { data } = await api("POST", "/api/token", { user: id });
  st.token = data.token;
  st.user = id;
  $("#me").textContent = `Signed in as ${data.user.name}, role ${data.user.role}.`;
  document.querySelectorAll("#users button").forEach((b) => b.classList.toggle("on", b.dataset.u === id));
  $("#desk").hidden = $("#newReq").hidden = false;
  $("#detail").innerHTML = "";
  st.page = 1;
  await load();
}

(async () => {
  const { data } = await api("GET", "/api/contract");
  $("#contract").textContent = Object.entries(data.contract).map(([k, v]) => `${k}\n    ${v}`).join("\n");
  for (const s of data.statuses) $("#statusFilter").insertAdjacentHTML("beforeend", `<option>${s}</option>`);
  $("#users").innerHTML = Object.entries(data.users).map(([id, u]) => `<button class="alt" data-u="${id}">${u.name}</button>`).join("");
  $("#users").addEventListener("click", (e) => e.target.dataset.u && signIn(e.target.dataset.u));
})();
