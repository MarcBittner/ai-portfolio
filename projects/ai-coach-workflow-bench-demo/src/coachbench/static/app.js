const $ = (id) => document.getElementById(id);
let teams = {};

const steps = () => $("steps").value.split("\n").map((s) => s.trim()).filter(Boolean);
const goal = () => teams[$("team").value].goal;

function item(cls, head, ...rest) {
  const li = document.createElement("li");
  li.className = cls;
  const b = document.createElement("strong");
  b.textContent = head;
  li.append(b);
  for (const text of rest.filter(Boolean)) {
    const s = document.createElement("small");
    s.textContent = text;
    li.append(s);
  }
  return li;
}

async function post(path, body) {
  $("error").hidden = true;
  const r = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) })
    .catch(() => null);
  if (r && r.ok) return r.json();
  $("error").textContent = r && r.status === 422
    ? "Give between 1 and 20 steps of up to 200 characters each, or a prompt that is not empty."
    : "The server did not answer. Try again.";
  $("error").hidden = false;
  throw new Error("request failed");
}

const work = () => ({ tool: $("tool").value, goal: goal(), steps: steps() });

async function doMap() {
  const d = await post("/api/map", { steps: steps() });
  $("map-out").replaceChildren(...d.rows.map((r) => item(r.kind, r.step, r.label, r.why,
    r.sensitive.length && "Sensitive: " + r.sensitive.join(", "))));
  const c = d.counts;
  $("map-sum").textContent = `${c.agent} for an agent, ${c.draft} drafted then checked, ${c.approve} waiting for a yes, ${c.person} kept by a person`;
}

async function doSetup() {
  const d = await post("/api/setup", work());
  $("setup-where").textContent = `${d.tool}: paste into ${d.where}, then ${d.files}.`;
  $("instructions").textContent = d.instructions;
  $("setup-checks").replaceChildren(...d.checks.map((c) => item("draft", c)));
  $("setup-out").hidden = false;
}

async function doCheck() {
  const d = await post("/api/check", { prompt: $("prompt").value });
  $("score").textContent = `${d.score} of ${d.of} parts present` + (d.blanks ? `, ${d.blanks} blanks still to fill` : "");
  $("warn").textContent = "Take this out before sending it to any tool: " + d.sensitive.join(", ");
  $("warn").hidden = !d.sensitive.length;
  $("parts").replaceChildren(...d.parts.map((p) => item(p.found ? "found" : "missing", `${p.part}: ${p.found ? "there" : "missing"}`, !p.found && p.tip)));
  $("rewrite").textContent = d.rewrite;
  $("check-out").hidden = false;
}

async function doPlan() {
  const d = await post("/api/session", work());
  $("plan-sum").textContent = d.blocks.length ? `${d.minutes} minutes, live, on the team's own task` : "Add a step first.";
  $("plan-out").replaceChildren(...d.blocks.map((b) => item("draft", `${b.at}-${b.at + b.minutes} min: ${b.title}`, b.text)));
}

function show(tab) {
  for (const s of document.querySelectorAll("main section")) s.hidden = s.id !== tab;
  for (const b of document.querySelectorAll("nav button")) b.toggleAttribute("aria-current", b.dataset.tab === tab);
  $("work-bar").hidden = tab === "check";
}

function clearResults() {
  for (const id of ["map-out", "map-sum", "plan-out", "plan-sum"]) $(id).replaceChildren();
  $("setup-out").hidden = true;
}

const TOUR = [
  ["map", "do-map", doMap, "A team's weekly task, step by step. The map shows what an agent can run, what a person checks and what stays with a person."],
  ["setup", "instructions", doSetup, "The same map becomes assistant instructions for the chosen tool, with tests to run before relying on it."],
  ["check", "parts", doCheck, "A learner's first prompt is often four words. See what is missing and get a fuller one to fill in."],
  ["plan", "plan-out", doPlan, "An hour of hands-on session built around the team's own steps. Change the team or edit the steps and run it again."],
];
let at = -1;

async function tour(i) {
  document.querySelector(".lit")?.classList.remove("lit");
  at = i;
  $("tour").hidden = i < 0 || i >= TOUR.length;
  if ($("tour").hidden) return;
  const [tab, target, run, text] = TOUR[i];
  show(tab);
  $("tour-text").textContent = `${i + 1} of ${TOUR.length}. ${text}`;
  $("tour-next").textContent = i === TOUR.length - 1 ? "Done" : "Next";
  await run();
  $(target).classList.add("lit");
  $(target).scrollIntoView({ block: "start", behavior: "smooth" });
}

async function init() {
  const d = await (await fetch("/api/start")).json();
  teams = d.teams;
  $("team").replaceChildren(...Object.entries(teams).map(([k, t]) => new Option(t.name, k)));
  $("tool").replaceChildren(...Object.entries(d.tools).map(([k, name]) => new Option(name, k)));
  const load = () => { $("steps").value = teams[$("team").value].steps.join("\n"); clearResults(); };
  $("team").onchange = load;
  $("tool").onchange = clearResults;
  $("steps").oninput = clearResults;
  load();
  for (const b of document.querySelectorAll("nav button")) b.onclick = () => show(b.dataset.tab);
  for (const b of document.querySelectorAll("[data-copy]")) {
    b.onclick = () => navigator.clipboard.writeText($(b.dataset.copy).textContent).then(() => { b.textContent = "Copied"; });
  }
  $("do-map").onclick = doMap;
  $("do-setup").onclick = doSetup;
  $("do-check").onclick = doCheck;
  $("do-plan").onclick = doPlan;
  $("tour-start").onclick = () => tour(0);
  $("tour-next").onclick = () => tour(at + 1);
  $("tour-end").onclick = () => tour(-1);
}

init();
