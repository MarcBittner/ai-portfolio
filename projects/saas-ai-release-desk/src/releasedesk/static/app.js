const $ = (id) => document.getElementById(id);
let data, current;

const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const tr = (...cells) => {
  const row = el("tr");
  cells.forEach((c) => {
    const td = c instanceof HTMLTableCellElement ? c : el("td");
    if (td !== c) td.append(c);
    row.append(td);
  });
  return row;
};
const money = (n) => "$" + Math.round(n).toLocaleString("en-US");

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  });
  const json = await res.json();
  if (!res.ok) throw new Error(typeof json.detail === "string" ? json.detail : "Check the values entered");
  return json;
}

function draw() {
  const t = data.totals;
  $("tiles").replaceChildren(...[
    [`${t.live} of ${t.features}`, "features live"],
    [`${t.ready} of ${t.features}`, "pass the release gate now"],
    [money(t.live_cost), "model cost per month, live"],
    [`${money(t.planned_cost)} / ${money(t.budget)}`, "full roadmap cost / budget"],
  ].map(([big, small]) => {
    const tile = el("div", undefined, "tile");
    tile.append(el("b", big), el("span", small));
    return tile;
  }));
  $("rows").replaceChildren(...data.features.map((f) => {
    const open = el("button", f.name, "link");
    open.onclick = () => select(f.id);
    const gate = el("span", f.passed ? "Passes" : "Blocked: " + f.failing.join(", "), f.passed ? "ok" : "bad");
    const row = tr(open, f.product, f.quarter, f.stage, data.models[f.model], money(f.cost), gate);
    if (f.id === current) row.className = "selected";
    return row;
  }));
}

function showResult(result) {
  const failed = result.checks.filter((c) => !c.ok).length;
  $("verdict").textContent = result.passed
    ? "Passes all five checks. It can be released."
    : `Blocked: ${failed} of 5 checks fail.`;
  $("verdict").className = result.passed ? "ok" : "bad";
  $("release").disabled = !result.passed;
  $("checks").replaceChildren(...result.checks.map((c) =>
    tr(c.name, c.value, c.limit, el("span", c.ok ? "OK" : "Fails", c.ok ? "ok" : "bad"))));
  $("cases").replaceChildren(...result.cases.map((c) => {
    const qa = el("td");
    qa.append(el("div", c.question), el("div", c.answer, "answer"));
    const finding = c.problems.length
      ? el("span", c.problems.map((p) => p.detail).join(". "), "bad")
      : el("span", "Correct", "ok");
    return tr(c.id, c.tenant, qa, finding);
  }));
}

const choice = () => ({ model: $("model").value, requests: Number($("requests").value) });

function fail(error) {
  $("verdict").textContent = error.message;
  $("verdict").className = "bad";
  $("release").disabled = true;
}

async function run() {
  try {
    showResult(await api(`/api/features/${current}/gate`, choice()));
  } catch (error) {
    fail(error);
  }
}

async function select(id) {
  current = id;
  const f = data.features.find((x) => x.id === id);
  $("detail").hidden = false;
  $("title").textContent = f.name;
  $("goal").textContent = `${f.product}. Goal: ${f.outcome}. Budget ${money(f.budget)} a month.`;
  $("model").value = f.model;
  $("requests").value = f.requests;
  draw();
  await run();
  $("detail").scrollIntoView({ behavior: "smooth" });
}

$("run").onclick = run;
$("model").onchange = $("requests").oninput = () => { $("release").disabled = true; };
$("release").onclick = async () => {
  try {
    data = await api(`/api/features/${current}/release`, choice());
    draw();
    $("verdict").textContent = "Released. The feature is now Live on the roadmap.";
    $("release").disabled = true;
  } catch (error) {
    fail(error);
  }
};
$("reset").onclick = async () => {
  data = await api("/api/reset", {});
  current = undefined;
  $("detail").hidden = true;
  $("memo").hidden = true;
  draw();
};
$("update").onclick = async () => {
  $("memo").textContent = (await api("/api/update")).text;
  $("memo").hidden = false;
};

api("/api/portfolio").then((p) => {
  data = p;
  $("model").replaceChildren(...Object.entries(p.models).map(([value, label]) => new Option(label, value)));
  draw();
});
