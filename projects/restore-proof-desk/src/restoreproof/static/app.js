"use strict";
const $ = (id) => document.getElementById(id);
let state = null;
let busy = false;
let step = -1;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

const picked = () => state.systems.find((s) => s.id === $("system").value);
const took = (s) => (s < 0.01 ? "under 0.01 seconds" : `${s.toFixed(2)} seconds`);
const hours = (n) => `${n} hour${n === 1 ? "" : "s"}`;

function stepList(steps) {
  const list = el("ol", undefined, "steps");
  const words = { passed: "✓ Passed", failed: "✗ Failed", "not run": "– Not run" };
  for (const s of steps) {
    const item = el("li", undefined, s.status.replace(" ", "-"));
    const body = el("div");
    body.append(el("strong", s.name), el("span", s.detail, "detail"));
    item.append(el("span", words[s.status], "mark"), body);
    list.append(item);
  }
  return list;
}

function renderResult(system) {
  const box = $("result");
  const { result, older } = system;
  box.replaceChildren();
  box.hidden = !result;
  if (!result) return;
  if (older) {
    box.append(
      el("p", `${system.name}: it can come back, but ${hours(older.hours_lost)} of data are lost`, "verdict warn"),
      el("p", `The backup of ${older.taken} UTC restores cleanly. ${older.records_lost.toLocaleString("en-US")} records written since are gone. ` +
        `The promise is at most ${hours(system.promise_hours)} of lost data, so it is ` +
        `${older.within_promise ? "kept" : "broken"}. Restore took ${took(older.seconds)}.`),
    );
    const bad = older.tried.filter((t) => !t.good).map((t) => t.taken);
    if (bad.length) box.append(el("p", `Restored and rejected on the way: ${bad.join(", ")}.`, "small"));
    box.append(stepList(older.steps));
    const first = el("details");
    first.append(el("summary", "The newest backup’s check, which failed"), stepList(result.steps));
    box.append(first);
    return;
  }
  const failed = result.steps.find((s) => s.status === "failed");
  box.append(
    el("p", `${system.name}: ${result.proven ? "proven" : "not proven"}`, `verdict ${result.proven ? "good" : "bad"}`),
    el("p", result.proven
      ? `The newest backup came back whole. Restore and check took ${took(result.seconds)}.`
      : `${failed.detail} Restore and check took ${took(result.seconds)}.`),
    stepList(result.steps),
  );
  if (!result.proven) {
    const button = el("button", "Restore the last good older backup", "primary");
    button.id = "older";
    button.addEventListener("click", () => act("/api/older", button));
    box.append(button);
  }
  box.append(el("p", "Restore time is for this small sample database. A real one takes far longer.", "small"));
}

function render() {
  const system = picked();
  $("facts").textContent =
    `Owner: ${system.owner}. Last backup: ${system.last_backup} UTC, job succeeded, ` +
    `${system.size_kb} KB. Promised: lose at most ${system.promise_hours} hours of data. Last proven restore: ${system.last_proven}`.replace(/([^.])$/, "$1.");
  renderResult(system);
  const rows = state.systems.map((s) => {
    const row = el("tr");
    const proven = el("td", s.last_proven, s.status);
    proven.dataset.label = "Last proven restore";
    const owner = el("td", s.owner);
    owner.dataset.label = "Owner";
    const backup = el("td", `${s.last_backup}, job succeeded`);
    backup.dataset.label = "Last backup (UTC)";
    const name = el("td");
    name.append(el("strong", s.name));
    row.append(name, owner, backup, proven);
    return row;
  });
  $("rows").replaceChildren(...rows);
  $("evidence").textContent = state.evidence_line;
  $("faults").replaceChildren(...state.faults.map((f) => el("li", f)));
  spot();
}

function fill(next) {
  const chosen = $("system").value;
  state = next;
  $("system").replaceChildren(...state.systems.map((s) => {
    const option = el("option", `${s.name} (${s.owner})`);
    option.value = s.id;
    return option;
  }));
  if (chosen) $("system").value = chosen;
  $("system").disabled = false;
  $("run").disabled = false;
  render();
}

async function call(path, body) {
  const response = await fetch(path, body === undefined ? undefined : {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "The request was refused.");
  return data;
}

async function act(path, button) {
  if (busy) return;
  busy = true;
  const label = button.textContent;
  button.disabled = true;
  button.textContent = "Restoring…";
  $("problem").hidden = true;
  try {
    fill(await call(path, { system: $("system").value }));
    if (step === 0 && path === "/api/check" && picked().id === "billing") show(1);
    else {
      spot();
      $("result").scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  } catch (error) {
    fail(error);
  } finally {
    busy = false;
    button.textContent = label;
    button.disabled = false;
  }
}

function fail(error) {
  $("problem").textContent = `That did not work: ${error.message} Press the button again, or reload the page.`;
  $("problem").hidden = false;
}

const TOUR = [
  { text: "Billing’s backup job says it succeeded. Press “Restore it and check”.", target: () => $("run"), pick: "billing" },
  { text: "The file does not open. Press “Restore the last good older backup” to see what that costs, then press “Next”.", target: () => $("older") },
  { text: "A quieter fault, in Oil well output data (now chosen). Press “Restore it and check”, read it, then press “Next”.", target: () => $("run"), pick: "production" },
  { text: "The table and the auditor line change by themselves as you restore. They hold only what was restored and checked.", target: () => $("month") },
];

function spot() {
  document.querySelectorAll(".spot").forEach((n) => n.classList.remove("spot"));
  if (step < 0) return;
  const target = TOUR[step].target();
  if (target) target.classList.add("spot");
}

function show(next) {
  step = next;
  $("tour").hidden = step < 0;
  document.body.classList.toggle("touring", step >= 0);
  if (step < 0) return spot();
  const last = step === TOUR.length - 1;
  $("tour-text").textContent = `Step ${step + 1} of ${TOUR.length}. ${TOUR[step].text}`;
  $("tour-next").textContent = last ? "Close tour" : "Next";
  $("tour-close").hidden = last;
  if (TOUR[step].pick) $("system").value = TOUR[step].pick;
  render();
  const target = TOUR[step].target();
  if (target) target.scrollIntoView({ behavior: "smooth", block: step === 3 ? "start" : "center" });
}

$("system").addEventListener("change", render);
$("run").addEventListener("click", () => act("/api/check", $("run")));
$("reset").addEventListener("click", async () => {
  try {
    const next = await call("/api/reset", {});
    show(-1);
    $("system").value = next.systems[0].id;
    $("problem").hidden = true;
    fill(next);
    window.scrollTo({ top: 0 });
  } catch (error) {
    fail(error);
  }
});
$("tour-start").addEventListener("click", () => { if (state) show(0); });
$("tour-next").addEventListener("click", () => {
  const billing = state.systems.find((s) => s.id === "billing");
  // Step 2 needs the failed Billing check on screen, so Next runs it when the visitor did not.
  if (step === 0 && (!billing.result || billing.older)) {
    $("system").value = billing.id;
    render();
    $("run").click();
  } else show(step === TOUR.length - 1 ? -1 : step + 1);
});
$("tour-close").addEventListener("click", () => show(-1));

call("/api/state").then(fill).catch(fail);
