const state = { choices: {}, met: [] };
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const money = (n) => "$" + n.toLocaleString("en-US");
const visitor = Math.random().toString(36).slice(2);
let view;
const many = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

async function post(path) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "content-type": "application/json", "x-visitor-id": visitor },
    body: JSON.stringify(state),
  });
  if (!res.ok) throw new Error(res.status);
  return res.json();
}

async function refresh() {
  view = await post("/api/view");
  $("verdict").innerHTML = "";
  $("review").innerHTML = "";
  render();
}

function render() {
  const v = view, val = v.value;
  $("program").textContent = v.program;
  const card = (label, big, sub, bad) =>
    `<div class="card ${bad ? "bad" : "good"}"><small>${label}</small><strong>${big}</strong><span>${sub}</span></div>`;
  $("health").innerHTML =
    card("Forecast launch", `Week ${v.launch_week}`, v.weeks_late ? `${many(v.weeks_late, "week")} past the committed week ${v.committed_week}` : `Holds the committed week ${v.committed_week}`, v.weeks_late) +
    card("Launch confidence", `${v.confidence} / 100`, v.deductions.length ? `<details><summary>${many(v.deductions.length, "deduction")}</summary><ul>${v.deductions.map((d) => `<li>-${d.points}: ${esc(d.why)}</li>`).join("")}</ul></details>` : "Nothing deducted", v.confidence < 70) +
    card("First-year consumption", money(val.first_year_spend), val.spend_gap > 0 ? `${money(val.spend_gap)} below the committed plan` : "Matches the committed plan", val.spend_gap > 0) +
    card("Highest use the scope allows", `${val.use_cap_percent}%`, "Set by the trade-offs you accept", val.use_cap_percent < 90);

  $("blockers").innerHTML = v.blockers.map((b) => `
    <div class="card ${b.chosen ? "good" : "bad"}">
      <small>Raised week ${b.raised} · decides: ${esc(b.decider)}</small>
      <h3>${esc(b.title)}</h3>
      <span>${b.chosen ? "Decided" : `Undecided: adds ${b.delay} weeks`}</span>
      ${b.options.map((o) => `
        <button class="option ${b.chosen === o.id ? "picked" : ""}" data-b="${b.id}" data-o="${o.id}">${esc(o.label)}</button>
        <span class="note">${esc(o.tradeoff)}</span>`).join("")}
    </div>`).join("");

  const last = Math.max(...v.milestones.map((m) => m.end));
  const pct = (n) => (100 * n) / last;
  $("plan").innerHTML = `<tr><th>Milestone</th><th>Team and owner</th><th>Needs</th><th>Success measure</th><th>Status</th><th>Weeks</th></tr>` +
    v.milestones.map((m) => `<tr>
      <td>${esc(m.name)}${m.after.length ? `<br><span class="note">after ${m.after.map((a) => esc(v.milestones.find((x) => x.id === a).name)).join(", ")}</span>` : ""}</td>
      <td><b>${m.team}</b><br>${esc(m.owner)}</td><td>${esc(m.needs)}</td><td>${esc(m.measure)}</td>
      <td><span class="tag ${m.status.replace(" ", "-")}">${m.status}</span></td>
      <td class="barcell">${m.start + 1} to ${m.end}<div class="track"><i class="${m.critical ? "critical" : ""} ${m.done ? "done" : ""}" style="left:${pct(m.start)}%;width:${pct(m.end - m.start)}%"></i><em style="left:${pct(v.now_week)}%"></em></div></td>
    </tr>`).join("");

  $("gates").innerHTML = `<tr><th>Gate</th><th>Owner</th><th>Evidence</th><th>State</th></tr>` +
    v.gates.map((g) => `<tr><td><span class="note">${g.kind}</span>${esc(g.text)}</td><td>${esc(g.owner)}</td>
      <td>${esc(g.recorded ? "Recorded as met by you" : g.evidence)}</td>
      <td>${g.met ? '<span class="tag done">met</span>' : g.can_record ? `<button data-g="${g.id}">Record as met</button>` : '<span class="tag blocked">not met</span>'}</td></tr>`).join("");

  $("pilot").innerHTML = `<tr><th>Pilot week</th><th>Active users</th><th>Minutes per claim</th><th>Saved against ${val.baseline_minutes}</th></tr>` +
    val.pilot.map((w) => `<tr><td>${w.week}</td><td>${w.active} of ${w.users} (${w.percent}%)</td><td>${w.minutes}</td><td>${w.saved}</td></tr>`).join("");
  $("nextweek").hidden = !val.next_week_available;
  $("spend").textContent = `Target: ${val.target_minutes} minutes per claim. Consumption forecast: weekly use ramps over 8 weeks after launch, ${money(val.first_year_spend)} in year one against ${money(val.committed_spend)} at week ${v.committed_week} with full scope.`;
}

document.addEventListener("click", async (e) => {
  const t = e.target.closest("button");
  if (!t) return;
  if (t.dataset.o) {
    if (state.choices[t.dataset.b] === t.dataset.o) delete state.choices[t.dataset.b];
    else state.choices[t.dataset.b] = t.dataset.o;
    await refresh();
  } else if (t.dataset.g) {
    state.met.push(t.dataset.g);
    await refresh();
  } else if (t.id === "nextweek") {
    state.met.push("pilot-week");
    await refresh();
  } else if (t.id === "reset") {
    state.choices = {};
    state.met = [];
    await refresh();
  } else if (t.id === "go") {
    $("verdict").innerHTML = view.go
      ? '<div class="card good"><strong>Go</strong><span>Date holds, blockers are decided and every gate is met.</span></div>'
      : `<div class="card bad"><strong>No go</strong><ul>${view.go_reasons.map((r) => `<li>${esc(r)}</li>`).join("")}</ul></div>`;
  } else if (t.id === "draft") {
    t.disabled = true;
    $("review").textContent = "Drafting, this can take half a minute.";
    try {
      const r = await post("/api/review");
      $("review").innerHTML = `<div class="card"><pre>${esc(r.text)}</pre><small>Written by: ${esc(r.source)}</small><small>Check: ${esc(r.checked)}</small></div>`;
    } catch {
      $("review").textContent = "The review could not be drafted. Try again.";
    }
    t.disabled = false;
  }
});

refresh().catch(() => ($("program").textContent = "The plan could not be loaded. Reload the page."));
