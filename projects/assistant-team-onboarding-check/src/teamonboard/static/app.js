const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const fill = (id, items) => $(id).replaceChildren(...items);
let requests = [];
let shown = null;

const choice = () => ({ request: $("request").value, given: $("given").value });

async function call(path, body, method = "POST") {
  const options = { method };
  if (body) Object.assign(options, { body: JSON.stringify(body), headers: { "Content-Type": "application/json" } });
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error("The server did not answer. Press the button again.");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(typeof data.detail === "string" ? data.detail : "That did not work. Reload the page.");
  }
  return data;
}

async function attempt(work, box = "error") {
  $("error").hidden = true;
  $("record-note").hidden = true;
  try {
    await work();
  } catch (problem) {
    $(box).textContent = problem.message;
    $(box).hidden = false;
  }
}

function showText() {
  const found = requests.find((r) => r.id === $("request").value);
  $("text").textContent = found ? `“${found.text}”` : "";
}

function stale() {
  showText();
  if (!shown) return;
  $("stale").hidden = false;
  $("switch").disabled = true;
  $("why").textContent = "Press “Turn it into settings” first.";
}

function render(plan) {
  shown = choice();
  $("result").hidden = false;
  $("stale").hidden = true;
  $("team").textContent = plan.team;
  $("how").textContent = `Given as: ${plan.given}.`;
  $("standout").textContent = plan.standout;
  $("sentence").textContent = plan.sentence;
  fill("lines", plan.lines.map((line) => {
    const item = el("li", undefined, line.standout ? "standing" : "");
    const tone = line.held ? "held" : line.state === "off" ? "off" : "";
    const what = el("div", undefined, "what");
    what.append(el("b", line.name), el("span", line.reason));
    if (line.approvers.length) what.append(el("span", ` Needs a yes from ${line.approvers.join(" and ")}.`));
    item.append(el("div", line.label, `mark ${tone}`), what);
    return item;
  }));
  fill("questions", plan.questions.map((q) => el("li", `Ask the team: ${q}`)));
  fill("preview", (plan.preview.length ? plan.preview : ["Nothing changes."]).map((p) => el("li", p)));
  $("group-note").textContent = plan.group_note;
  $("switch").disabled = !plan.can_switch_on;
  $("why").textContent = plan.why_not;

  const page = plan.onboarding;
  const block = (title, items, empty) => {
    const list = el("ul");
    (items.length ? items : [empty]).forEach((i) => list.append(el("li", i)));
    return [el("h3", title), list];
  };
  fill("page", [
    el("p", `For ${page.team}.`),
    ...block("What you can do", page.can, "Nothing new yet."),
    ...block("What you cannot do yet, and why", page.cannot, "Nothing you asked for is held back."),
    ...block("Who to ask", page.ask, ""),
  ]);
}

function renderRecord(data) {
  $("record-box").hidden = data.record.length === 0;
  fill("record", data.record.map((entry) => {
    const item = el("li", undefined, entry.taken_back ? "back" : "");
    item.append(
      el("p", `Asked by ${entry.asked_by}, ${entry.at}.`),
      el("p", `Approval: ${entry.approved_by}`),
      el("p", `Rules: ${entry.rules}.`),
    );
    const list = el("ul", undefined, "changes");
    entry.changes.forEach((c) => list.append(el("li", c)));
    const file = el("details");
    file.append(el("summary", "As a YAML file"), el("pre", entry.yaml));
    item.append(list, file);
    if (entry.taken_back) {
      item.append(el("p", "Taken back.", "state"));
    } else {
      const button = el("button", "Take it back");
      button.type = "button";
      button.onclick = () => attempt(async () => {
        renderRecord(await call(`/api/take-back/${entry.number}`));
        if (shown) render(await call("/api/plan", choice()));
      }, "record-note");
      item.append(button);
    }
    return item;
  }));
}

const GIVEN_BY = { own_without: "own role, leaving out patient files", own: "own role", shared: "shared role" };
const ANSWER = { on: "switch on", privacy: "hold: privacy", security: "hold: security", owner: "hold: system owner", ask: "ask the team" };

function renderCount(c) {
  $("count-line").textContent =
    `${c.total} made-up requests run now: ${c.let_through} let through that should be held, ` +
    `${c.held_without_need} held without need, ${c.only_after_adding_up} of ${c.rightly_held} rightly held ` +
    "showed only by adding up every person's rights.";
  fill("cases", c.cases.map((row) => {
    const tr = el("tr");
    [row.id, row.team, row.setting, GIVEN_BY[row.given], ANSWER[row.expect], ANSWER[row.got], row.hidden ? "yes" : ""]
      .forEach((value) => tr.append(el("td", String(value))));
    return tr;
  }));
}

const TOUR = [
  "Step 1 of 4. The surgery team is chosen. Press “Turn it into settings” and read the marked line.",
  "Step 2 of 4. Under “How the setting is given”, choose the shared role and press the button again.",
  "Step 3 of 4. Choose the first option again, press the button, then press “Switch it on”.",
  "Step 4 of 4. In the record, press “Take it back”. The settings are as before.",
];
let step = 0;

function tour(next) {
  step = next;
  $("tour").hidden = step >= TOUR.length;
  if ($("tour").hidden) return;
  $("tour-text").textContent = TOUR[step];
  $("tour-next").textContent = step === TOUR.length - 1 ? "Close tour" : "Next";
}

$("tour-next").onclick = () => tour(step + 1);
$("request").onchange = stale;
$("given").onchange = stale;
$("go").onclick = () => attempt(async () => {
  render(await call("/api/plan", choice()));
  $("result").scrollIntoView({ behavior: "smooth", block: "start" });
});
$("switch").onclick = () => attempt(async () => {
  $("switch").disabled = true;
  renderRecord(await call("/api/switch-on", shown));
  $("why").textContent = "Switched on in your copy of the settings. See the record below.";
  $("record-box").scrollIntoView({ behavior: "smooth", block: "nearest" });
});
async function restart() {
  renderRecord(await call("/api/reset"));
  shown = null;
  $("result").hidden = true;
  $("onboarding").open = false;
  $("request").selectedIndex = 0;
  $("given").selectedIndex = 0;
  tour(TOUR.length);
  showText();
  window.scrollTo(0, 0);
}

$("reset").onclick = () => attempt(restart);
$("tour-start").onclick = () => attempt(async () => {
  await restart();
  tour(0);
});

attempt(async () => {
  const start = await call("/api/start", undefined, "GET");
  requests = start.requests;
  fill("request", requests.map((r) => new Option(`${r.team} (${r.size} people)`, r.id)));
  fill("given", start.given.map((g) => new Option(g.name, g.id)));
  showText();
  renderRecord(await call("/api/record", undefined, "GET"));
  renderCount(await call("/api/count", undefined, "GET"));
});
