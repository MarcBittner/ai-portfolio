const $ = (id) => document.getElementById(id);
let rules = [], sample = "", findings = [], result = null;

async function post(path, body) {
  const response = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || (response.status === 413 ? "The export is too large" : "The request failed (" + response.status + ")"));
  return data;
}

function node(tag, text, cls) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (cls) element.className = cls;
  return element;
}

function reset() {
  findings = []; result = null;
  $("s-findings").hidden = $("s-result").hidden = true;
  $("message").textContent = "";
}

async function check() {
  $("message").textContent = "";
  const chosen = [...document.querySelectorAll("#rules input:checked")].map((i) => i.value);
  if (!chosen.length) { reset(); $("message").textContent = "Tick at least one rule."; return; }
  try {
    const data = await post("api/check", { csv: $("csv").value, rules: chosen });
    findings = data.findings;
    $("summary").textContent = `${data.elements} elements, ${findings.length} finding${findings.length === 1 ? "" : "s"}.` + (data.notRun.length ? ` Not run: ${data.notRun.join("; ")}.` : "");
    $("findings").replaceChildren(...findings.map((f, i) => {
      const item = node("li"), label = node("label"), text = node("div");
      if (f.fix) {
        const box = node("input");
        box.type = "checkbox"; box.checked = !f.review; box.dataset.index = i;
        label.append(box);
      }
      text.append(node("strong", f.problem), node("div", `${f.category} ${f.elementId} · ${f.level}`, "where"));
      if (f.fix) text.append(node("span", `${f.fix.parameter}: "${f.fix.old}" → "${f.fix.new}"`, "fix"));
      if (f.review) text.append(node("span", "Not ticked: the value in the model may be right and the door wrong. Check it first.", "review"));
      label.append(text); item.append(label);
      return item;
    }));
    $("apply").hidden = !findings.some((f) => f.fix);
    $("s-findings").hidden = false;
    $("s-result").hidden = true;
    return data;
  } catch (error) { reset(); $("message").textContent = error.message; }
}

async function apply() {
  const changes = [...document.querySelectorAll("#findings input:checked")].map((i) => findings[i.dataset.index].fix);
  try {
    result = await post("api/apply", { csv: $("csv").value, changes });
    $("csv").value = result.csv;
    const done = result.outcomes.filter((o) => o.result === "applied").length;
    const after = await check();
    $("outcome").textContent = `${done} of ${changes.length} changes applied to the export above. Checked again: ${after.findings.length} finding${after.findings.length === 1 ? "" : "s"} left.`;
    $("change-list").textContent = result.changeList;
    $("s-result").hidden = false;
    $("s-result").scrollIntoView({ behavior: "smooth" });
  } catch (error) { $("message").textContent = error.message; }
}

function download(name, text) {
  const link = node("a");
  link.href = URL.createObjectURL(new Blob([text], { type: "text/csv" }));
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

const steps = [
  ["s-model", "A made-up model of three levels is loaded, as a schedule export. You can paste your own instead.", async () => { $("csv").value = sample; reset(); }],
  ["s-rules", "Five rules. Next runs them.", async () => {}],
  ["s-findings", "Each finding names the element and the exact change. Door ratings start unticked: a person decides those. Next applies the ticked ones.", check],
  ["s-result", "The change list is what the Revit add-in reads. The model was checked again, so you see what is left.", apply],
];
let step = -1;

function endTour() {
  step = -1;
  $("tour").hidden = true;
  document.querySelectorAll(".spot").forEach((e) => e.classList.remove("spot"));
}

async function showStep(n) {
  if (n >= steps.length) return endTour();
  step = n;
  const [id, text, prepare] = steps[n];
  $("tour-next").disabled = true;
  if (n === 2) document.querySelectorAll("#rules input").forEach((i) => (i.checked = true));
  await prepare();
  document.querySelectorAll(".spot").forEach((e) => e.classList.remove("spot"));
  $("tour-text").textContent = `${n + 1}/${steps.length}. ${text}`;
  $("tour-next").textContent = n === steps.length - 1 ? "Finish" : "Next";
  $("tour-next").disabled = false;
  $("tour").hidden = false;
  $(id).classList.add("spot");
  $(id).scrollIntoView({ behavior: "smooth" });
}

$("check").onclick = check;
$("apply").onclick = apply;
$("csv").oninput = reset;
$("sample").onclick = () => { $("csv").value = sample; reset(); };
$("file").onchange = async (e) => { if (e.target.files[0]) { $("csv").value = await e.target.files[0].text(); reset(); e.target.value = ""; } };
$("get-changes").onclick = () => download("change-list.csv", result.changeList);
$("get-model").onclick = () => download("fixed-export.csv", result.csv);
$("tour-start").onclick = () => showStep(0);
$("tour-next").onclick = () => showStep(step + 1);
$("tour-end").onclick = endTour;

fetch("api/sample").then((r) => r.json()).then((data) => {
  rules = data.rules; sample = data.csv;
  $("csv").value = sample;
  $("rules").replaceChildren(...rules.map((rule) => {
    const label = node("label"), box = node("input");
    box.type = "checkbox"; box.checked = true; box.value = rule.id;
    label.append(box, node("span", rule.title));
    return label;
  }));
}).catch(() => ($("message").textContent = "The sample could not be loaded."));
