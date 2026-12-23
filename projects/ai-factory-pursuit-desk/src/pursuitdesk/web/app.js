const $ = (s) => document.querySelector(s);
const esc = (v) => String(v).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const money = (m) => "$" + Math.round(m).toLocaleString("en-US") + "M";
let state, selected;

async function call(path, body) {
  const r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const d = await r.json();
  if (!r.ok) throw new Error(typeof d.detail === "string" ? d.detail : "Check the values and try again");
  return d;
}

function render() {
  const f = state.forecast;
  $("#totals").innerHTML = [
    ["Commit the seller called", money(f.called_commit_musd)],
    ["Commit the evidence supports", money(f.supported_commit_musd)],
    ["Weighted pipeline", money(f.weighted_musd)],
    ["Accounts called too high", `${f.overcalled} of ${f.accounts}`],
  ].map(([k, v]) => `<div>${k}<b>${v}</b></div>`).join("");

  $("#accounts").innerHTML = "<tr><th>Account</th><th>Seller call</th><th>Evidence supports</th><th>Power on site</th><th>Live in</th><th>Deal</th><th>Close</th></tr>" +
    state.accounts.map((a) => `<tr class="${a.id === selected ? "selected" : ""}">
      <td><button class="link" data-id="${a.id}">${esc(a.name)}</button><div class="muted">${esc(a.segment)}</div></td>
      <td>${a.call}</td><td><span class="tag ${a.overcalled ? "bad" : ""}">${a.supported}</span></td>
      <td>${a.site.mw} MW</td><td>${a.sizing.factory_months} mo</td><td>${money(a.deal.value_musd)}</td><td>${a.close}</td></tr>`).join("");

  const p = state.plan;
  $("#assumptions").textContent = `Planning figures, invented: ${p.module_it_mw} MW of compute per module at PUE ${p.pue}, $${p.module_price_musd}M per module, $${p.gpu_hour_usd.toFixed(2)} per GPU hour at ${p.utilisation * 100}% use, ${p.factory_months} months in the factory, ${p.campus_months} months for a campus build.`;

  const a = state.accounts.find((x) => x.id === selected);
  $("#detail").hidden = !a;
  if (!a) return;
  const s = a.sizing;
  $("#name").textContent = a.name;
  $("#power").textContent = `${a.site.name}: ${a.site.mw} MW at $${a.site.usd_mwh} per MWh. ${a.site.power}. Room for ${s.fits} modules.`;
  const longest = Math.max(s.campus_months, s.factory_months);
  $("#speed").innerHTML = `
    <div>Factory-built modules: first compute in <b>${s.factory_months} months</b></div><div class="bar" style="width:${(100 * s.factory_months) / longest}%"></div>
    <div>Conventional campus: <b>${s.campus_months} months</b></div><div class="bar campus" style="width:${(100 * s.campus_months) / longest}%"></div>
    <p>Starting <b>${s.months_saved} months earlier</b> is worth about <b>${money(s.earlier_margin_musd)}</b> of margin to the buyer. ${s.gpus.toLocaleString("en-US")} GPUs on ${s.mw_used} MW; payback in ${s.payback_months ?? "never"} months.</p>`;

  $("#terms").modules.value = a.modules;
  $("#terms").discount.value = a.discount;
  $("#deal").innerHTML = `<p>List ${money(a.deal.list_musd)}, contract value <b>${money(a.deal.value_musd)}</b>.</p>
    <p>Discount approval: <b>${a.deal.approver}</b></p>` + (a.deal.blocker ? `<p class="bad-text"><b>Cannot quote:</b> ${esc(a.deal.blocker)}</p>` : "");

  $("#verdict").innerHTML = a.overcalled
    ? `<span class="bad-text">Called <b>${a.call}</b>, but the evidence only supports <b>${a.supported}</b>.</span>`
    : `Called <b>${a.call}</b>. Evidence supports <b>${a.supported}</b>.`;
  $("#meddpicc").innerHTML = "<tr><th>Element</th><th>State</th><th>Evidence</th></tr>" + Object.entries(state.elements).map(([k, label]) => {
    const e = a.meddpicc[k];
    return `<tr><td>${label}</td><td><span class="tag ${e.status}">${e.status}</span></td><td>${esc(e.note) || "<span class='muted'>none</span>"}</td></tr>`;
  }).join("");
  const open = Object.entries(state.elements).filter(([k]) => a.meddpicc[k].status !== "confirmed");
  $("#evidence").hidden = !open.length;
  $("#evidence").element.innerHTML = a.next_steps.filter((x) => x.element).map((x) => `<option value="${x.element}">${state.elements[x.element]}</option>`).join("");
  $("#steps").innerHTML = a.next_steps.map((x) => `<li><b>${x.owner}</b>: ${x.action}</li>`).join("") || "<li>Nothing open. Get the signature.</li>";
}

function select(id) {
  selected = id;
  $("#brief").innerHTML = "";
  $("#error").textContent = "";
  render();
}

$("#accounts").addEventListener("click", (e) => {
  const id = e.target.dataset.id;
  if (!id) return;
  select(id);
  $("#name").scrollIntoView({ behavior: "smooth" });
});

function onSubmit(form, path, body) {
  $(form).addEventListener("submit", async (e) => {
    e.preventDefault();
    $("#error").textContent = "";
    try {
      state = await call(`/api/accounts/${selected}/${path}`, body(e.target));
      $("#brief").innerHTML = "";
      e.target.reset();
      render();
    } catch (err) {
      $("#error").textContent = err.message;
    }
  });
}
onSubmit("#terms", "terms", (f) => ({ modules: Number(f.modules.value), discount: Number(f.discount.value) }));
onSubmit("#evidence", "evidence", (f) => ({ element: f.element.value, note: f.note.value }));

$("#briefform").addEventListener("submit", async (e) => {
  e.preventDefault();
  const id = selected;
  $("#brief").textContent = "Drafting...";
  try {
    const d = await call(`/api/accounts/${id}/brief`, { persona: e.target.persona.value });
    if (id === selected) $("#brief").innerHTML = `<pre>${esc(d.text)}</pre><p class="muted">Written by: ${esc(d.source)}. Check: ${esc(d.checked)}.</p>`;
  } catch (err) {
    $("#brief").textContent = err.message;
  }
});

$("#reset").addEventListener("click", async () => {
  state = await call("/api/reset", {});
  select(undefined);
});

call("/api/territory").then((d) => {
  state = d;
  render();
});
