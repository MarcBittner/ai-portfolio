const $ = (s) => document.querySelector(s);
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
const form = $("#limits");
let timer, seq = 0, setup;
const money = (n) => `$${n.toLocaleString("en-US")}`;
const num = (n) => n.toLocaleString("en-US");

const post = async (url, body) => {
  const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await r.json();
  if (!r.ok) throw new Error(data.detail.map((d) => `${d.loc.slice(1).join(" ")}: ${d.msg}`).join("; "));
  return data;
};

const numbers = (root) => Object.fromEntries([...root.querySelectorAll("input[type=number]")].filter((i) => i.value !== "").map((i) => [i.name, Number(i.value)]));
const scenario = () => ({
  ...numbers(form),
  systems: Object.fromEntries([...document.querySelectorAll("#figures fieldset")].map((f) => [f.dataset.id, numbers(f)])),
  work: [...document.querySelectorAll("#work input:checked")].map((i) => i.value),
});

function draw(p) {
  const top = Math.max(...p.systems.map((s) => s.lost_now), 1);
  $("#ranked").replaceChildren(...p.systems.map((s) => {
    const li = el("li"), bar = el("div", undefined, "bar");
    const now = el("i", undefined, "now"), after = el("i", undefined, "after");
    now.style.width = `${(s.lost_now / top) * 100}%`;
    after.style.width = `${(s.lost_after / top) * 100}%`;
    bar.append(now, after);
    li.append(el("div", `${s.name}: ${num(s.lost_now)}${s.lost_after < s.lost_now ? ` → ${num(s.lost_after)}` : ""}`), bar);
    return li;
  }));
  const v = $("#verdict");
  v.className = p.problems.length ? "bad" : "good";
  v.replaceChildren(el("strong", p.problems.length ? "This plan cannot be done" : !p.chosen.length ? "No work chosen yet" : `Plan: ${p.chosen.length} ${p.chosen.length === 1 ? "piece" : "pieces"} of work, ${money(p.cost)}`));
  if (p.problems.length) v.append(...p.problems.map((t) => el("div", t)));
  else v.append(el("div", `Lost hours a quarter: ${num(p.lost_now)} → ${num(p.lost_after)}`), el("div", `Time returned: ${money(p.value_a_year)} a year, ${money(p.value_2027)} of it in 2027`));
  $("#quarters").replaceChildren(...(p.schedule.length ? [1, 2, 3, 4] : []).map((q) => {
    const li = el("li", undefined);
    li.append(el("strong", `Q${q} 2027`));
    for (const s of p.schedule) if (s.from <= q && q <= s.to) li.append(el("div", `${s.label}${s.to === q ? " (done)" : ""}`));
    return li;
  }));
  $("#note").textContent = p.note;
}

async function update(url = "/api/plan") {
  const mine = ++seq;
  try {
    const p = await post(url, scenario());
    if (mine !== seq) return;
    $("#error").textContent = "";
    if (url === "/api/best") for (const i of document.querySelectorAll("#work input")) i.checked = p.chosen.includes(i.value);
    draw(p);
  } catch (e) {
    if (mine === seq) $("#error").textContent = e.message;
  }
}

async function cover() {
  const shifts = Object.fromEntries([...document.querySelectorAll("#shifts fieldset")].map((f) => [f.dataset.id, numbers(f)]));
  try {
    const c = await post("/api/cover", { shifts });
    $("#hours").replaceChildren(...c.on.map((n, h) => el("span", String(h), n === 0 ? "none" : n === 1 ? "one" : "more")));
    $("#gap").textContent = c.uncovered ? `${c.uncovered} of 24 hours have nobody on shift; the longest stretch is ${c.longest_gap} h. An incident then waits, or wakes someone.` : "Every hour has a site on shift.";
  } catch (e) {
    $("#gap").textContent = e.message;
  }
}

const fields = (id, title, rows) => {
  const set = el("fieldset"), grid = el("div", undefined, "grid small");
  set.dataset.id = id;
  grid.append(...rows.map(([name, text, value, max]) => {
    const label = el("label", text), input = el("input");
    Object.assign(input, { type: "number", inputMode: "decimal", min: 0, max, name, value });
    label.append(input);
    return label;
  }));
  set.append(el("legend", title), grid);
  return set;
};

$("#find").addEventListener("click", () => update("/api/best"));
$("#copy").addEventListener("click", async (e) => {
  try { await navigator.clipboard.writeText($("#note").textContent); e.target.textContent = "Copied"; }
  catch { getSelection().selectAllChildren($("#note")); e.target.textContent = "Selected: copy it"; }
  setTimeout(() => { e.target.textContent = "Copy note"; }, 2000);
});

const STEPS = [
  ["#s-systems", "Each system, ranked by the hours people lose to it. Open the figures to put in your own incident and change records."],
  ["#s-limits", "Say what you have for 2027: money, teams, and what a lost hour costs."],
  ["#s-work", "Press Build the best plan, or tick work yourself. You see the quarters, the cost and what comes back."],
  ["#s-cover", "Move a site's shift and see which hours are left with nobody."],
  ["#s-note", "A short note for the people who decide, ready to copy."],
];
let step = -1;
function tour(n) {
  document.querySelectorAll(".lit").forEach((e) => e.classList.remove("lit"));
  step = n;
  const on = n >= 0 && n < STEPS.length;
  $("#tour").hidden = !on;
  document.body.classList.toggle("touring", on);
  if (!on) return;
  const target = $(STEPS[n][0]);
  target.classList.add("lit");
  target.scrollIntoView({ block: "start" });
  $("#tour-text").textContent = `${n + 1} of ${STEPS.length}. ${STEPS[n][1]}`;
  $("#tour-next").textContent = n === STEPS.length - 1 ? "Finish" : "Next";
}
$("#tour-start").addEventListener("click", () => tour(0));
$("#tour-next").addEventListener("click", () => tour(step + 1));
$("#tour-end").addEventListener("click", () => tour(-1));

(async () => {
  setup = await (await fetch("/api/setup")).json();
  for (const i of form.elements) i.value = setup.defaults[i.name];
  $("#figures").append(...setup.systems.map((s) => fields(s.id, s.name, [
    ["people", "People affected", s.people, 1000000], ["sev1", "Severe incidents", s.sev1, 10000], ["sev2", "Lesser incidents", s.sev2, 10000],
    ["failed", "Failed changes", s.failed, 10000], ["restore", "Hours to restore", s.restore, 720],
  ])));
  $("#work").append(...setup.work.map((w) => {
    const label = el("label", undefined, "fix"), box = el("input"), text = el("span", w.label);
    Object.assign(box, { type: "checkbox", value: w.id });
    text.append(el("div", `${w.system} · ${money(w.cost)} · ${w.quarters} ${w.quarters === 1 ? "quarter" : "quarters"}${w.needs.length ? ` · after: ${w.needs.join(", ")}` : ""}`, "fine"));
    label.append(box, text);
    return label;
  }));
  $("#shifts").append(...setup.sites.map((s) => fields(s.id, s.name, [["start", "Starts (UTC hour)", s.start, 23], ["hours", "Hours", s.hours, 24]])));
  document.addEventListener("input", (e) => {
    clearTimeout(timer);
    timer = setTimeout(() => (e.target.closest("#shifts") ? cover() : update()), 250);
  });
  await Promise.all([update(), cover()]);
})();
