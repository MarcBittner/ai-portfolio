"use strict";
const $ = (id) => document.getElementById(id);
const DAY = 86400000;
const SPAN = 70;
let planned = null;
let stop = -1;
let asked = 0;

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key === "class") node.className = value;
    else if (key === "style") node.style.cssText = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value);
  }
  node.append(...children.filter((c) => c !== "" && c !== false));
  return node;
}

const utc = (iso) => Date.parse(iso + "T00:00:00Z");
const dayText = (iso) => new Date(utc(iso)).toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric", timeZone: "UTC" }).replace(",", "");

async function get(path) {
  const reply = await fetch(path);
  if (!reply.ok) throw new Error("the server answered " + reply.status);
  return reply.json();
}

function fail(error) {
  $("error").textContent = "That did not work (" + error.message + "). Press the button again.";
  $("error").hidden = false;
}

function draw(data, rows) {
  const first = utc(data.today);
  const at = (iso, extra = 0) => ((utc(iso) - first) / DAY + extra) / SPAN * 100;
  const clash = new Set(rows ? [] : data.collisions.flatMap((c) => c.releases));
  const chart = $("chart");
  const weeks = Array.from({ length: 10 }, (_, i) => el("span", {}, i % 2 ? "" : dayText(new Date(first + i * 7 * DAY).toISOString().slice(0, 10)).slice(4)));
  chart.replaceChildren(el("div", { class: "axis" }, ...weeks));
  for (const release of rows || data.releases) {
    const bar = release.bar;
    const track = el("div", { class: "track", "aria-hidden": "true" });
    const old = data.releases.find((r) => r.key === release.key);
    if (bar.start && at(bar.start) < 100) {
      const width = Math.min(at(bar.end, 1), 100) - at(bar.start);
      track.append(el("span", { class: "bar" + (clash.has(release.key) ? " clash" : ""), style: `left:${at(bar.start)}%;width:${width}%` }));
    }
    if (rows && release.moved) {
      track.append(el("span", { class: "go", style: `left:${at(release.old, 0.5)}%;background:var(--old)`, title: "old night" }));
    }
    if (at(bar.go) < 100) track.append(el("span", { class: "go", style: `left:${at(bar.go, 0.5)}%` }));
    else track.append(el("span", { class: "beyond" }, "live " + dayText(bar.go) + " →"));
    const when = rows ? release.new : old.old;
    chart.append(el("div", { class: "line" },
      el("div", { class: "who" }, release.name, clash.has(release.key) ? el("span", { class: "tag" }, "⚠ collision") : ""),
      track,
      el("div", { class: "when" }, "live " + dayText(when))));
  }
  $("collisions").replaceChildren(...(rows ? [] : data.collisions.map((c) => el("li", {}, c.text))));
  $("overrun").textContent = rows ? "" : data.releases.filter((r) => r.bar.end && r.bar.end >= r.bar.go)
    .map((r) => `${r.name} is still booked to go live ${r.old_text}, but its test can now only end ${dayText(r.bar.end)}.`).join(" ");
  $("caltitle").textContent = rows ? "The new calendar" : data.collisions.length
    ? `The calendar as booked: ${data.collisions.length} collision${data.collisions.length > 1 ? "s" : ""}`
    : "The calendar as booked: no collision";
  $("legend").textContent = "Bar: days on the shared test system, which holds one release at a time. Diamond: the night it goes live. No bar: already tested."
    + (rows ? " Pale diamond: the old night." : "");
}

function detail(row) {
  const body = el("div", { class: "body", hidden: "" });
  body.append(el("h3", {}, "Message to the client"));
  if (row.message) {
    const text = el("pre", {}, row.message);
    const button = el("button", { type: "button", class: "copy", onclick: async () => {
      try {
        await navigator.clipboard.writeText(row.message);
        button.textContent = "Copied. Nothing was sent.";
      } catch {
        getSelection().selectAllChildren(text);
        button.textContent = "Selected: copy it with your keys";
      }
    } }, "Copy the message");
    body.append(text, button);
  } else {
    body.append(el("p", {}, row.no_message));
  }
  if (row.checks.length) {
    body.append(el("h3", {}, "What a go needs"));
    const table = el("table", {}, el("tr", {}, el("th", {}, "Needed"), el("th", {}, "Now"), el("th", {}, "Detail and source")));
    for (const check of row.checks) {
      table.append(el("tr", { class: check.state === "fails" ? "fails" : "" },
        el("td", {}, check.label), el("td", {}, check.state),
        el("td", {}, check.note, el("br"), el("small", {}, check.source))));
    }
    body.append(el("div", { class: "scroll" }, table));
  }
  if (row.state === "no-go") {
    body.append(el("p", { class: "decide" }, el("b", {}, `The answer can still change until ${row.decide_by} without moving the date. `), row.if_not));
  }
  return body;
}

function stateClass(state) {
  return { go: "go-ok", "no-go": "no-go", live: "live" }[state] || "not";
}

function showRows(data) {
  $("rows").replaceChildren(...data.rows.map((row) => {
    const body = detail(row);
    const head = el("button", { type: "button", class: "head", "aria-expanded": "false", onclick: () => open(row.key) },
      el("span", {}, el("b", {}, row.name), el("small", {}, "client " + row.client)),
      el("span", { class: "dates" }, el("small", {}, "old " + row.old_text),
        el("b", { class: row.moved ? "moved" : "" }, "new " + row.new_text),
        row.missed_days ? el("small", {}, `${row.missed_days} days after contract date ${row.contract_text}`) : ""),
      el("span", { class: "why" }, row.reason),
      el("span", { class: "state " + stateClass(row.state) }, row.state));
    const item = el("div", { class: "item" }, head, body);
    item.dataset.key = row.key;
    return item;
  }));
}

function open(key, always = false) {
  for (const item of $("rows").children) {
    const body = item.querySelector(".body");
    const show = item.dataset.key === key && (always || body.hidden);
    body.hidden = !show;
    item.querySelector(".head").setAttribute("aria-expanded", String(show));
  }
}

async function showBooked() {
  const ticket = ++asked;
  const late = $("late").value;
  planned = null;
  $("result").hidden = true;
  $("error").hidden = true;
  try {
    const data = await get("/api/calendar?late=" + late);
    if (ticket !== asked) return;
    $("change").textContent = data.shared_change;
    draw(data);
  } catch (error) {
    fail(error);
  }
}

async function planAgain() {
  const ticket = ++asked;
  const late = $("late").value;
  $("plan").disabled = true;
  $("error").hidden = true;
  try {
    const data = await get("/api/plan?late=" + late);
    if (ticket !== asked) return;
    planned = data;
    $("headline").textContent = data.headline;
    $("byhand").textContent = data.by_hand ? data.by_hand.text : "";
    showRows(data);
    draw(data, data.rows);
    $("excel").href = "/api/plan.xlsx?late=" + late;
    $("timing").textContent = `Planned in ${data.planning_ms} ms; ${data.orders} possible orders on the test system.`;
    $("result").hidden = false;
    $("result").scrollIntoView({ block: "start" });
  } catch (error) {
    fail(error);
  } finally {
    $("plan").disabled = false;
  }
}

const STOPS = [
  { text: "1 of 4. The change is two weeks late. The calendar as booked now has two collisions, marked in words below the title.", target: () => $("calendar") },
  { text: "2 of 4. All six releases are planned again together. The sentence on top says what moves.", target: () => $("headline"), before: planAgain },
  { text: "3 of 4. Claims may not go live: installing, checking and going back takes longer than its night. See the sum in the red line.", key: "CLM-72", target: () => document.querySelector('[data-key="CLM-72"] tr.fails') },
  { text: "4 of 4. This is all the Cedar client hears: its own dates, its own reasons. Next, set the change to four weeks late and plan again.", key: "ELG-80", target: () => document.querySelector('[data-key="ELG-80"] pre') },
];

async function showStop(index) {
  stop = index;
  const step = STOPS[index];
  $("tournext").disabled = true;
  if (step.before) await step.before();
  if (step.key) {
    if (!planned) await planAgain();
    open(step.key, true);
  }
  if (stop !== index) return;
  $("tournext").disabled = false;
  document.querySelectorAll(".mark").forEach((n) => n.classList.remove("mark"));
  $("tourtext").textContent = step.text;
  $("tournext").textContent = index === STOPS.length - 1 ? "Close the tour" : "Next";
  $("tourclose").hidden = index === STOPS.length - 1;
  $("tourbox").hidden = false;
  const target = step.target();
  if (target) {
    target.classList.add("mark");
    target.scrollIntoView({ block: index === 2 ? "center" : "start" });
  }
}

function endTour() {
  stop = -1;
  $("tourbox").hidden = true;
  document.querySelectorAll(".mark").forEach((n) => n.classList.remove("mark"));
}

$("plan").addEventListener("click", planAgain);
$("late").addEventListener("change", () => {
  endTour();
  showBooked();
});
$("tour").addEventListener("click", async () => {
  $("late").value = "2";
  await showBooked();
  showStop(0);
});
$("tournext").addEventListener("click", () => (stop === STOPS.length - 1 ? endTour() : showStop(stop + 1)));
$("tourclose").addEventListener("click", endTour);
$("reset").addEventListener("click", async () => {
  endTour();
  $("late").value = "2";
  document.querySelectorAll("details").forEach((d) => (d.open = false));
  await showBooked();
  scrollTo(0, 0);
});

async function fillMore() {
  const first = await get("/api/plan?late=0");
  $("rules").replaceChildren(...first.rules.map((r) => el("li", {}, r.replace(/^(Then |If still equal: )/, "").replace(/^./, (c) => c.toUpperCase()))));
  const { kinds } = await get("/api/comparison");
  const head = el("tr", {}, ...["Kind of trouble", "Same dates both ways", "Contract days missed: this / one by one", "Releases moved: this / one by one", "No date missed: this / one by one"].map((t) => el("th", {}, t)));
  const lines = Object.entries(kinds).map(([name, k]) => {
    const pair = (field) => `${k.planner[field]} / ${k.one_by_one[field]}`;
    return el("tr", {}, el("td", {}, name), el("td", {}, `${k.same_dates} of ${k.calendars}`), el("td", {}, pair("contract_days_missed")), el("td", {}, pair("releases_moved")), el("td", {}, pair("calendars_with_no_date_missed")));
  });
  $("compare").replaceChildren(head, ...lines);
  const all = Object.values(kinds);
  const sum = (pick) => all.reduce((total, k) => total + pick(k), 0);
  $("comparenote").textContent = `In ${sum((k) => k.same_dates)} of ${sum((k) => k.calendars)} calendars both give the same dates. Trying every order keeps all contract dates in only ${sum((k) => k.planner.calendars_with_no_date_missed) - sum((k) => k.one_by_one.calendars_with_no_date_missed)} more calendars than one by one: a small gain there.`;
}

showBooked();
fillMore().catch(fail);
