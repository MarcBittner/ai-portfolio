"use strict";
const NAMES = { yes: "Yes, no diagnosis needed", condition: "Only to treat a diagnosed illness", no: "No", person: "Staff decide" };
const DEPARTMENTS = { medicine: "Medicine", menstrual: "Menstrual care", care: "Care items", test: "Home tests",
  wearable: "Wearables", supplement: "Supplements", gym: "Gym and programs", sleep: "Sleep", food: "Food" };
const $ = (id) => document.getElementById(id);
let run = null;
let before = null;
let tourStep = 0;
let asked = 0;

function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === "onclick") node.addEventListener("click", v);
    else node.setAttribute(k, v);
  }
  node.append(...children);
  return node;
}

const money = (d) => "$" + d.toFixed(2);
const count = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

async function get(url) {
  const reply = await fetch(url);
  if (!reply.ok) throw new Error((await reply.json()).detail);
  return reply.json();
}

async function sort() {
  const rules = $("rules").checked;
  const larger = rules && $("larger").checked;
  const ticket = ++asked;
  let next;
  try {
    next = await get(`/api/sort?rules=${rules ? 1 : 0}&larger=${larger ? 1 : 0}`);
  } catch (error) {
    $("way").textContent = `That did not work: ${error.message} Press a switch to try again.`;
    return;
  }
  if (ticket !== asked) return;
  before = run;
  run = next;
  draw();
}

function chip(number, text) {
  return el("button", { type: "button", onclick: () => open(number) }, text || run.products[number - 1].name);
}

function draw() {
  $("start").hidden = true;
  $("result").hidden = false;
  const rules = $("rules").checked;
  $("larger").disabled = !rules;
  $("why").textContent = rules
    ? "\"Unsure\" is decided by code: a sentence that is not in the text, a passage about another kind of product, or two wordings that disagree."
    : "The larger model switch needs the rule text: code decides who is unsure by checking the quoted sentence.";
  const models = {
    short: "Small model, short prompt, no rule text.",
    found: "Small model, with the 3 passages search found for each product.",
    cascade: `Small model with passages first. Code sent ${run.sent_on} of 80 on to the larger model.`,
  };
  $("way").textContent = models[run.way];
  $("right").textContent = run.right;
  $("wrongyes").textContent = run.wrong_yes;
  $("cost").textContent = money(run.cost_per_1000);
  $("rightnote").textContent = run.way === "short"
    ? `${run.quotes_found} of 80 quoted the IRS word for word` : `${80 - run.right} wrong, marked in red`;
  $("nearnote").textContent = `also ${run.near_yes} times "no" became "with a diagnosis"`;
  $("costnote").textContent = `about ${run.tokens_in} tokens in, ${run.tokens_out} out, per product`;

  const old = before ? before.products : null;
  const changed = new Set(old ? run.products.filter((p, i) => p.place !== old[i].place).map((p) => p.number) : []);
  $("moved").textContent = old
    ? `${count(changed.size, "product")} moved. Right: ${before.right} before, ${run.right} now. Cost: ${money(before.cost_per_1000)} before, ${money(run.cost_per_1000)} now.`
    : "Press a product to see its text, the rule and each answer.";

  $("columns").replaceChildren(...Object.entries(NAMES).map(([place, title]) => {
    const inside = run.products.filter((p) => p.place === place);
    inside.sort((a, b) => (a.place === a.expected) - (b.place === b.expected) || a.number - b.number);
    return el("div", { class: `column k-${place}` }, el("h2", {}, `${title} (${inside.length})`),
      el("ul", {}, ...inside.map((p) => {
        const button = chip(p.number, p.name);
        button.className = "item" + (p.place === p.expected ? "" : " wrong") + (changed.has(p.number) ? " changed" : "");
        if (p.place !== p.expected) button.append(el("em", {}, `Right place: ${NAMES[p.expected]}`));
        return el("li", {}, button);
      })));
  }));

  $("causes").replaceChildren(...run.mistakes.map((m) => el("div", { class: "cause" },
    el("h3", {}, `${m.cause} (${m.products.length})`),
    el("div", { class: "chips" }, ...m.products.map((n) => chip(n))))));

  $("comparing").hidden = run.comparisons.length === 0;
  $("compare").replaceChildren(...run.comparisons.map((c) => el("p", {},
    el("strong", {}, `${c.verdict[0].toUpperCase()}${c.verdict.slice(1)}. `),
    `${c.first}, against ${c.second.toLowerCase()}: ${c.only_first} right only with the first, ${c.only_second} only with the second. p = ${c.p < 0.001 ? "under 0.001" : c.p.toFixed(3)}.`)));

  $("expect").tBodies[0].replaceChildren(...run.expectations.map((row) => el("tr",
    { class: row.way === run.way ? "now" : "" },
    el("td", {}, row.title), el("td", {}, row.sentence),
    el("td", {}, `${row.right} right, ${row.wrong_yes} wrong yes, ${money(row.cost_per_1000)}`,
      ...row.claims.map((c) => el("div", { class: c.held ? "held" : "missed" },
        `${c.held ? "Held" : "Did not hold"}: ${c.text} (found ${c.found})`))))));

  const titles = Object.fromEntries(run.expectations.map((r) => [r.way, r.title]));
  $("silent").replaceChildren(
    `No passage settles ${run.silent.products.length} of the products, so the right place is "Staff decide". Who guessed all the same: `
    + Object.entries(run.silent.guessed).map(([way, n]) => `${titles[way].toLowerCase()}, ${n.length}`).join("; ") + ".",
    el("span", { class: "chips" }, ...run.silent.products.map((p) => chip(p.number, p.name))));

  if (run.wearables.length === 0) {
    $("wear").replaceChildren(el("p", {}, "No rule text is given now, so a changed rule cannot move any answer. Switch on the rule text."));
  } else {
    const moved = run.wearables.filter((w) => w.before !== w.after);
    $("wear").replaceChildren(
      el("p", {}, `Asked without it and with it, ${moved.length} of the 8 answers change. In the last column green is the right place and red is not.`),
      el("div", { class: "scroll" }, el("table", {},
        el("thead", {}, el("tr", {}, el("th", {}, "Wearable"), el("th", {}, "Without the new answer"),
          el("th", {}, "With it"))),
        el("tbody", {}, ...run.wearables.map((w) => el("tr", {},
          el("td", {}, chip(w.number, w.name)), el("td", {}, NAMES[w.before]),
          el("td", { class: w.after === w.expected ? "held" : "missed" }, NAMES[w.after])))))));
  }

  $("search").textContent = `A right passage was among the first 3 for ${run.search.found} of ${run.search.with_passage} products that have one. The other ${run.search.without} of the 80 have none.`
    + (run.search.used ? "" : " This way was not given any of them.");
  const prices = Object.values(run.prices.models)
    .map((m) => `${m.name} $${m.input} in, $${m.output} out`).join("; ");
  $("pricelink").href = run.prices.url;
  $("readon").textContent = `IRS pages read ${run.read_on}. Prices for a million tokens, read ${run.prices.read_on}: ${prices}. Token counts come from the tool that made the calls, without its own fixed context.`;
  tour();
}

function tour() {
  const steps = {
    1: "Step 1 of 3: switch on \"Give it the rule text\" and watch the products move.",
    2: "Step 2 of 3: switch on \"Ask the larger model\" and compare the cost.",
    3: "Step 3 of 3: press any product to see the rule and each answer.",
  };
  if (tourStep === 1 && run.way !== "short") tourStep = 2;
  if (tourStep === 2 && run.way === "cascade") tourStep = 3;
  $("tour").hidden = !steps[tourStep];
  $("tourtext").textContent = steps[tourStep] || "";
}

function quote(rule) {
  return el("div", {}, el("p", {}, el("a", { href: rule.url, target: "_blank", rel: "noopener" }, rule.source),
    rule.historical ? " (historical content)" : ""), el("blockquote", {}, rule.text));
}

async function open(number) {
  let p;
  try {
    p = await get(`/api/product/${number}`);
  } catch (error) {
    $("moved").textContent = `That did not work: ${error.message}`;
    return;
  }
  const current = run.way;
  const answers = p.answers.map((a) => el("div", { class: `answer k-${a.place}` },
    el("h3", {}, `${a.title} (${a.model})${a.way === current ? ", shown now" : ""}`),
    el("p", {}, el("strong", {}, NAMES[a.place]), a.place === p.expected ? ", right" : ", wrong",
      a.place === a.model_said ? "" : `. The model said "${NAMES[a.model_said]}", but its sentence is not in the text, so code gave it to a person`),
    ...(a.sent_on.length ? [el("p", {}, `Sent on to the larger model because ${a.sent_on.join(", and ")}.`)] : []),
    ...(a.sentence ? [el("blockquote", {}, a.sentence)] : []),
    el("p", { class: "fine" }, a.sentence
      ? (a.quote_found ? `Word for word in the rule text${a.passage ? ": " + a.passage : ""}.` : "Not found word for word in the rule text.")
      : "No sentence quoted.")));
  const head = [
    el("h2", { id: "dname" }, p.name),
    el("p", { class: "fine" }, `${DEPARTMENTS[p.department]}. Made-up product.`),
    el("blockquote", {}, p.text),
    el("h3", {}, `Right place: ${NAMES[p.expected]}`),
    ...(p.rules.length ? p.rules.map(quote) : [el("p", {}, "No passage on the IRS pages used here settles it.")]),
    el("h3", {}, "Each way's answer"),
    ...answers,
    el("details", {}, el("summary", {}, "The passages search handed over"), ...p.searched.map(quote)),
  ];
  $("dbody").replaceChildren(...head);
  $("detail").showModal();
  $("detail").scrollTop = 0;
  if (tourStep === 3) {
    tourStep = 4;
    $("tour").hidden = true;
  }
}

$("sort").addEventListener("click", () => { tourStep = 1; sort(); });
$("rules").addEventListener("change", () => { if (!$("rules").checked) $("larger").checked = false; sort(); });
$("larger").addEventListener("change", sort);
$("tourclose").addEventListener("click", () => { tourStep = 4; $("tour").hidden = true; });
$("reset").addEventListener("click", () => {
  asked++;
  run = before = null;
  tourStep = 0;
  $("rules").checked = $("larger").checked = false;
  $("larger").disabled = true;
  $("detail").close();
  $("tour").hidden = true;
  $("result").hidden = true;
  $("start").hidden = false;
  window.scrollTo(0, 0);
});
