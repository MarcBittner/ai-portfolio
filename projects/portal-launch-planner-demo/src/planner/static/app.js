const $ = (s) => document.querySelector(s);
const el = (tag, text, cls) => {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
};
let data, order, shared = new Set(), seq = 0;

const team = () => ({ order, engineers: +$("#eng").value, reserve: +$("#res").value });

async function post(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error(`The planner answered ${r.status}. Press Reset to start again.`);
  return r.json();
}

function drawCaps() {
  $("#caps").replaceChildren(...Object.entries(data.caps).map(([id, c]) => {
    const row = el("div", undefined, "cap"), label = el("div", c.name), seg = el("div", undefined, "seg");
    label.append(el("small", `one-off ${c.oneoff} wk each · shared ${c.shared} wk once, then ${c.setup}`));
    for (const [text, value] of [["One-off", false], ["Shared", true]]) {
      const b = el("button", text);
      b.dataset.cap = id;
      b.setAttribute("aria-pressed", shared.has(id) === value);
      b.setAttribute("aria-label", `${c.name}: ${text}`);
      b.onclick = () => { value ? shared.add(id) : shared.delete(id); drawCaps(); run(); };
      seg.append(b);
    }
    row.append(label, seg);
    return row;
  }));
}

function move(i, by) {
  [order[i], order[i + by]] = [order[i + by], order[i]];
  run();
}

function draw(res) {
  $("#eng-v").textContent = $("#eng").value;
  $("#res-v").textContent = `${$("#res").value}%`;
  $("#summary").textContent = `${res.on_time} of ${res.rows.length} on time · ${res.weeks_late} weeks late in total · last launch week ${res.done} · one-off upkeep then takes ${res.upkeep_share}% of the team's build time`;
  $("#rows").replaceChildren(...res.rows.map((r, i) => {
    const li = el("li"), info = el("div"), head = el("strong", r.name), nav = el("div", undefined, "move");
    info.append(head, el("small", `Promised week ${r.due} · launches week ${r.launch}`),
      el("span", r.late ? `${r.late} weeks late` : "On time", r.late ? "late" : "ok"),
      el("small", `${r.work} engineer-weeks${r.builds.length ? ` · builds shared: ${r.builds.join(", ")}` : ""}`));
    for (const [sign, by, word] of [["↑", -1, "earlier"], ["↓", 1, "later"]]) {
      const b = el("button", sign);
      b.setAttribute("aria-label", `Build ${r.name} ${word}`);
      b.disabled = i + by < 0 || i + by >= res.rows.length;
      b.onclick = () => move(i, by);
      nav.append(b);
    }
    li.append(info, nav);
    return li;
  }));
  const names = (keep) => Object.entries(data.caps).filter(([id]) => shared.has(id) === keep).map(([, c]) => c.name).join(", ") || "none";
  const late = res.rows.filter((r) => r.late).map((r) => `${r.name} by ${r.late} weeks`).join(", ") || "none";
  $("#note").textContent = `Team: ${$("#eng").value} engineers, ${$("#res").value}% kept for production
Build once for all: ${names(true)}
Build per partner: ${names(false)}
Order: ${res.rows.map((r) => `${r.name} (week ${r.launch})`).join(", ")}
Late: ${late}
Upkeep after the last launch: ${res.upkeep} engineer-weeks a week`;
  $("#copy").textContent = "Copy note";
}

async function run() {
  const mine = ++seq;
  try {
    const res = await post("/api/plan", { ...team(), shared: [...shared] });
    if (mine !== seq) return;
    $("#error").textContent = "";
    draw(res);
  } catch (e) {
    $("#error").textContent = e.message;
  }
}

function reset() {
  order = Object.keys(data.partners);
  shared = new Set();
  $("#eng").value = 5;
  $("#res").value = 30;
  drawCaps();
  run();
}

const steps = [
  ["#team", "Set the team. Time kept for production is not available for new portals."],
  ["#parts", "Choose for each part: a quick copy per partner, or one shared build."],
  ["#results", "Each partner shows its launch week against the promise. The arrows change who goes first."],
  ["#best", "This tries every mix and keeps the one with most launches on time, then least lateness and upkeep."],
  ["#decision", "The choice in a few lines, ready to send to Sales and Product."],
];
let at = 0;
function coach(i) {
  document.querySelector(".spot")?.classList.remove("spot");
  at = i;
  const open = i >= 0 && i < steps.length;
  $("#coach").hidden = !open;
  document.body.classList.toggle("touring", open);
  if (!open) return;
  const target = $(steps[i][0]);
  target.classList.add("spot");
  target.scrollIntoView({ block: "start", behavior: "smooth" });
  $("#coach-text").textContent = `${i + 1} of ${steps.length}. ${steps[i][1]}`;
  $("#coach-next").textContent = i === steps.length - 1 ? "Done" : "Next";
}

$("#tour").onclick = () => coach(0);
$("#coach-next").onclick = () => coach(at + 1);
$("#coach-close").onclick = () => coach(-1);
$("#eng").oninput = run;
$("#res").oninput = run;
$("#reset").onclick = reset;
$("#best").onclick = async () => {
  const mine = ++seq;
  $("#best").disabled = true;
  try {
    const res = await post("/api/best", team());
    if (mine === seq) {
      shared = new Set(res.shared);
      drawCaps();
      $("#error").textContent = "";
      draw(res);
    }
  } catch (e) {
    $("#error").textContent = e.message;
  }
  $("#best").disabled = false;
};
$("#copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText($("#note").textContent);
    $("#copy").textContent = "Copied";
  } catch {
    getSelection().selectAllChildren($("#note"));
    $("#copy").textContent = "Selected: copy it by hand";
  }
};

fetch("/api/data").then((r) => r.json()).then((d) => { data = d; reset(); });
