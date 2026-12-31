import { CONNECTOR_NAMES, GROUPS, InputError, applyFix, checkAccess, checkFlow, parseAccess, parseFlow } from "./rules.js";
import { SAMPLE_ACCESS, SAMPLE_FLOW, SAMPLE_POLICY } from "./sample.js";

const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids.filter((k) => k !== null));
  return node;
};
let policy, fixed;
const GROUP_LABEL = { business: "Business", nonBusiness: "Non-business", blocked: "Blocked" };

function renderPolicy() {
  $("policy").replaceChildren(...Object.keys(CONNECTOR_NAMES).map((c) => {
    const select = el("select", { id: `p-${c}` }, ...GROUPS.map((g) => el("option", { value: g, textContent: GROUP_LABEL[g] })));
    select.value = policy[c];
    select.onchange = () => { policy[c] = select.value; if (!$("flow-result").hidden) runFlow(); };
    return el("label", { textContent: CONNECTOR_NAMES[c] }, select);
  }));
}

const card = (f, ...extra) =>
  el("li", { className: f.level },
    el("strong", { textContent: `${f.level === "block" ? "Stops release" : "Warning"}: ${f.title}` }),
    el("span", { className: "where", textContent: f.who ? `${f.who} on ${f.where}` : `Step: ${f.where}` }),
    ...extra);

function verdict(node, text, count) {
  node.textContent = `${text} · ${count} finding${count === 1 ? "" : "s"}`;
  node.className = `verdict ${text === "Do not release" ? "block" : count ? "warn" : "ok"}`;
}

function guard(errorId, resultId, work) {
  $(errorId).textContent = "";
  try {
    work();
    $(resultId).hidden = false;
  } catch (e) {
    if (!(e instanceof InputError)) throw e;
    $(errorId).textContent = e.message;
    $(resultId).hidden = true;
  }
}

function runFlow() {
  guard("flow-error", "flow-result", () => {
    const result = checkFlow(parseFlow($("flow").value), policy);
    verdict($("flow-verdict"), result.verdict, result.findings.length);
    $("flow-findings").replaceChildren(...result.findings.map((f) =>
      card(f,
        el("p", { textContent: f.why }),
        el("button", { textContent: `Fix: ${f.fix}`, onclick: () => fix(f.id) }))));
    $("flow-fixed").textContent = fixed.length ? `Fixed so far: ${fixed.join("; ")}. The definition above now holds these changes.` : "";
  });
}

function fix(id) {
  const doc = parseFlow($("flow").value);
  const finding = checkFlow(doc, policy).findings.find((f) => f.id === id);
  if (!finding) return runFlow();
  $("flow").value = JSON.stringify(applyFix(doc, id), null, 2);
  fixed.push(finding.title);
  runFlow();
}

function runAccess() {
  guard("access-error", "access-result", () => {
    const result = checkAccess(parseAccess($("access").value));
    verdict($("access-verdict"), result.verdict, result.findings.length);
    $("access-findings").replaceChildren(...result.findings.map((f) => card(f)));
    $("script").textContent = result.script;
    $("undo").textContent = result.undo;
    $("scripts").hidden = !result.script;
  });
}

function show(tab) {
  for (const name of ["flow", "access"]) {
    $(`panel-${name}`).hidden = name !== tab;
    $(`tab-${name}`).setAttribute("aria-selected", String(name === tab));
  }
}

function reset() {
  policy = { ...SAMPLE_POLICY };
  fixed = [];
  $("flow").value = JSON.stringify(SAMPLE_FLOW, null, 2);
  $("access").value = SAMPLE_ACCESS;
  for (const id of ["flow-result", "access-result"]) $(id).hidden = true;
  for (const id of ["flow-error", "access-error"]) $(id).textContent = "";
  renderPolicy();
}

const TOUR = [
  ["flow", "flow", "A flow definition in JSON. This made-up one approves purchase requests. You can paste your own: it stays in your browser."],
  ["flow", "policy-box", "The data policy: which connectors count as business, non-business or blocked. Change it to match an environment."],
  ["flow", "check-flow", "Press Check flow. Each finding says why it matters and has a button that changes the definition."],
  ["access", "access", "Who can reach what on a SharePoint site, one line per grant."],
  ["access", "check-access", "Press Check access to get the risky grants, a PnP PowerShell script that removes them and the script that puts them back."],
];
let step = 0;
function tour(n) {
  document.querySelector(".lit")?.classList.remove("lit");
  step = n;
  $("tour").hidden = n >= TOUR.length;
  if (n >= TOUR.length) return;
  const [tab, id, text] = TOUR[n];
  show(tab);
  if (id === "policy-box") $(id).open = true;
  $(id).classList.add("lit");
  $(id).scrollIntoView({ block: "center" });
  $("tour-text").textContent = `${n + 1} of ${TOUR.length}. ${text}`;
  $("tour-next").textContent = n === TOUR.length - 1 ? "Done" : "Next";
}

$("check-flow").onclick = runFlow;
$("check-access").onclick = runAccess;
$("flow").oninput = () => { fixed = []; $("flow-result").hidden = true; };
$("access").oninput = () => { $("access-result").hidden = true; };
$("tab-flow").onclick = () => show("flow");
$("tab-access").onclick = () => show("access");
$("reset").onclick = () => { tour(TOUR.length); reset(); show("flow"); };
$("start-tour").onclick = () => tour(0);
$("tour-next").onclick = () => tour(step + 1);
$("tour-end").onclick = () => tour(TOUR.length);
reset();
