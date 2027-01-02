const $ = (id) => document.getElementById(id);
let before = null; // the visitor's forecast before this one
let shown = null;

const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const number = (n) => n.toLocaleString("en-US");
const one = (n) => n.toFixed(1);
const dayName = (iso) => new Date(iso + "T12:00:00").toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric" });
const table = (head, rows) => {
  const box = el("div", undefined, "box");
  const t = el("table");
  const top = t.createTHead().insertRow();
  head.forEach((h) => top.append(el("th", h)));
  const body = t.createTBody();
  rows.forEach((row) => { const tr = body.insertRow(); row.forEach((c) => tr.append(el("td", String(c)))); });
  box.append(t);
  return box;
};

async function forecast(way) {
  $("go").disabled = true;
  $("go").textContent = "Working…";
  $("error").hidden = true;
  try {
    const res = await fetch("/api/forecast", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ way }) });
    if (!res.ok) throw new Error(res.status);
    const got = await res.json();
    before = shown && shown.way !== got.way ? shown : before;
    shown = got;
    draw(got);
    return true;
  } catch {
    $("error").textContent = "The forecast did not come back. Press the button to try again.";
    $("error").hidden = false;
    return false;
  } finally {
    $("go").disabled = false;
    $("go").textContent = "Make tomorrow's forecast";
  }
}

function draw(r) {
  $("total").textContent = `Tomorrow, all 12 shops: ${number(r.total)} loaves (way ${r.way}).`;
  if (before && before.way !== r.way) {
    const d = r.total - before.total;
    $("difference").textContent = d === 0 ? `The same total as with way ${before.way}.` : `${number(Math.abs(d))} loaves ${d > 0 ? "more" : "fewer"} than with way ${before.way}.`;
  } else {
    $("difference").textContent = "Choose another way and press again to see the difference.";
  }
  $("shops").replaceChildren(...r.troubled.map((name) => {
    const tr = el("tr");
    const cell = el("td");
    const open = el("button", name);
    open.type = "button";
    open.dataset.shop = name;
    open.addEventListener("click", () => openShop(name));
    cell.append(open);
    tr.append(cell, el("td", number(r.shops[name].loaves)), el("td", `${r.shops[name].complete_days} of ${r.shops[name].days}`));
    return tr;
  }));
  const rest = Object.entries(r.shops).filter(([name]) => !r.troubled.includes(name));
  $("others").textContent = `Press a shop to see its broken lines. The other ${rest.length} shops have none: ${number(rest.reduce((sum, [, s]) => sum + s.loaves, 0))} loaves, the same in all three ways.`;
  drawCount(r.check);
  drawFold(r.check);
  $("lines").hidden = true;
  $("result").hidden = false;
}

function compare(off) {
  const word = (other, name) => {
    const d = Number(one(off[other])) - Number(one(off.C));
    if (Math.abs(d) < 0.5) return `hardly differs from ${name}`;
    return d > 0 ? `is closer than ${name} by ${one(d)} loaves a shop` : `is further off than ${name} by ${one(-d)} loaves a shop`;
  };
  return `Here the AI way (C) ${word("B", "marking the day as not known (B)")}, and ${word("A", "simply leaving the lines out (A)")}.`;
}

function drawCount(c) {
  const b = c.both;
  $("count").replaceChildren(
    el("p", `Checked on ${b.shops} other made-up shops with known right answers: loaves off per shop, A ${one(b.off.A)}, B ${one(b.off.B)}, C ${one(b.off.C)}. Wrong repairs used: ${b.wrong} of ${b.used}.`),
    el("p", compare(b.off)),
    el("p", `With no AI at all, a list of the known kinds of damage settles ${b.alone} of the ${b.lines} broken lines (${b.alone_wrong} wrongly); the AI way settles ${b.used}.`),
    el("p", "Loaves off: how far a shop's forecast is from the one the same model gives when its files are whole.", "small"),
  );
}

function openShop(name) {
  const box = $("lines");
  const title = el("h2", `${name}: the broken lines`);
  const note = el("p", shown.way === "C" ? "In way C a line is used only when its whole day is proven." : `Way ${shown.way} does not use the AI's reading. It is shown so you can judge it.`, "small");
  box.replaceChildren(title, note, ...shown.lines[name].map((line) => {
    const item = el("div", undefined, "line");
    const verdict = el("p");
    verdict.append(el("span", line.proven ? (line.used ? "Proven and used. " : "Provable, not used in this way. ") : "Not proven. ", line.proven ? "yes" : "no"), line.proof);
    item.append(el("h3", `File of ${dayName(line.day)}`), el("code", line.text), el("p", `Held because: ${line.held}`), el("p", `The AI read: ${line.read}`), verdict);
    return item;
  }));
  box.hidden = false;
  box.scrollIntoView({ behavior: "smooth", block: "start" });
}

function drawFold(c) {
  const [one_, two] = [c.sets.check1, c.sets.check2];
  const names = { A: "A. Leave them out", B: "B. Mark the day as not known", C: "C. AI, only what is proven", trusted: "Every AI reading, without proof", alone: "No AI: the damage list's only possible reading" };
  const ways = Object.keys(names).map((w) => [names[w], one(one_.ways[w].off), one(two.ways[w].off), one((one_.ways[w].to_sold + two.ways[w].to_sold) / 2)]);
  ways.push(["Files with nothing broken", "0.0", "0.0", one((one_.whole_to_sold + two.whole_to_sold) / 2)]);
  const kinds = Object.entries(c.kind_names).map(([k, name]) => {
    const a = one_.kinds[k], b = two.kinds[k];
    return [name, `${a.proven} / ${b.proven}`, `${a.open} / ${b.open}`, `${a.wrong} / ${b.wrong}`];
  });
  const folds = c.fit.folds.map((f) => [`${f.from} to ${f.to}`, one(f.model), one(f.last_week)]);
  const wins = c.fit.folds.every((f) => f.model < f.last_week);
  $("fold").replaceChildren(
    el("h3", "Each way, per shop"),
    table(["Way", "Loaves off, set 1", "Loaves off, set 2", "Distance to what was sold next day"], ways),
    el("p", "Set 1 and set 2 are 15 shops each, from two seeds. The held and proof rules were written before either set was first run. The one later change, a size limit on the search, moved no count. The same author wrote the damage and the list of damage kinds, so a real till could break lines in ways this list does not know.", "small"),
    el("h3", "Broken lines by kind of damage (set 1 / set 2)"),
    table(["Kind of damage", "Proven", "Left open", "Used wrongly"], kinds),
    el("h3", "The model on later dates it had not seen"),
    table(["Tested on", "Model, loaves off per bread and day", "Same weekday last week"], folds),
    el("p", `${wins ? "The model beat the plain rule in every period." : "The plain rule was as good or better in at least one period."} TimeSeriesSplit over dates, never a random split. ${number(c.fit.rows)} training rows, ending ${c.fit.to}, before the till update.`, "small"),
    el("p", "Words for the engineer: a held line is a quarantined row, the closing total is a control total, and \"not known\" is NaN in the features. The model is scikit-learn's HistGradientBoostingRegressor (gradient boosting); its features are weekday, the same weekday 1, 2 and 3 weeks back, yesterday, the mean of the known days among the last 7 (empty under 4), and a price offer. A mean over known days can lean low when the unknown days are the busy ones.", "small"),
  );
}

// The tour: four steps, the last one closes it.
const steps = [
  ["Step 1 of 4. Some lines are broken. The usual way is to leave them out. Next makes that forecast.", "#ways", async () => { document.querySelector('input[value="A"]').checked = true; return forecast("A"); }],
  ["Step 2 of 4. Now let the AI read them, and use only what the closing total proves. Next makes that forecast.", "#result", async () => { document.querySelector('input[value="C"]').checked = true; return forecast("C"); }],
  ["Step 3 of 4. Next opens one shop: see which lines are proven, and why others stay open.", "#shops", async () => { openShop(shown.troubled[2]); return true; }],
  ["Step 4 of 4. The box under the table says how far off each way was on 30 other shops, also where the AI way is no better.", "#count", async () => true],
];
let step = -1;

function showStep(i) {
  step = i;
  document.querySelectorAll(".mark").forEach((n) => n.classList.remove("mark"));
  $("tour").hidden = i < 0;
  document.body.classList.toggle("touring", i >= 0);
  if (i < 0) return;
  const [text, target] = steps[i];
  $("tour-text").textContent = text;
  $("tour-next").textContent = i === steps.length - 1 ? "Close" : "Next";
  $("tour-stop").hidden = i === steps.length - 1;
  const node = document.querySelector(target);
  if (node && node.offsetParent) {
    node.classList.add("mark");
    if (i > 0) node.scrollIntoView({ behavior: "smooth", block: "start" });
  }
}

$("tour-start").addEventListener("click", () => { window.scrollTo({ top: 0 }); showStep(0); });
$("tour-stop").addEventListener("click", () => showStep(-1));
$("tour-next").addEventListener("click", async () => {
  $("tour-next").disabled = true;
  const done = await steps[step][2]();
  $("tour-next").disabled = false;
  if (done) showStep(step === steps.length - 1 ? -1 : step + 1);
});
$("form").addEventListener("submit", (e) => {
  e.preventDefault();
  forecast(new FormData(e.target).get("way"));
});
$("reset").addEventListener("click", () => {
  before = shown = null;
  showStep(-1);
  $("form").reset();
  $("result").hidden = true;
  $("error").hidden = true;
  $("how").open = false;
  window.scrollTo({ top: 0 });
});
