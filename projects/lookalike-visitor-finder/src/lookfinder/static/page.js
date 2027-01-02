const $ = (id) => document.getElementById(id);
const NAMES = { count: "Simple count", model: "Trained model" };
const DAY = (d) => `day ${d}`;
let results;
let run = 0;

const el = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
};
const known = () => document.querySelector("input[name=known]:checked").value;
const asked = () => ({ visitor: Number($("visitor").value), known: known() });
const many = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

async function get(url, body) {
  const options = body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : {};
  const reply = await fetch(url, options);
  if (!reply.ok) throw new Error();
  return reply.json();
}

const fail = () => {
  $("error").textContent = "That did not work. Press the button again.";
  $("error").hidden = false;
};

async function showPages() {
  const { visitor, known: amount } = asked();
  const data = await get(`/api/visitor?visitor=${visitor}&known=${amount}`);
  $("read-title").textContent = amount === "all" || data.pages.length === data.read
    ? `All ${many(data.read, "page")} this visitor read, in six weeks (day 42 is the latest)`
    : `The last ${data.pages.length} of ${many(data.read, "page")} this visitor read in six weeks (day 42 is the latest)`;
  $("did").textContent = `In the week after, this visitor did this: ${data.did.join(", ")}. Neither method sees this.`;
  $("pages").replaceChildren(...[...data.pages].reverse().map((p) =>
    el("li", {}, el("span", { className: "small" }, DAY(p.day)), `${p.title} `, el("span", { className: "small" }, p.site))));
}

function verdict(data) {
  const c = data.lists.count.found;
  const m = data.lists.model.found;
  if (c === m) return `Use the simple count for this visitor: both found ${c} of 10, and counting is cheaper`;
  return data.use === "count"
    ? `Use the simple count for this visitor: it found ${c} of 10, the trained model ${m}`
    : `Use the trained model for this visitor: it found ${m} of 10, the simple count ${c}`;
}

function general(g, amount, rare) {
  const who = rare ? "who read rare hobby pages, all pages known"
    : amount === "all" ? "with all pages known" : `with ${amount} pages known`;
  const end = g.verdict === "same" ? "No real difference: take the simple count, it is cheaper."
    : g.verdict === "count" ? "The simple count is better here." : "The trained model is better here.";
  return `Over ${g.visitors} visitors ${who}: simple count ${g.count.toFixed(1)} of 10, trained model ${g.model.toFixed(1)}, ` +
    `picking at random ${g.random.toFixed(1)}. ${end}`;
}

function list(method, data, question) {
  const rows = data.visitors.map((v) => {
    const button = el("button", { className: "row" },
      el("b", {}, `Visitor ${v.number}`),
      el("span", { className: "did" }, v.did.length ? v.did.join(", ") : "did none of the twelve"),
      el("span", { className: "tag" }, v.same ? "same" : "not the same"));
    const li = el("li", { className: v.same ? "same" : "" }, button);
    button.setAttribute("aria-expanded", "false");
    button.onclick = () => why(li, button, { ...question, method, neighbour: v.number }).catch(fail);
    return li;
  });
  $(`list-${method}`).replaceChildren(
    el("h3", {}, `${NAMES[method]}: ${data.found} of 10`), el("ol", {}, ...rows));
}

async function why(li, button, question) {
  const open = li.querySelector(".why");
  document.querySelectorAll(".why").forEach((n) => n.remove());
  document.querySelectorAll(".row").forEach((n) => n.setAttribute("aria-expanded", "false"));
  if (open) return;
  const data = await get("/api/why", question);
  const box = el("div", { className: "why" });
  if (!data.pages.length) {
    box.append("No single page made these two alike: leaving any one out does not lower the closeness.");
  } else {
    box.append(`Closeness ${data.closeness.toFixed(2)} (1 is identical). These pages of the chosen visitor count most:`,
      el("ul", {}, ...data.pages.map((p) =>
        el("li", {}, `${p.title} (${p.site}, ${DAY(p.day)}): without it, ${p.drop.toFixed(2)} lower`))),
      data.without === null ? "These are all the pages known."
        : `Without ${data.pages.length === 1 ? "it" : "all of them"}: ${data.without.toFixed(2)}.`);
  }
  button.setAttribute("aria-expanded", "true");
  li.append(box);
}

async function find() {
  const question = asked();
  const mine = ++run;
  $("go").disabled = true;
  $("error").hidden = true;
  try {
    const data = await get("/api/find", question);
    if (mine !== run) return;
    $("verdict").textContent = verdict(data);
    $("general").textContent = general(data.general, question.known, data.rare);
    const same = data.rule === data.use || data.lists.count.found === data.lists.model.found;
    $("rule").textContent = `A rule set on other visitors, before seeing what this one did, ` +
      `picks the ${NAMES[data.rule].toLowerCase()}${same ? "." : ", which was the wrong pick this time."}`;
    list("count", data.lists.count, question);
    list("model", data.lists.model, question);
    $("answer").hidden = false;
  } catch {
    fail();
  } finally {
    $("go").disabled = false;
  }
}

function changed() {
  run += 1;
  $("answer").hidden = true;
  $("error").hidden = true;
  showPages().catch(fail);
}

function reset() {
  endTour();
  $("visitor").value = "1";
  document.querySelector('input[name=known][value="3"]').checked = true;
  $("how").open = false;
  changed();
  window.scrollTo(0, 0);
}

const STEPS = [
  ["go", "Press the button. Two methods each find the ten visitors most like this one."],
  ["verdict", "This says which method found more people who then did the same thing. Below it: how both do over many visitors."],
  ["list-count", "Press any visitor in a list to see which pages made the two alike."],
  ["ask", "Change how much is known, press the button again, and watch the answer move."],
];
let at = -1;

function endTour() {
  at = -1;
  $("tour").hidden = true;
  document.querySelectorAll(".marked").forEach((n) => n.classList.remove("marked"));
}

async function step(n) {
  endTour();
  if (n >= STEPS.length) return;
  if (n > 0 && $("answer").hidden) await find();
  at = n;
  const [id, text] = STEPS[n];
  const target = $(id) || document.querySelector(`.${id}`);
  target.classList.add("marked");
  target.scrollIntoView({ block: "nearest" });
  $("tour-text").textContent = `Step ${n + 1} of ${STEPS.length}. ${text}`;
  $("tour-next").textContent = n === STEPS.length - 1 ? "Close" : "Next";
  $("tour").hidden = false;
}

function table() {
  const label = { 3: "Last 3 pages", 10: "Last 10 pages", all: "All pages", rare: "Rare hobby pages" };
  const head = ["Known", "Visitors", "Simple count", "Trained model", "At random", "Model minus count (95% range)"];
  $("table").replaceChildren(
    el("tr", {}, ...head.map((h) => el("th", {}, h))),
    ...["3", "10", "all", "rare"].map((key) => {
      const g = results.test[key];
      return el("tr", {}, ...[label[key], g.visitors, g.count.toFixed(2), g.model.toFixed(2), g.random.toFixed(2),
        `${g.difference.toFixed(2)} (${g.range[0].toFixed(2)} to ${g.range[1].toFixed(2)})`].map((x) => el("td", {}, String(x))));
    }));
  const r = results.rule;
  const say = (start, who) => start === null ? `always the simple count for ${who}`
    : start <= 1 ? `always the trained model for ${who}`
      : `the trained model from ${start} pages on for ${who}, else the count`;
  const rule = r.from_pages.common === null && r.from_pages.rare === null ? "always the simple count"
    : `${say(r.from_pages.common, "most visitors")}; ${say(r.from_pages.rare, "readers of rare pages")}`;
  $("rule-test").textContent = `Numbers are visitors out of ten who did the same. The trained model is the mean of three trainings; the lists above use the first. The rule: ${rule}. Run once on the visitors asked about it gave ${r.rule.toFixed(2)}, ` +
    `always the count ${r.always_count.toFixed(2)}, always the model ${r.always_model.toFixed(2)}.`;
}

async function start() {
  results = await get("/api/results");
  const people = await Promise.all([1, 2, 3, 4, 5, 6, 7, 8].map((n) => get(`/api/visitor?visitor=${n}&known=all`)));
  $("visitor").replaceChildren(...people.map((p) => el("option", { value: p.number }, `Visitor ${p.number} (${p.read} pages read)`)));
  table();
  await showPages();
}

$("visitor").onchange = changed;
document.querySelectorAll("input[name=known]").forEach((n) => { n.onchange = changed; });
$("go").onclick = async () => {
  const touring = at === 0;
  await find();
  if (touring) step(1);
};
$("reset").onclick = reset;
$("tour-start").onclick = () => { reset(); step(0); };
$("tour-next").onclick = () => step(at + 1);
start().catch(fail);
