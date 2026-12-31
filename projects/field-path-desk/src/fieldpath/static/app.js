"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => { const n = document.createElement(tag); if (text) n.textContent = text; if (cls) n.className = cls; return n; };
let cases = [], result = null, tab = "script";

async function post(url, text) {
  const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }) });
  const body = await r.json();
  if (!r.ok) throw new Error(body.error);
  return body;
}
const message = (e) => (e instanceof TypeError || e instanceof SyntaxError ? "The server did not answer. Try again." : e.message);

function clear() {
  result = null;
  for (const id of ["s-result", "s-plan", "s-out"]) $(id).hidden = true;
  $("error").textContent = "";
}

function pick(i) {
  clear();
  [...$("cases").children].forEach((b, n) => b.setAttribute("aria-pressed", String(n === i)));
  $("story").textContent = cases[i].story;
  $("evidence").value = cases[i].evidence;
}

function show() {
  $("verdict").textContent = result.verdict;
  const top = Math.max(...result.layers.filter((l) => l.key !== "inflight" || l.gbs < 30).map((l) => l.gbs), result.measured);
  $("layers").replaceChildren(...result.layers.map((l) => {
    const li = el("li", "", l.key === result.limit_key ? "limit" : "");
    const bar = el("div", "", "bar");
    bar.style.width = Math.min(100, (l.gbs / top) * 100) + "%";
    li.append(el("strong", `${l.label}: up to ${l.gbs} GB/s`), bar, el("div", l.why, "small"));
    return li;
  }));
  $("plan").replaceChildren(...result.plan.map((s) => {
    const li = el("li");
    li.append(el("strong", s.title), el("div", `${s.owner}; ceiling after this step: ${s.gbs} GB/s`, "small"));
    return li;
  }));
  if (!result.plan.length) $("plan").replaceChildren(el("li", "No change is proposed on this evidence."));
  $("doc").textContent = result[tab];
  for (const id of ["s-result", "s-plan", "s-out"]) $(id).hidden = false;
}

async function diagnose() {
  clear();
  try { result = await post("api/diagnose", $("evidence").value); show(); }
  catch (e) { $("error").textContent = message(e); }
}

async function compare() {
  $("build-error").textContent = $("build-verdict").textContent = "";
  $("build-table").hidden = true;
  try {
    const out = await post("api/builds", $("builds").value);
    $("build-verdict").textContent = out.verdict;
    $("build-table").tBodies[0].replaceChildren(...out.rows.map((r) => {
      const tr = el("tr", "", r.state === "worse" ? "worse" : "");
      for (const k of ["test", "current", "candidate", "change", "noise", "state"]) tr.append(el("td", String(r[k])));
      return tr;
    }));
    $("build-table").hidden = false;
  } catch (e) { $("build-error").textContent = message(e); }
}

const steps = [
  ["s-case", "Three customer cases. Each holds what the node printed: mount options, link, pings, counters and a fio run.", () => pick(0)],
  ["s-result", "Each layer gets a ceiling by arithmetic. The lowest one, in red, holds the job back.", diagnose],
  ["s-plan", "Changes come in order, each with its owner and the ceiling it opens.", null],
  ["s-out", "Take the script, the request for core engineering, or the plain note for the executive.", null],
  ["s-build", "Before the hotfix goes wider, compare its runs with the current build. Here small files got slower, so it is held.", compare],
];
let at = -1;
async function tour(n) {
  document.querySelector(".spot")?.classList.remove("spot");
  at = n;
  if (n < 0 || n >= steps.length) { $("tour").hidden = true; return; }
  const [id, text, run] = steps[n];
  if (run) await run();
  if (at !== n) return;
  $("tour").hidden = false;
  $("tour-text").textContent = text;
  $("tour-count").textContent = `${n + 1} of ${steps.length}`;
  $("tour-next").textContent = n === steps.length - 1 ? "Done" : "Next";
  $(id).classList.add("spot");
  $(id).scrollIntoView({ block: "start" });
}

document.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", () => {
  tab = b.dataset.tab;
  document.querySelectorAll("[data-tab]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
  $("copy").textContent = "Copy";
  if (result) $("doc").textContent = result[tab];
}));
$("copy").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText($("doc").textContent); $("copy").textContent = "Copied"; }
  catch { $("copy").textContent = "Select the text and copy it"; }
});
$("evidence").addEventListener("input", clear);
$("diagnose").addEventListener("click", diagnose);
$("compare").addEventListener("click", compare);
$("tour-start").addEventListener("click", () => tour(0));
$("tour-next").addEventListener("click", () => tour(at + 1));
$("tour-end").addEventListener("click", () => tour(-1));

fetch("api/cases").then((r) => r.json()).then((d) => {
  cases = d.cases;
  $("builds").value = d.builds;
  $("cases").replaceChildren(...cases.map((c, i) => { const b = el("button", c.name); b.type = "button"; b.addEventListener("click", () => pick(i)); return b; }));
  pick(0);
}).catch(() => { $("error").textContent = "The cases did not load. Reload the page."; });
