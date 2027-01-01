const $ = (id) => document.getElementById(id);
const el = (tag, attrs = {}, ...kids) => {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  node.append(...kids.filter((k) => k !== null && k !== undefined));
  return node;
};
const WORD = { go: "Can go", held: "Held", person: "A person decides" };
let state = null;

async function call(path, body) {
  $("error").textContent = "";
  const buttons = ["check", "approve", "reset", "choice"].map($);
  buttons.forEach((b) => { b.disabled = true; });  // one request at a time, in the order pressed
  try {
    const res = await fetch(path, body === undefined ? {} : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail);
    state = data;
    draw();
  } catch (err) {
    $("error").textContent = `That did not work. ${err.message || "Please try again."}`;
  } finally {
    buttons.forEach((b) => { b.disabled = false; });
  }
}

function facts(sheet) {
  const dot = (color) => el("span", { class: "swatch", style: `background:${color}`, "aria-hidden": "true" });
  const rows = [
    ["Fabric color", [dot(sheet.fabric.swatch), sheet.fabric.color], "key"],
    ["Legs", [dot(sheet.legs.swatch), sheet.legs.words], "key"],
    ["Seats", [`${sheet.seats}`], "key"],
    ["Size", [`${sheet.width_in} in wide, ${sheet.depth_in} in deep, ${sheet.height_in} in high`], "key"],
    ["Fabric", [`${sheet.fabric.material}, ${sheet.fabric.stain_test ? "stain-resistant, " + sheet.fabric.stain_test : "no stain test"}`], ""],
    ["Care", [sheet.care], ""],
    ["Made", [sheet.origin], ""],
  ];
  $("facts").replaceChildren(...rows.map(([name, value, cls]) =>
    el("div", { class: cls }, el("dt", {}, name), el("dd", {}, ...value))));
}

function ring(box, i) {
  const [l, t, r, b] = box;
  const w = Math.max(r - l, 0.07), h = Math.max(b - t, 0.09);
  const x = (l + r) / 2 - w / 2, y = (t + b) / 2 - h / 2;
  return el("span", { class: `ring ring${i}`, style: `left:${x * 100}%;top:${y * 100}%;width:${w * 100}%;height:${h * 100}%`, "aria-hidden": "true" });
}

function struck(text, reasons) {
  const spans = reasons.filter((r) => r.span).map((r) => r.span).sort((a, b) => a[0] - b[0]);
  const p = el("p", { class: "copy" });
  let at = 0;
  for (const [a, b] of spans) {
    if (a < at) continue;
    p.append(text.slice(at, a), el("s", {}, text.slice(a, b)));
    at = b;
  }
  p.append(text.slice(at));
  return p;
}

function swatches(reason) {
  const one = (color, label) => el("span", { class: "found" },
    el("span", { class: "swatch", style: `background:${color}`, "aria-hidden": "true" }), label);
  return el("p", { class: "pair" }, one(reason.found, "Found here"), one(reason.sheet, `Sheet: ${reason.sheet_name}`));
}

function recipe(r, id) {
  const text = r.lines.map((l) => l.text).join("\n");
  const button = el("button", { type: "button", class: "small" }, "Copy recipe");
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(text);
      button.textContent = "Copied";
    } catch {
      const area = el("textarea", { rows: "8", readonly: "" });
      area.value = text;
      button.replaceWith(area);
      area.select();
    }
  });
  const details = el("details", { "data-id": id }, el("summary", {}, "Make it again"),
    el("p", { class: "small-note" }, `Recipe: ${r.title}. Filled from the sheet as it stands. Marked lines answer the fault.`),
    el("ul", {}, ...r.lines.map((l) => el("li", l.marked ? { class: "marked" } : {}, l.marked ? el("mark", {}, l.text) : l.text))),
    button);
  return details;
}

function piece(p) {
  const res = p.result;
  const card = el("li", { class: `piece ${p.kind} ${res ? res.verdict : ""}` });
  let rings = [];
  if (res) rings = res.reasons.filter((r) => r.ring);
  if (p.kind === "picture") {
    card.append(el("figure", {}, el("img", { src: p.image, alt: p.alt, width: "1200", height: "900" }),
      ...rings.map((r, i) => ring(r.ring, i))));
  } else {
    card.append(res ? struck(p.text, res.reasons) : el("p", { class: "copy" }, p.text));
  }
  if (!res) return card;
  const word = res.approved ? "Approved" : res.came_down ? `Take down. ${WORD[res.verdict]}` : WORD[res.verdict];
  card.append(el("p", { class: "verdict" }, el("strong", {}, word)));
  for (const r of res.reasons) {
    card.append(el("p", { class: "why" }, r.text));
    if (r.found) card.append(swatches(r));
  }
  for (const n of res.notes) card.append(el("p", { class: "note" }, n));
  if (res.recipe) card.append(recipe(res.recipe, p.id));
  return card;
}

function draw() {
  const select = $("choice");
  select.replaceChildren(...Object.entries(state.sheets).map(([id, s]) => el("option", { value: id }, s.label)));
  select.value = state.selected;
  facts(state.sheets[state.selected]);
  const done = Boolean(state.checked);
  document.body.classList.toggle("checked", done);
  $("summary").textContent = done ? state.summary.main : "Six pictures and six texts, not yet checked.";
  $("change").textContent = done && state.summary.change ? state.summary.change : "";
  $("pieces").replaceChildren(...state.pieces.map(piece));
  const approve = $("approve");
  approve.hidden = !done || state.to_approve === 0;
  approve.textContent = `Approve ${state.to_approve === 1 ? "this" : "these"} ${state.to_approve}`;
  $("approval-note").textContent = !done ? "" : state.to_approve === 0
    ? `${state.approved} approved for the shop page. Nothing else is waiting for approval.`
    : `Nothing is released before you press it. Approved so far: ${state.approved}.`;
  $("errors").hidden = !done;
  if (done) {
    const names = { picture: "12 pictures, light taken out", plain: "12 pictures, plain file color", text: "12 texts" };
    $("scores").replaceChildren(...Object.entries(names).map(([key, name]) => {
      const s = state.scores[key];
      return el("tr", {}, el("th", { scope: "row" }, name), el("td", {}, `${s.wrong_let_through}`),
        el("td", {}, `${s.right_held}`), el("td", {}, `${s.to_a_person}`));
    }));
    const u = state.scores.plain.unsure_let_through;
    $("unsure").textContent = `Plain file color is the same check without the light step, with its own best limit. It let through ${u} picture${u === 1 ? "" : "s"} that only a person can judge.`;
  }
}

const TOUR = [
  "The product sheet is the truth: fabric color, legs, seats, size. The twelve pieces beside it were made by AI.",
  "Press Check against the product sheet. Held pieces move to the top, each with the fault in one sentence. Then you may approve the rest.",
  "Now change one line of the sheet, for example black metal legs, and check again. The pieces stay the same; only the truth changed.",
  "Open Make it again under a held piece to get its recipe, filled from the sheet. That is the end of the tour.",
];
let step = 0;
function tour(n) {
  step = n;
  $("tour").hidden = n >= TOUR.length || n < 0;
  if ($("tour").hidden) return;
  $("tour-text").textContent = `${n + 1} of ${TOUR.length}. ${TOUR[n]}`;
  $("tour-next").textContent = n === TOUR.length - 1 ? "Finish" : "Next";
}

$("tour-start").addEventListener("click", () => tour(0));
$("tour-next").addEventListener("click", () => tour(step + 1));
$("tour-close").addEventListener("click", () => tour(-1));
$("choice").addEventListener("change", (e) => {
  facts(state.sheets[e.target.value]);
  if (state.checked && state.checked !== e.target.value) {
    $("change").textContent = "The sheet changed. Check again to see which pieces move.";
  }
});
$("check").addEventListener("click", async () => {
  await call("/api/check", { sheet: $("choice").value });
  if (window.matchMedia("(max-width: 760px)").matches) $("answer").scrollIntoView({ behavior: "smooth" });
});
$("approve").addEventListener("click", () => call("/api/approve", {}));
$("reset").addEventListener("click", () => { tour(-1); call("/api/reset", {}); });
call("/api/state");
