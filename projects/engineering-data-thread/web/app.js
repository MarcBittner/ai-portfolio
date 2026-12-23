const $ = id => document.getElementById(id);
const LEVELS = ["public", "controlled", "restricted"];
const STATES = { verified: "Verified", stale: "Stale evidence", failed: "Fails", "no-evidence": "No evidence", withheld: "Withheld" };
let items = [], selected = "";

function el(tag, props = {}, ...kids) {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids);
  return e;
}
const td = (...kids) => el("td", {}, ...kids);
const chip = (cls, text) => el("span", { className: "chip " + cls }, text);

async function call(path, body) {
  const url = path + "?role=" + $("role").value;
  const res = await fetch(url, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  const data = await res.json().catch(() => ({ error: "the server did not answer, try again" }));
  if (!res.ok) throw new Error(data.error);
  return data;
}

function act(fn) {
  return async e => {
    e && e.preventDefault();
    $("msg").textContent = "";
    try { await fn(e); } catch (err) { $("msg").textContent = err.message; }
  };
}

async function refresh() {
  items = (await call("/api/thread")).items;
  const reqs = items.filter(i => i.kind === "requirement");
  const n = s => reqs.filter(r => r.status && r.status.state === s).length;
  $("summary").textContent = `${n("verified")} verified, ${n("stale")} stale, ${n("failed")} failing, ${n("no-evidence")} without evidence`;
  $("reqs").replaceChildren(...reqs.map(r => {
    if (r.hidden) return el("tr", {}, td(r.key + " (restricted item)"), td(), td(chip("withheld", "Withheld")), td("Above your level."));
    const name = el("button", { className: "link", onclick: act(() => trace(r.key)) }, r.key + " " + r.title);
    return el("tr", {}, td(name), td(`${r.op} ${r.latest.value} ${r.unit}`), td(chip(r.status.state, STATES[r.status.state])), td(r.status.why));
  }));
  $("items").replaceChildren(...items.map(i => i.hidden
    ? el("tr", {}, td(i.key + " (restricted item)"), td(), td(), td(), td(LEVELS[i.level]))
    : el("tr", {}, td(`${i.key} ${i.title}`), td(i.owner), td(`v${i.latest.n}: ${i.latest.value} ${i.unit}`), td(i.latest.inputs.join(", ")), td(LEVELS[i.level]))));
  const pick = $("item").value;
  const open = items.filter(i => !i.hidden);
  $("item").replaceChildren(...open.map(i => el("option", { value: i.key }, `${i.key} ${i.title}`)));
  if (open.some(i => i.key === pick)) $("item").value = pick;
  else if (open.some(i => i.key === "MOD-1")) $("item").value = "MOD-1";
  unit();
  if (selected && open.some(i => i.key === selected)) await trace(selected);
  else { selected = ""; $("threadtitle").textContent = "Thread"; $("thread").replaceChildren(el("p", {}, "Select a requirement to trace where its evidence came from.")); }
  await audit();
}

function unit() {
  const i = items.find(x => x.key === $("item").value);
  $("unit").textContent = i ? i.unit : "";
}

async function trace(key) {
  selected = key;
  const d = await call("/api/items/" + key);
  $("threadtitle").textContent = `Thread behind ${key}`;
  $("thread").replaceChildren(...d.chain.map(n => n.hidden
    ? el("div", { className: "node" }, "Restricted item")
    : el("div", { className: "node" + (n.current ? "" : " old") },
        el("strong", {}, `${n.ref} ${n.title}: ${n.value} ${n.unit}`), n.current ? "" : " (replaced by a newer version)",
        el("div", {}, `${n.owner}. File stays at ${n.uri}`),
        el("div", {}, n.inputs.length ? "Built on " + n.inputs.join(", ") : "No inputs"),
        el("code", {}, "sha256 " + n.hash))));
}

async function audit() {
  const d = await call("/api/audit");
  $("intact").textContent = d.intact ? `Chain intact: ${d.total} entries and every version hash match.` : "Tampering found in the record.";
  $("audit").replaceChildren(...d.entries.map(e => el("tr", {}, td("#" + e.seq), td(e.actor), td(e.action), td(el("code", {}, e.hash.slice(0, 12))))));
}

$("role").onchange = act(async () => { $("verdict").replaceChildren(); await refresh(); });
$("reset").onclick = act(async () => { await call("/api/reset", {}); selected = ""; $("verdict").replaceChildren(); await refresh(); });
$("item").onchange = unit;
$("publish").onsubmit = act(async () => {
  await call(`/api/items/${$("item").value}/versions`, { value: Number($("value").value), note: $("note").value });
  $("value").value = $("note").value = "";
  $("verdict").replaceChildren();
  await refresh();
});
$("check").onsubmit = act(async () => {
  const v = await call("/api/agent/check", { claim: $("claim").value });
  const label = { supported: "Supported", stale: "Stale", unsupported: "Not supported", unknown: "Cannot confirm" }[v.verdict];
  $("verdict").replaceChildren(chip(v.verdict, label), " " + v.reason, el("div", {}, el("code", {}, v.cites.join(" | "))));
  await audit();
});
document.querySelectorAll("[data-c]").forEach(b => b.onclick = () => { $("claim").value = b.dataset.c; $("check").requestSubmit(); });
$("verify").onclick = act(audit);
act(refresh)();
