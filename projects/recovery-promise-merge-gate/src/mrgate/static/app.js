"use strict";
const $ = (id) => document.getElementById(id);
const FILES = { terraform: "main.tf", manifests: "manifests.yaml", recovery: "recovery.yaml" };
let sample, head, tab = "terraform";

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function call(path, body) {
  const answer = await fetch(path, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await answer.json().catch(() => ({}));
  if (!answer.ok) throw new Error(typeof data.detail === "string" ? data.detail : `The server answered ${answer.status}.`);
  return data;
}

function showFile(key) {
  tab = key;
  $("file").value = head[key];
  for (const b of $("tabs").children) b.setAttribute("aria-pressed", String(b.dataset.key === key));
}

function choose(id) {
  head = { ...sample.merge_requests.find((r) => r.id === id).files };
  for (const b of $("requests").children) b.setAttribute("aria-pressed", String(b.dataset.id === id));
  showFile(tab);
  $("result").hidden = true;
  $("error").hidden = true;
}

function diffBlock(diffs) {
  const box = el("div");
  if (!diffs.length) box.append(el("p", "No difference from the main branch."));
  for (const d of diffs) {
    const pre = el("pre");
    pre.tabIndex = 0;
    for (const line of d.text.split("\n")) {
      const cls = /^\+(?!\+\+)/.test(line) ? "add" : /^-(?!--)/.test(line) ? "del" : "";
      pre.append(el("span", cls ? line : line + "\n", cls));
    }
    box.append(pre);
  }
  return box;
}

const TAGS = { holds: "Holds", fixed: "Now holds", broken: "Broken by this merge request", "was broken": "Already broken on main" };

function card(row) {
  const box = el("div", undefined, "promise " + (row.state === "broken" ? "broken" : row.state === "was broken" ? "was" : ""));
  const after = row.mr;
  box.append(el("p", TAGS[row.state], "tag"), el("h3", row.name));
  box.append(el("p", `Promised: back within ${row.main.promised}, at most ${row.main.lose_at_most} of data lost.`, "small"));
  box.append(el("p", `Main branch: back in ${row.main.back}, data lost ${row.main.loss}.`));
  if (after) box.append(el("p", `With this merge request: back in ${after.back}, data lost ${after.loss}.`));
  if (row.loosened) box.append(el("p", row.loosened));
  if (!after || row.state !== "broken") return box;
  if (after.causes.length) {
    const why = el("details");
    why.append(el("summary", "Why: the lines that cause it"));
    for (const c of after.causes) {
      why.append(el("p", c.line ? `${c.text} (${c.file} line ${c.line})` : c.text));
      if (c.code) why.append(el("pre", c.code));
    }
    box.append(why);
  }
  if (after.chain.length) {
    const steps = el("details");
    steps.append(el("summary", "The recovery steps that decide the time"));
    const list = el("ol");
    for (const s of after.chain) list.append(el("li", `${s.title}: ${s.took}${s.estimate ? " (estimate)" : ""}`));
    steps.append(list);
    box.append(steps);
  }
  return box;
}

async function run() {
  head[tab] = $("file").value;
  $("error").hidden = true;
  $("run").disabled = true;
  try {
    const found = await call("/api/gate", head);
    const broken = found.promises.filter((p) => p.state === "broken").length;
    $("verdict").textContent = found.verdict === "blocked"
      ? `Blocked: ${broken} of ${found.promises.length} recovery promises would break.`
      : "Passed: no recovery promise gets worse.";
    $("verdict").className = found.verdict;
    $("repair").hidden = found.verdict !== "blocked";
    $("added").hidden = true;
    const order = { broken: 0, "was broken": 1, fixed: 2, holds: 3 };
    $("promises").replaceChildren(...[...found.promises].sort((a, b) => order[a.state] - order[b.state]).map(card));
    $("diffs").replaceChildren(diffBlock(found.diffs));
    $("comment").textContent = found.comment;
    $("copy").textContent = "Copy the comment";
    $("result").hidden = false;
    $("verdict").scrollIntoView({ block: "center" });
  } catch (error) {
    $("result").hidden = true;
    $("error").textContent = error.message;
    $("error").hidden = false;
  } finally {
    $("run").disabled = false;
  }
}

async function repair() {
  $("repair").disabled = true;
  try {
    const fixed = await call("/api/repair", head);
    head = fixed.files;
    showFile(tab);
    await run();
    $("added").textContent = "Added: " + fixed.added.join("; ") + ".";
    $("added").hidden = false;
  } catch (error) {
    $("added").textContent = error.message;
    $("added").hidden = false;
  } finally {
    $("repair").disabled = false;
  }
}

const TOUR = [
  { at: "requests", text: "Four example merge requests against the made-up main branch, where all six recovery promises hold. The tour takes the one that removes a database standby to save money.", do: () => choose("replica") },
  { at: "run", text: "One press checks the merge request against the main branch. Next runs it.", after: run },
  { at: "verdict", text: "The request is blocked. Each card compares main with the request: time to be back and data lost. Open \u201cWhy\u201d on a broken one to see the lines." },
  { at: "repair", text: "Next adds the standby again and checks a second time.", after: repair },
  { at: "comment", text: "The check passes now. This comment is what a reviewer would read on the merge request." },
  { at: "pipeline", text: "The same check as a GitLab job. Try the other requests, or paste your own files above." },
];
let step = 0, busy = false;

function paint() {
  document.querySelector(".lit")?.classList.remove("lit");
  const s = TOUR[step];
  s.do?.();
  $("tour-count").textContent = `Step ${step + 1} of ${TOUR.length}`;
  $("tour-text").textContent = s.text;
  $("tour-next").textContent = step === TOUR.length - 1 ? "Done" : "Next";
  $(s.at).classList.add("lit");
  $(s.at).scrollIntoView({ block: s.at === "pipeline" ? "start" : "center" });
}

function endTour() {
  document.querySelector(".lit")?.classList.remove("lit");
  document.body.classList.remove("touring");
  $("tour").hidden = true;
}

async function next() {
  if (busy) return;
  busy = true;
  await TOUR[step].after?.();
  busy = false;
  if ($("tour").hidden) return;
  if (++step >= TOUR.length) return endTour();
  paint();
}

$("run").addEventListener("click", run);
$("repair").addEventListener("click", repair);
$("file").addEventListener("input", () => { head[tab] = $("file").value; });
$("copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText($("comment").textContent);
    $("copy").textContent = "Copied";
  } catch {
    $("copy").textContent = "Select the text above to copy it";
  }
});
$("tour-start").addEventListener("click", () => { step = 0; $("tour").hidden = false; document.body.classList.add("touring"); paint(); });
$("tour-next").addEventListener("click", next);
$("tour-end").addEventListener("click", endTour);

(async () => {
  $("run").disabled = $("tour-start").disabled = true;
  try {
    sample = await call("/api/sample");
  } catch (error) {
    $("error").textContent = error.message;
    $("error").hidden = false;
    return;
  }
  for (const r of sample.merge_requests) {
    const b = el("button", r.title, "choice");
    b.type = "button";
    b.dataset.id = r.id;
    b.addEventListener("click", () => choose(r.id));
    $("requests").append(b);
  }
  for (const [key, name] of Object.entries(FILES)) {
    const b = el("button", name, "tab");
    b.type = "button";
    b.dataset.key = key;
    b.addEventListener("click", () => { head[tab] = $("file").value; showFile(key); });
    $("tabs").append(b);
  }
  choose("replica");
  $("run").disabled = $("tour-start").disabled = false;
})();
