"use strict";
const LABEL = { "as-is": "Moves as is", module: "Moves, with new setup code", only: "Only one cloud has it" };
const COUNT = { "as-is": "move as they are", module: "need new setup code for Google", only: "exist on one cloud only" };
const NAMES = { aws: "AWS", gcp: "Google Cloud" };
let state = null;
let open = "";
let touring = false;

const $ = (id) => document.getElementById(id);

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key === "on") node.addEventListener("click", value);
    else node[key] = value;
  }
  node.append(...children.filter((c) => c !== null && c !== ""));
  return node;
}

async function call(path, body) {
  const options = body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  };
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail);
  return data;
}

async function act(path, body) {
  try {
    state = await call(path, body);
    await draw();
  } catch (error) {
    $("roll-why").textContent = error.message;
  }
}

const choose = (part, option) => act("/api/choose", { part, option });
const rollout = () => act("/api/rollout", {});
const change = (kind) => act("/api/change", { kind });

function short(side) {
  const names = [...new Set(side.resources.map((a) => a.split(".")[0].replace(/^(aws|google)_/, "").replaceAll("_", " ")))];
  const all = names.concat(side.objects);
  if (!all.length) return "nothing";
  const more = all.length > 3 ? ` and ${all.length - 3} more` : "";
  return `${all.slice(0, 3).join(", ")}${more} · ${side.lines} lines`;
}

function diff(text) {
  const pre = el("pre");
  for (const line of text.split("\n")) {
    const kind = line.startsWith("+") ? "add" : line.startsWith("-") ? "del" : "";
    pre.append(el("span", { className: kind, textContent: line + "\n" }));
  }
  return pre;
}

function links(urls) {
  return urls.map((url, i) => el("a", { href: url, target: "_blank", rel: "noopener", textContent: ` source ${i + 1}` }));
}

function replacement(refusal) {
  const options = state.choices[refusal.part].options;
  return options.find((o) => o.id === refusal.replacement).label;
}

function choicesFor(part) {
  const choice = state.choices[part];
  if (!choice) return null;
  const box = el("fieldset", {}, el("legend", { textContent: "Your choice" }));
  for (const option of choice.options) {
    const input = el("input", { type: "radio", name: part, checked: state.choice[choice.var] === option.id });
    input.addEventListener("change", () => choose(part, option.id));
    box.append(el("label", { className: "choice" }, input, " " + option.label));
  }
  return box;
}

function rightsTable(cloud) {
  const rows = state.rights[cloud].map((r) => el("tr", {},
    el("td", { textContent: r.may.join(", ") }), el("td", { textContent: r.on })));
  return el("div", { className: "scroll" }, el("table", {},
    el("tr", {}, el("th", { textContent: `${NAMES[cloud]}: may` }), el("th", { textContent: "on" })), ...rows));
}

async function detail(part) {
  const data = await call(`/api/part/${part.id}`);
  const box = el("div", { className: "detail" }, el("p", { textContent: part.note }));
  if (part.differs) {
    box.append(el("p", { className: "differs" }, "Same job, different behavior. " + part.differs.text, ...links(part.differs.sources)));
  }
  if (part.id === "database" && state.choice.database === "cnpg") {
    box.append(el("p", { textContent: "Needs the CloudNativePG operator in the cluster. This demo does not install it." }));
  }
  const choices = choicesFor(part.id);
  if (choices) box.append(choices);
  if (part.id === "access") {
    box.append(el("p", { textContent: "The program's own rights in each plan. A star that would open everything is refused. " +
      "The six question marks stand for the random ending AWS puts on a secret's name." }), rightsTable("aws"), rightsTable("gcp"));
  }
  if (part.id === "secret" || part.id === "database") {
    box.append(el("p", { textContent: "No password or key is written in git or in either plan." }));
  }
  const columns = el("div", { className: "two" });
  for (const cloud of ["aws", "gcp"]) {
    const column = el("div", {}, el("h3", { textContent: NAMES[cloud] }));
    if (cloud === "gcp" && !state.plans.gcp.ok && part.sides.gcp.resources.length === 0 && part.verdict === "only") {
      column.append(el("p", { textContent: "No plan. OpenTofu stopped:" }), el("pre", { textContent: state.plans.gcp.error }));
    }
    const shown = data[cloud];
    if (shown.plan.length) {
      column.append(el("details", {}, el("summary", { textContent: `What OpenTofu printed (${shown.plan.length} to create)` }),
        el("pre", { textContent: shown.plan.join("\n\n") })));
    }
    for (const file of shown.files) {
      column.append(el("details", {}, el("summary", { textContent: file.path }), el("pre", { textContent: file.text })));
    }
    if (!shown.files.length) column.append(el("p", { textContent: "Nothing here." }));
    columns.append(column);
  }
  box.append(columns);
  return box;
}

async function drawParts() {
  const list = $("parts");
  const items = [];
  for (const part of state.parts) {
    const row = el("button", { type: "button", className: "row", on: () => { open = open === part.id ? "" : part.id; drawParts(); } },
      el("span", { className: "part" }, el("b", { textContent: part.name }), el("small", { textContent: part.meaning })));
    row.setAttribute("aria-expanded", String(open === part.id));
    for (const cloud of ["aws", "gcp"]) {
      const stopped = cloud === "gcp" && part.verdict === "only" && !state.plans.gcp.ok;
      row.append(el("span", { className: "side" }, el("span", { className: "cloud", textContent: NAMES[cloud] + ": " }),
        stopped ? "plan stopped" : short(part.sides[cloud])));
    }
    const chip = el("span", { className: `chip ${part.verdict}`, textContent: LABEL[part.verdict] });
    row.append(el("span", { className: "answer" }, chip,
      part.differs ? el("span", { className: "differs", textContent: "Behaves differently" }) : null));
    const item = el("li", {}, row);
    if (open === part.id) item.append(await detail(part));
    items.push(item);
  }
  list.replaceChildren(...items);
}

function drawRefusals() {
  $("refusals").replaceChildren(...state.refusals.map((r) => {
    const name = state.parts.find((p) => p.id === r.part).name;
    const box = el("div", { className: "refusal" }, el("p", {}, el("b", { textContent: `Refused: ${name}. ` }), r.reason,
      ...(r.source ? links([r.source]) : [])));
    if (!state.plans.gcp.ok && r.part !== "access") {
      box.append(el("p", { textContent: "The Google Cloud plan stopped. Other rows show your last choice it could plan." }),
        el("pre", { textContent: state.plans.gcp.error }));
    }
    box.append(el("button", { type: "button", textContent: `Use instead: ${replacement(r)}`, on: () => choose(r.part, r.replacement) }));
    return box;
  }));
}

function drawRollout() {
  const cluster = state.cluster;
  const refused = state.refusals.length > 0;
  $("roll").disabled = refused;
  $("roll-why").textContent = refused ? "Off while a part is refused. Choose its replacement first."
    : cluster.stale ? "You changed a choice since the last rollout. Roll it out again." : "";
  const commit = $("commit");
  commit.replaceChildren();
  const live = $("live");
  live.replaceChildren();
  if (cluster.commit) {
    commit.append(el("p", {}, "In git as commit ", el("code", { textContent: cluster.commit }), "."),
      el("details", {}, el("summary", { textContent: "See what the commit changed" }), diff(cluster.commit_diff)));
    const rows = cluster.objects.map((o) => el("tr", {}, el("td", { textContent: o.kind }), el("td", { textContent: o.name }),
      el("td", { textContent: o.summary })));
    live.append(el("details", {}, el("summary", { textContent: `Cluster record: ${cluster.objects.length} objects` }),
      el("div", { className: "scroll" }, el("table", {}, ...rows))));
  }
  const hand = $("hand");
  hand.replaceChildren(el("p", {}, el("b", { textContent: "Change it by hand" }),
    cluster.commit ? ", as someone with cluster access might:" : ". Roll it out first, then these work."));
  for (const [kind, label] of Object.entries(state.changes)) {
    hand.append(el("button", { type: "button", textContent: label, disabled: !cluster.commit, on: () => change(kind) }));
  }
  const drift = $("drift");
  drift.replaceChildren();
  if (cluster.drift) {
    const d = cluster.drift;
    drift.append(el("p", {}, el("b", { textContent: "Seen and put back. " }),
      `"${d.what}" did not match git. The record was restored from commit ${d.commit}.`),
      el("div", { className: "two" },
        el("div", {}, el("p", { textContent: "What was changed by hand" }), diff(d.hand_diff)),
        el("div", {}, el("p", { textContent: "How git put it back" }), diff(d.restore_diff))));
  }
}

function drawTour() {
  const cluster = state.cluster;
  $("tour").hidden = !touring;
  if (!touring) return;
  const go = $("tour-go");
  let text;
  let button;
  let action;
  if (state.refusals.length) {
    const r = state.refusals[0];
    const broad = r.part === "access";
    text = broad ? "Step 2 of 4. Refused: the grant is too broad." : "Step 2 of 4. Refused: only AWS runs it. Pick the open one.";
    button = broad ? "Use the exact rights" : r.part === "queue" ? "Use the open queue" : "Use the open sign-in";
    action = () => choose(r.part, r.replacement);
  } else if (!cluster.commit || cluster.stale) {
    text = "Step 3 of 4. Both plans go through. Save it to git.";
    button = "Roll it out";
    action = async () => { await rollout(); $("rollout").scrollIntoView(); };
  } else if (!cluster.drift) {
    text = "Step 4 of 4. Someone changes the cluster by hand.";
    button = "Run 5 copies by hand";
    action = async () => { await change("replicas"); $("drift").scrollIntoView({ block: "center" }); };
  } else {
    text = "Step 4 of 4. Git put it back: 2 copies again.";
    if (!cluster.drift.what.startsWith("Run 5")) text = "Step 4 of 4. Git put it back.";
    button = "Close the tour";
    action = () => { touring = false; drawTour(); };
  }
  $("tour-text").textContent = text;
  go.textContent = button;
  go.onclick = action;
}

async function draw() {
  $("counts").replaceChildren(...Object.entries(state.counts).map(([kind, n]) =>
    el("li", { className: kind }, el("b", { textContent: String(n) }), COUNT[kind])));
  const already = state.choice.queue === "eventbridge";
  $("hero").disabled = already;
  $("hero-why").hidden = !already;
  $("hero-why").textContent = already ? "The queue is already the AWS-only one. See why it is refused below." : "";
  $("versions").textContent = "Plans computed when this page was built, with no cloud account: " +
    Object.entries(state.versions).map(([name, v]) => `${name} ${v}`).join(", ") + ".";
  drawRefusals();
  drawRollout();
  drawTour();
  await drawParts();
}

$("hero").addEventListener("click", async () => { touring = true; await choose("queue", "eventbridge"); });
$("roll").addEventListener("click", rollout);
$("reset").addEventListener("click", async () => {
  touring = false;
  open = "";
  await act("/api/reset", {});
  window.scrollTo(0, 0);
});
act("/api/state");
