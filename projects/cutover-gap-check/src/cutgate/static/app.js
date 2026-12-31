const $ = id => document.getElementById(id);
let repaired = null;

function node(tag, text, cls) {
  const e = document.createElement(tag);
  e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

async function call(path, body) {
  const r = await fetch(path, body === undefined ? {} : { method: "POST", body });
  const data = await r.json();
  if (!r.ok) throw new Error(data.detail || r.statusText);
  return data;
}

async function guard(work) {
  $("error").textContent = "";
  try { await work(); } catch (e) {
    $("result").hidden = $("fixed").hidden = true;
    $("error").textContent = e.message;
  }
}

const count = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

function show(report) {
  const words = { blocked: "Cutover blocked", warnings: "Can cut over, with warnings", ready: "Ready for cutover" };
  $("verdict").textContent = `${words[report.verdict]}: ${count(report.blockers, "blocker")}, ${count(report.warnings, "warning")}, ${count(report.resources, "resource")}`;
  $("verdict").className = report.verdict;
  $("findings").replaceChildren(...report.findings.map(f => {
    const li = node("li", "", f.severity);
    li.append(node("strong", `${f.resource}: ${f.problem}`),
      node("span", `${f.severity} · ${f.area} · ${f.fix}`),
      node("span", f.automatic ? "Can be repaired here." : "Needs a person."));
    return li;
  }));
  $("result").hidden = false;
}

const load = () => guard(async () => {
  $("input").value = JSON.stringify(await call("/api/sample"), null, 2);
  $("result").hidden = $("fixed").hidden = true;
});

const check = () => guard(async () => {
  $("fixed").hidden = true;
  show(await call("/api/check", $("input").value));
});

const repair = () => guard(async () => {
  const data = await call("/api/repair", $("input").value);
  repaired = JSON.stringify(data.template, null, 2);
  show(data.report);
  $("changes").replaceChildren(...(data.changes.length ? data.changes : ["Nothing to change."]).map(c => node("li", c)));
  $("output").textContent = repaired;
  $("fixed").hidden = false;
});

const steps = [
  ["Step 1 of 4: the example is loaded below. It is an order system just lifted out of a data center.", "Check it", load, "template"],
  ["Step 2 of 4: it is blocked. Each card says what is wrong and whether it can be repaired here.", "Repair what is safe", check, "result"],
  ["Step 3 of 4: safe repairs are made and CloudWatch alarms, a topic, log retention and a dashboard added. What is left needs a person.", "See the changes", repair, "result"],
  ["Step 4 of 4: review the changes, download the template, or paste your own JSON above and check it.", "Start again", null, "fixed"],
];
let step = 0;

$("tourNext").onclick = async () => {
  if (step === steps.length) step = 0;
  const [text, label, action, target] = steps[step++];
  $("tourNext").disabled = true;
  if (action) await action();
  $("tourText").textContent = text;
  $("tourNext").textContent = label;
  $("tourNext").disabled = false;
  if (step > 1) {
    const where = target === "fixed" ? $("fixed") : $("result");
    where.scrollIntoView({ behavior: "smooth" });
    where.before($("tour"));
  } else {
    document.querySelector("main").prepend($("tour"));
  }
};
$("load").onclick = load;
$("check").onclick = check;
$("repair").onclick = repair;
$("download").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([repaired], { type: "application/json" }));
  a.download = "repaired-template.json";
  a.click();
  URL.revokeObjectURL(a.href);
};
