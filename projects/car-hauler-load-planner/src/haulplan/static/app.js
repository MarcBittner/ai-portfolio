"use strict";
const $ = (id) => document.getElementById(id);
const SVG = "http://www.w3.org/2000/svg";
const PLAN = "Plan today's trucks";
let view = null;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function svg(tag, attrs = {}, text) {
  const node = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attrs)) node.setAttribute(name, value);
  if (text !== undefined) node.textContent = text;
  return node;
}

async function call(path, data) {
  const options = data === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data),
  };
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error("The server did not answer. Nothing was changed by this press. Try again.");
  }
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.message || "That did not work. Try again.");
  return body;
}

function notice(message) {
  $("notice").textContent = message;
  $("notice").hidden = !message;
}

const pounds = (n) => n.toLocaleString("en-US");
const list = (items) => items.length < 2 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items.at(-1)}`;

// Outlines drawn in a box 100 wide and 100 high, front of the car to the left.
const OUTLINE = {
  "car": "M2 80 L3 60 L22 52 L36 22 L64 22 L80 52 L97 58 L98 80 Z",
  "SUV": "M2 80 L3 52 L20 46 L32 12 L88 12 L97 46 L98 80 Z",
  "pickup": "M2 80 L3 48 L18 42 L28 10 L52 10 L56 48 L98 48 L98 80 Z",
  "van": "M2 80 L3 45 L14 6 L97 6 L98 80 Z",
};
const STOP = { A: ["#d7e8fb", "#0b5cad"], B: ["#fde7c2", "#8a5200"], C: ["#eadcf5", "#6b2d8f"] };

const outline = (kind) => kind.includes("pickup") ? OUTLINE.pickup : kind.includes("SUV") ? OUTLINE.SUV
  : kind.includes("van") ? OUTLINE.van : OUTLINE.car;
const SIZE = {
  "small car": [96, 38], "family car": [110, 38], "small SUV": [104, 46], "large SUV": [116, 52], "pickup": [134, 54],
  "van": [118, 56], "tall van": [118, 66], "electric SUV": [108, 45], "electric pickup": [134, 54],
};

function drawing(load) {
  const root = svg("svg", { viewBox: "0 0 760 282", role: "img", "aria-label": `Side view of truck ${load.truck}` });
  root.append(svg("title", {}, `Side view of truck ${load.truck}. Front of the truck to the left.`));
  // Deck lines, cab and wheels.
  for (const d of ["M8 100 H752", "M158 210 H752", "M12 210 V162 Q14 140 44 138 H100 L112 172 H150 V210 Z"]) {
    root.append(svg("path", { d, stroke: "#52606d", "stroke-width": 4, fill: d.endsWith("Z") ? "#dde2e8" : "none" }));
  }
  for (const x of [56, 190, 236, 662, 708]) {
    root.append(svg("circle", { cx: x, cy: 227, r: 16, fill: "#16202a" }),
      svg("circle", { cx: x, cy: 227, r: 6, fill: "#cfd6dd" }));
  }
  root.append(svg("text", { x: 14, y: 130, "font-size": 12, fill: "#4d5966" }, "front of truck"),
    svg("text", { x: 750, y: 278, "font-size": 12, fill: "#4d5966", "text-anchor": "end" }, "cars drive off here →"));
  for (const spot of load.places) {
    const left = spot.deck === "top" ? 10 + (spot.place - 1) * 150 : 160 + (spot.place - 6) * 150;
    const base = spot.deck === "top" ? 98 : 208;
    const car = spot.car;
    const group = svg("g");
    const textY = spot.deck === "top" ? 114 : 259;
    group.append(svg("text", { x: left + 2, y: base - 74, "font-size": 13, "font-weight": 700, fill: "#16202a" },
      `${spot.place}`));
    if (!car) {
      group.append(svg("rect", { x: left + 14, y: base - 46, width: 116, height: 44, rx: 8, fill: "none",
        stroke: "#8a949f", "stroke-dasharray": "5 5" }),
      svg("text", { x: left + 72, y: base - 20, "font-size": 12, fill: "#4d5966", "text-anchor": "middle" }, "empty"));
    } else {
      const [width, height] = SIZE[car.kind];
      const [fill, line] = STOP[car.stop];
      const x = left + (146 - width) / 2;
      const marked = car.moved || car.added;
      group.append(svg("path", { d: outline(car.kind), fill, stroke: line, "stroke-width": marked ? 4 : 1.8,
        "vector-effect": "non-scaling-stroke", "stroke-dasharray": marked ? "7 3" : "none",
        transform: `translate(${x} ${base - height}) scale(${width / 100} ${height / 100})` }));
      for (const at of [0.2, 0.8]) {
        group.append(svg("circle", { cx: x + width * at, cy: base - height * 0.16, r: 8, fill: "#16202a" }));
      }
      group.append(
        svg("text", { x: x + width / 2, y: base - height * 0.36, "font-size": 18, "font-weight": 800, fill: line,
          "text-anchor": "middle" }, car.stop),
        svg("text", { x: left + 73, y: textY, "font-size": 12, "text-anchor": "middle", fill: "#16202a" },
          `${car.stop} · ${car.kind} · ${car.dealer}`));
      if (marked) {
        group.append(svg("text", { x: left + 144, y: base - 74, "font-size": 12, "font-weight": 700,
          fill: "#a1261b", "text-anchor": "end" }, car.added ? "added" : "moved"));
      }
      group.append(svg("title", {}, `Place ${spot.place}: car ${car.stock}, ${car.kind}, Dealer ${car.dealer}, `
        + `promised for ${car.promised}`));
    }
    root.append(group);
  }
  return root;
}

function loadPanel(load) {
  const panel = el("div", null, "load");
  const box = el("div", null, "drawing");
  panel.append(el("p", "Slide the picture sideways to see all nine places.", "small swipe"));
  box.append(drawing(load));
  panel.append(box,
    el("p", `Whole weight: ${pounds(load.weight.is)} of ${pounds(load.weight.limit)} pounds.`),
    el("p", "Weight on each set of axles, in pounds: " + load.axles.map(
      (a) => `${a.name} ${pounds(a.is)} of ${pounds(a.limit)}`).join(" · ") + "."),
    el("p", "Who unloads when: " + load.stops.map((s) => `${s.stop}, Dealer ${s.dealer}, about ${s.arrives}, `
      + `place${s.places.length > 1 ? "s" : ""} ${list(s.places)}`).join("; ") + "."),
    el("p", load.checked, "small"));
  return panel;
}

async function openTruck(row, item, number) {
  const open = item.querySelector(".load");
  if (open) {
    open.remove();
    row.setAttribute("aria-expanded", "false");
    return;
  }
  row.disabled = true;
  try {
    const load = await call("/api/truck", { choice: view.choice, truck: number });
    item.append(loadPanel(load));
    row.setAttribute("aria-expanded", "true");
    if (!$("tour").hidden) row.scrollIntoView({ block: "start" });
  } catch (error) {
    notice(error.message);
  }
  row.disabled = false;
}

function truckRow(truck) {
  const item = el("li");
  const row = el("button", null, "row");
  row.type = "button";
  row.setAttribute("aria-expanded", "false");
  row.append(el("b", `Truck ${truck.truck}`), el("span", `${truck.way}: ${truck.dealers.join(", ")}`),
    el("span", `${truck.cars} cars`), el("span", `last dealer ${truck.arrives}`), el("span", "✓ fits", "ok"));
  if (view.answer && view.answer.truck === truck.truck) row.append(el("span", "new today", "changed"));
  row.onclick = () => openTruck(row, item, truck.truck);
  item.append(row);
  return item;
}

function showPlan() {
  $("result").hidden = false;
  $("stale").hidden = true;
  $("headline").textContent = view.headline;
  $("answer").hidden = !view.answer;
  if (view.answer) {
    $("answer").textContent = view.answer.text;
    $("answer").className = view.answer.fits ? "answer" : "answer no";
  }
  $("late-why").textContent = view.late_why;
  $("best").textContent = view.best;
  $("trucks").replaceChildren(...view.trucks.map(truckRow));
  $("idle").replaceChildren(...view.idle.map((line) => el("p", line, "small")));
  $("sheets").replaceChildren();
  $("approve").disabled = false;
}

async function countPractice() {
  try {
    const p = await call("/api/practice");
    $("count").textContent = `${p.days} practice days: ${p.late} cars late, the usual way ${p.usual_late}. `
      + `On ${p.no_better} days this planner was no better. Of ${p.loads} loads that looked fine by counting cars, `
      + `${p.refused} did not fit in any order.`;
  } catch (error) {
    $("count").textContent = error.message;
  }
}

async function plan() {
  notice("");
  $("plan").disabled = true;
  $("plan").textContent = "Planning…";
  try {
    view = await call("/api/plan", { choice: $("choice").value });
    showPlan();
    countPractice();
    if ($("tour").hidden) $("headline").scrollIntoView({ block: "nearest" });
    else $(view.answer ? "answer" : "headline").scrollIntoView({ block: "start" });
  } catch (error) {
    notice(error.message);
  }
  $("plan").disabled = false;
  $("plan").textContent = PLAN;
}

async function approve() {
  notice("");
  $("approve").disabled = true;
  try {
    const answer = await call("/api/approve", { choice: view.choice, number: view.number,
      trucks: view.trucks.map((t) => ({ truck: t.truck, places: t.places })) });
    $("sheets").replaceChildren(el("li", "Approved. One load sheet a truck. Nothing is sent to anyone."),
      ...answer.sheets.map((sheet) => {
        const item = el("li");
        const link = el("a", `Download load sheet, truck ${sheet.truck} (CSV)`);
        link.href = URL.createObjectURL(new Blob([sheet.csv], { type: "text/csv" }));
        link.download = sheet.file;
        item.append(link);
        return item;
      }));
  } catch (error) {
    notice(error.message);
    $("approve").disabled = false;
  }
}

async function start() {
  const yard = await call("/api/yard");
  $("facts").textContent = `In: ${yard.cars} cars ready in the yard on ${yard.date}, and ${yard.trucks} trucks with `
    + "nine places each. Out: a load for each truck.";
  $("choice").replaceChildren(...yard.choices.map((c) => {
    const option = el("option", c.label);
    option.value = c.key;
    return option;
  }));
  $("yard").replaceChildren(...yard.list.map((car) => {
    const line = el("tr");
    const note = car.hold ? "on hold" : car.open ? "" : "dealer takes nothing today";
    line.append(...[car.stock, car.kind, `${car.dealer} (${car.direction})`, car.promised, car.days, note]
      .map((value) => el("td", value)));
    return line;
  }));
}

const TOUR = [
  ["plan", `1 of 4. Press ${PLAN}. You get one load for each truck.`],
  ["trucks", "2 of 4. Press a truck to see where each car stands. Same letter and color, same dealer."],
  ["choice", `3 of 4. Choose the electric pickup and press ${PLAN} again. The answer says why not.`],
  ["count", "4 of 4. Read the practice days: this planner against the usual way of filling a truck."],
];
let step = -1;

function tour(next) {
  document.querySelector(".pointed")?.classList.remove("pointed");
  step = next;
  $("tour").hidden = step < 0 || step >= TOUR.length;
  document.body.classList.toggle("touring", !$("tour").hidden);
  if ($("tour").hidden) return;
  const [id, text] = TOUR[step];
  const target = $(id);
  const there = target.offsetParent !== null;
  $("tour-text").textContent = there ? text : `${text} Press ${PLAN} first.`;
  $("tour-next").textContent = step === TOUR.length - 1 ? "Close" : "Next";
  if (there) {
    target.classList.add("pointed");
    target.scrollIntoView({ block: id === "trucks" ? "start" : "center" });
  }
}

$("plan").onclick = plan;
$("approve").onclick = approve;
$("choice").onchange = () => {
  if (!view) return;
  const changed = $("choice").value !== view.choice;
  $("stale").hidden = !changed;
  $("approve").disabled = changed;
  if (changed) $("sheets").replaceChildren();
};
$("reset").onclick = async () => {
  try {
    await call("/api/reset", {});
  } catch (error) {
    notice(error.message);
    return;
  }
  view = null;
  tour(-1);
  notice("");
  $("result").hidden = true;
  $("yard-box").open = false;
  $("choice").value = "none";
  window.scrollTo(0, 0);
};
$("tour-start").onclick = () => tour(0);
$("tour-next").onclick = () => tour(step + 1);
start().catch((error) => notice(error.message));
