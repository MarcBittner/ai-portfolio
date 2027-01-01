"use strict";

const FIRST = "q05";
const OWN = "own";
const MODEL_NAMES = { "claude-sonnet-5-6": "Claude Sonnet 5.6" };
const TITLES = {
  check_serial: "Is this serial number on file?",
  search_parts: "List every part of this type",
  get_part: "Open one part",
  get_stock: "Count the shelf",
  "Skill loaded": "Claude opens the desk's Skill",
  "Skill script": "The Skill's script picks the number",
};

const PLAIN = {
  check_serial: "check the serial number",
  search_parts: "list the parts",
  get_part: "open one part",
  get_stock: "count the shelf",
  "Skill loaded": "read the desk's rules",
  "Skill script": "run the rules' script",
};

const $ = (id) => document.getElementById(id);
let start = null;
let shown = null;
let turn = 0;

function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (key === "onclick") node.addEventListener("click", value);
    else node.setAttribute(key, value);
  }
  node.append(...children.filter((c) => c !== null && c !== undefined));
  return node;
}

async function get(path, options) {
  const response = await fetch(path, options);
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || "The server did not answer.");
  return body;
}

function fill(select, values) {
  select.replaceChildren(...values.map(([value, text]) => el("option", { value }, text)));
}

const dollars = (n) => "$" + n.toFixed(n < 0.1 ? 4 : 2);
const count = (n) => n.toLocaleString("en-US");

function summary(call) {
  const r = call.result;
  if (call.is_error) return "Error: " + r;
  if (call.tool === "check_serial") return `Yes: ${r.serial} is a ${r.model} ${r.machine}.`;
  if (call.tool === "search_parts")
    return r.parts
      .map((p) => `${p.part_number}: ${p.serial_from} ${p.serial_to ? "to " + p.serial_to : "and later"}` +
        (p.replaced_by ? `, replaced by ${p.replaced_by}` : ", current"))
      .join("\n");
  if (call.tool === "get_part") return r.replaced_by ? `${r.part_number} was replaced by ${r.replaced_by}.` : `${r.part_number} is current.`;
  if (call.tool === "get_stock") return `${r.on_hand} on hand, $${r.price_usd.toFixed(2)} each.`;
  if (call.tool === "Skill loaded") return "The desk's written rules are now in front of the model.";
  return String(r);
}

function sent(call) {
  if (call.tool === "Skill loaded") return "spare-parts-desk";
  return Object.entries(call.arguments).map(([k, v]) => (k === "command" ? v : `${k}: ${v}`)).join(", ");
}

function renderCalls(calls) {
  $("calls").replaceChildren(
    ...calls.map((call) =>
      el("li", call.is_error ? { class: "error" } : {},
        el("strong", {}, TITLES[call.tool] || call.tool), " ",
        el("code", {}, call.tool.startsWith("Skill") ? "" : call.tool),
        el("div", {}, "Sent: ", el("code", {}, sent(call))),
        el("div", { class: "got prose" }, summary(call)),
        el("details", {}, el("summary", {}, "Full result"),
          el("pre", {}, typeof call.result === "string" ? call.result : JSON.stringify(call.result, null, 2))))),
  );
}

function renderAnswer(data) {
  const live = !data.model;
  const passed = data.checks.filter((c) => c.ok).length;
  $("answer").replaceChildren(
    el("div", { class: "note" }, "Order this part"),
    el("p", { class: "order" }, data.order || "None: do not order yet"),
    el("p", { class: "chain note" }, "Steps to get it: " + data.calls.map((c) => PLAIN[c.tool] || c.tool).join(", then ") + "."),
    el("p", {}, data.fit),
    el("span", { class: data.passed ? "badge" : "badge bad" },
      data.passed ? `Right: passes ${passed} of ${data.checks.length} checks` : `Wrong: passes ${passed} of ${data.checks.length} checks`),
    el("div", { class: "note" }, "A program, not Claude, works out the right part from the parts list and compares:"),
    el("ul", { class: "checks" }, ...data.checks.map((c) => el("li", c.ok ? {} : { class: "bad" }, `${c.name}. ${c.detail}`))),
    el("div", { class: "note" }, live
      ? "Rules answer: the tools ran just now and the Skill's script picked the number. No model was used."
      : `Recorded answer of a Claude model (${MODEL_NAMES[data.model] || data.model}), ${data.skill_on ? "with" : "without"} the Skill. Its words:`),
    el("div", { class: "prose" }, live ? data.prose : data.answer.replaceAll("**", "")),
  );
}

function renderCost(data) {
  const box = $("cost").querySelector("div");
  if (!data.model) {
    box.replaceChildren(el("p", {}, "No model ran for this answer, so no tokens were used."));
    return;
  }
  const u = data.usage;
  const price = start.prices.per_mtok[data.model];
  box.replaceChildren(
    el("p", { class: "note" }, "A token is a piece of text a model reads or writes. Caching keeps text already read, " +
      "so reading it again costs less."),
    table(["Measured in this run", "Tokens"], [
      ["Read from the cache (cache_read_input_tokens)", count(u.cache_read_input_tokens)],
      ["Written to the cache (cache_creation_input_tokens)", count(u.cache_creation_input_tokens)],
      ["Read without the cache (input_tokens)", count(u.input_tokens)],
      ["Written by the model (output_tokens)", count(u.output_tokens)],
    ]),
    el("p", {}, `Input cost with the cache: ${dollars(data.cost.with_cache)}. Every input token at the base price: ` +
      `${dollars(data.cost.no_cache)}. The run took ${data.seconds.toFixed(1)} seconds.`),
    el("p", { class: "note" }, "The counts include Claude Code's own prompt, not only the desk's text. Prices per million " +
      `tokens: base $${price.base.toFixed(2)}, 5-minute write $${price.write_5m.toFixed(2)}, 1-hour write ` +
      `$${price.write_1h.toFixed(2)}, cache read $${price.read.toFixed(2)}. Source, opened ${start.prices.opened}: `,
      el("a", { href: start.prices.source }, "prompt caching page")),
  );
}

function table(head, rows) {
  return el("div", { class: "scroll" },
    el("table", {},
      el("thead", {}, el("tr", {}, ...head.map((h) => el("th", {}, h)))),
      el("tbody", {}, ...rows.map((row) => el("tr", {}, ...row.map((cell) => el("td", {}, cell)))))));
}

function syncForm() {
  const own = $("question").value === OWN;
  $("own").hidden = !own;
  $("skill").disabled = own;
  $("skillnote").hidden = !own;
  $("skillnote").textContent = "Claude's runs are recorded only for the prepared questions, so the rules switch does " +
    "not apply here. The tools run now and the Skill's script picks the number.";
  const question = start.questions.find((q) => q.id === $("question").value);
  $("asked").textContent = question ? `"${question.text}"` : "";
}

async function run() {
  const mine = ++turn;
  syncForm();
  $("go").disabled = true;
  try {
    const id = $("question").value;
    const data = id === OWN
      ? await get("/api/page/lookup", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ serial: $("serial").value, part_type: $("parttype").value }),
      })
      : await get(`/api/page/run/${id}?skill=${$("skill").checked}`);
    if (mine !== turn) return;
    shown = data;
    data.skill_on = $("skill").checked;
    renderAnswer(data);
    renderCalls(data.calls);
    renderCost(data);
  } catch (error) {
    if (mine !== turn) return;
    $("answer").replaceChildren(el("p", {}, `${error.message} No part is named. Press Show the part to try again.`));
    $("calls").replaceChildren();
    $("cost").querySelector("div").replaceChildren(el("p", {}, "There is no run to show."));
  } finally {
    if (mine === turn) $("go").disabled = false;
  }
}

async function pickRun(id, skill) {
  $("question").value = id;
  $("skill").checked = skill;
  await run();
  $("answer").scrollIntoView({ behavior: "smooth", block: "start" });
}

async function loadEvaluation() {
  const box = $("evaluation").querySelector("div");
  if (box.childElementCount) return;
  const data = await get("/api/page/evaluation");
  const on = data.totals.on;
  const off = data.totals.off;
  const cell = (row, skill) => {
    const failed = skill ? row.on : row.off;
    return el("button", { type: "button", class: failed.length ? "bad" : "", onclick: () => pickRun(row.id, skill) },
      failed.length ? `Wrong: ${failed.join(", ")}` : "Right");
  };
  const caught = data.caught
    ? el("div", { class: "caught" },
      el("strong", {}, "One wrong answer the code caught (without the Skill)"),
      el("p", { class: "prose" }, data.caught.question),
      el("p", {}, `Ordered: ${data.caught.ordered}. Expected: ${data.caught.expected || "no part"}. ${data.caught.expected_reason}`),
      el("button", { type: "button", class: "quiet", onclick: () => pickRun(data.caught.id, false) }, "Show this run"))
    : null;
  const totals = (label, key, format) => [label, format(on[key]), format(off[key])];
  box.replaceChildren(
    el("p", {}, el("strong", {}, `With the Skill: ${on.right} of ${on.of} right. Without it: ${off.right} of ${off.of}.`)),
    el("p", { class: "note" }, "Code checks four things: the part number, that its serial range holds this machine, " +
      "that no replaced number is offered, and that every stock figure came from a tool. " +
      `Of the wrong answers without the Skill, ${off.only_replaced} fail only by offering a replaced number, ` +
      "a desk rule that is written nowhere but in the Skill."),
    ...(caught ? [caught] : []),
    table(["Question", "With the Skill", "Without"], data.rows.map((r) => [r.label, cell(r, true), cell(r, false)])),
    el("h2", {}, "All 20 runs added up"),
    table(["Measured", "With the Skill", "Without"], [
      totals("Cache read tokens", "cache_read_input_tokens", count),
      totals("Cache written tokens", "cache_creation_input_tokens", count),
      totals("Uncached input tokens", "input_tokens", count),
      totals("Output tokens", "output_tokens", count),
      totals("Input cost with the cache", "with_cache", dollars),
      totals("Input cost at base price", "no_cache", dollars),
      totals("Seconds", "seconds", (s) => s.toFixed(0)),
    ]),
    el("p", { class: "note" }, "Token counts include Claude Code's own prompt. Costs use the prices under Cache and cost."),
  );
}

async function loadSkill() {
  const box = $("skillbox").querySelector("div");
  if (box.childElementCount) return;
  const data = await get("/api/page/skill");
  box.replaceChildren(el("p", { class: "note" }, "SKILL.md"), el("pre", {}, data.skill),
    el("p", { class: "note" }, "scripts/pick_part.py"), el("pre", {}, data.script));
}

async function loadTools() {
  const box = $("toolbox").querySelector("div");
  box.replaceChildren(el("p", {}, "Asking the tool server..."));
  try {
    const data = await get("/api/page/tools");
    box.replaceChildren(
      el("p", { class: "note" }, `The server answered with ${data.tools.length} tools. Any MCP client can use them at ${location.origin}/mcp. All four only read.`),
      ...data.tools.map((t) => el("div", {}, el("p", {}, el("code", {}, t.name), `: ${t.description}`),
        el("details", {}, el("summary", {}, "Arguments it accepts"), el("pre", {}, JSON.stringify(t.input_schema, null, 2))))));
  } catch (error) {
    box.replaceChildren(el("p", {}, error.message));
  }
}

const STEPS = [
  ["answer", "1 of 4. The customer reads an old number off a sensor. With the desk's rules, the order is the new number.",
    () => pickRun(FIRST, true)],
  ["answer", "2 of 4. The same question without the rules. Read what is ordered now, and which checks fail.",
    () => pickRun(FIRST, false)],
  ["evaluation", "3 of 4. Every question was run both ways and checked by code. Press any result to see that run.",
    async () => { $("evaluation").open = true; await loadEvaluation(); }],
  ["cost", "4 of 4. What the cache did in this run, from the model's own token counts.",
    async () => { $("cost").open = true; }],
];
let step = -1;

async function tour(index) {
  document.querySelectorAll(".focus").forEach((n) => n.classList.remove("focus"));
  step = index;
  $("guide").hidden = index < 0;
  document.body.classList.toggle("touring", index >= 0);
  if (index < 0) return;
  const [target, text, action] = STEPS[index];
  $("guidetext").textContent = text;
  $("next").hidden = index === STEPS.length - 1;
  $("stop").textContent = index === STEPS.length - 1 ? "Close the tour" : "Close";
  await action();
  if (step !== index) return;
  $(target).classList.add("focus");
  $(target).scrollIntoView({ behavior: "smooth", block: "start" });
}

function fillSerials() {
  fill($("serial"), start.serials[$("machine").value].map((s) => [s, s]));
}

function defaults() {
  turn++;
  $("question").value = FIRST;
  $("skill").checked = true;
  $("machine").selectedIndex = 0;
  fillSerials();
  $("parttype").selectedIndex = 0;
  document.querySelectorAll("details").forEach((d) => { d.open = false; });
}

async function boot() {
  start = await get("/api/page/start");
  fill($("question"), [
    ...start.questions.map((q) => [q.id, q.label]),
    [OWN, "My own: pick machine and serial number"],
  ]);
  const names = { "WR-40": "case wrapper", "PK-200": "palletizer", "FL-75": "rotary filler" };
  fill($("machine"), Object.keys(start.serials).map((m) => [m, `${m} ${names[m]}`]));
  fill($("parttype"), start.part_types.map((p) => [p, p]));
  defaults();
  $("ask").addEventListener("submit", async (e) => {
    e.preventDefault();
    await run();
    $("answer").scrollIntoView({ behavior: "smooth", block: "nearest" });
    $("answer").classList.add("focus");
    setTimeout(() => $("answer").classList.remove("focus"), 1200);
  });
  const stale = () => {
    turn++;
    $("go").disabled = false;
    syncForm();
    shown = null;
    $("answer").replaceChildren(el("p", {}, "Press Show the part to see the answer."));
    $("calls").replaceChildren();
    $("cost").querySelector("div").replaceChildren(el("p", {}, "There is no run to show."));
  };
  for (const id of ["question", "machine", "serial", "parttype"]) $(id).addEventListener("change", (e) => {
    if (e.target.id === "machine") fillSerials();
    stale();
  });
  $("skill").addEventListener("change", run);
  $("evaluation").addEventListener("toggle", () => $("evaluation").open && loadEvaluation());
  $("skillbox").addEventListener("toggle", () => $("skillbox").open && loadSkill());
  $("toolbox").addEventListener("toggle", () => $("toolbox").open && loadTools());
  $("tour").addEventListener("click", () => tour(0));
  $("next").addEventListener("click", () => tour(step + 1));
  $("stop").addEventListener("click", () => tour(-1));
  $("reset").addEventListener("click", async () => {
    await tour(-1);
    defaults();
    await run();
    window.scrollTo({ top: 0 });
  });
  await run();
}

boot().catch(() => {
  $("answer").replaceChildren(el("p", {}, "The server did not answer. Reload the page to try again."));
});
