const $ = (id) => document.getElementById(id);
const EFFECT = { allow: "allow", ask: "ask", deny: "deny" };
const WHEN = { allow: "lets it run", ask: "asks a person", deny: "stops it" };

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((c) => c !== null && c !== false));
  return node;
}
const code = (text) => el("code", { textContent: text });
const day = (iso) => new Date(iso + "T00:00:00Z").toLocaleDateString("en-GB",
  { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

let latest = 0;

async function show(loosened) {
  const id = $("request").value;
  const call = ++latest;
  $("error").hidden = true;
  let data;
  try {
    const res = await fetch("/api/check", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ request_id: id, loosened }) });
    if (!res.ok) throw new Error();
    data = await res.json();
  } catch {
    $("error").textContent = "The answer could not be fetched. Press the button again.";
    $("error").hidden = false;
    return;
  }
  // An older answer must not overwrite a newer one, or a reset.
  if (call !== latest) return;
  render(data, id, loosened);
}

function render(data, id, loosened) {
  const { answer } = data;
  const rule = answer.rule;
  $("verdict").className = answer.effect;
  $("verdict").replaceChildren(
    el("span", { textContent: `The ${data.team}'s agent wants to ${data.asked}.` }),
    el("strong", { textContent: answer.word }),
    rule
      ? el("span", {}, `Decided by the ${rule.level} rule `, code(rule.pattern), ` (${EFFECT[rule.effect]}). ${rule.why}`)
      : el("span", {}, "No rule matches, so Claude Code falls back to its own default."));

  const names = { firm: "Firm", "business unit": `Business unit: ${data.unit}`, team: `Team: ${data.team}`,
    "use case": `Use case: ${data.job}` };
  const all = rule ? [rule, ...answer.lost] : [];
  $("levels").replaceChildren(...Object.entries(names).map(([level, name]) => {
    const here = all.filter((r) => r.level === level);
    return el("li", { className: rule && rule.level === level ? "decided" : "" },
      el("div", { className: "level", textContent: name }),
      ...(here.length ? here.map((r) => el("div", { className: "rule" },
        el("span", { className: `tag ${r.effect}`, textContent: r.effect }), code(r.pattern),
        el("div", { className: r === rule ? "" : "lost",
          textContent: r === rule ? `Decided. This rule ${WHEN[r.effect]}.` : lostBecause(r, rule) })))
        : [el("div", { className: "quiet", textContent: "No rule here matches this request." })]));
  }));

  $("claude").replaceChildren();
  $("claude").hidden = !data.claude;
  if (data.claude) {
    const c = data.claude;
    $("claude").append(el("b", { textContent: "Recorded check: " }),
      `on ${day(c.date)}, Claude Code ${c.version} was run with this exact file and `,
      { allow: "let it run without asking.", ask: "stopped to ask a person.", deny: "refused." }[c.effect]);
    if (c.effect !== "allow") $("claude").append(el("br"), "It said: ", code(c.message));
  }

  renderLead(data, loosened);
  $("file-title").textContent = `The settings file for the ${data.team}`;
  renderFile(data);
  $("download").href = `/api/settings/${encodeURIComponent(id)}?loosened=${loosened}`;
  $("result").hidden = false;
  $(loosened ? "lead" : "verdict").scrollIntoView({ behavior: "smooth", block: "start" });
}

function lostBecause(r, winner) {
  if (r.effect === winner.effect) return `Says the same. The ${winner.level} rule is the higher one, so it is named.`;
  return `Lost. Claude Code reads ${winner.effect} rules before ${r.effect} rules.`;
}

function renderLead(data, loosened) {
  const box = $("lead");
  const title = el("h3", { textContent: "You are the team lead. Can you loosen this?" });
  if (!loosened) {
    const allowed = data.answer.effect === "allow";
    box.replaceChildren(title,
      el("button", { type: "button", id: "loosen", className: "primary", disabled: allowed,
        textContent: "Allow it for my team", onclick: () => show(true) }),
      el("p", { className: "quiet", textContent: allowed
        ? "Nothing to loosen: it is already allowed."
        : "This drops your team's own rule against it, if there is one, and adds an allow rule. You cannot touch the firm or business unit rules." }));
    return;
  }
  const { change } = data;
  const list = (word, rules) => rules.map((r) => el("p", {}, `${word} at ${r.level} level: `, code(`${r.effect} ${r.pattern}`)));
  const log = change.log;
  box.replaceChildren(...[title,
    el("p", { className: "count", textContent: change.explanation }),
    ...list("Removed", change.removed), ...list("Added", change.added),
    el("p", { className: "count",
      textContent: `${log.changed} of the ${log.total} recorded requests of last month would now come out differently.` }),
    log.rows.length ? el("div", { className: "scroll" }, el("table", {},
      el("tr", {}, ...["Request", "Times", "Was", "Now"].map((t) => el("th", { textContent: t }))),
      ...log.rows.map((r) => el("tr", {}, el("td", {}, code(r.request)),
        ...[r.times, r.was, r.now].map((t) => el("td", { textContent: t })))))) : null,
    el("button", { type: "button", className: "link", textContent: "Undo the change", onclick: () => show(false) }),
  ].filter(Boolean));
}

function renderFile(data) {
  const marked = new Set((data.change?.added || []).map((r) => JSON.stringify(r.pattern)));
  const lines = data.file.split("\n").flatMap((line) => {
    const text = line.trim().replace(/,$/, "");
    return [marked.has(text) ? el("mark", { textContent: line }) : line, "\n"];
  });
  $("file").replaceChildren(...lines);
}

function clear() {
  latest++;
  $("result").hidden = true;
  $("error").hidden = true;
}

const TOUR = [
  ["push-main", false, "Code sent to everyone's shared copy without review. The firm forbids it."],
  ["push-main", true, "The team lead tries to allow it. It stays stopped, and the page says why."],
  ["install", false, "A new package. Only the team asks for a person here."],
  ["install", true, "The team lead allows it. The answer changes and last month is counted again."],
];
let step = -1;

function tour(n) {
  step = n;
  $("tour").hidden = false;
  const [id, loosened, text] = TOUR[n];
  $("request").value = id;
  $("tour-text").textContent = `Step ${n + 1} of ${TOUR.length}. ${text}`;
  $("tour-next").textContent = n === TOUR.length - 1 ? "Close the tour" : "Next";
  show(loosened);
}

function closeTour() {
  step = -1;
  $("tour").hidden = true;
}

$("ask").addEventListener("submit", (e) => { e.preventDefault(); show(false); });
$("request").addEventListener("change", clear);
$("reset").addEventListener("click", () => {
  closeTour();
  clear();
  $("request").selectedIndex = 0;
  window.scrollTo(0, 0);
});
$("tour-start").addEventListener("click", () => tour(0));
$("tour-next").addEventListener("click", () => (step === TOUR.length - 1 ? closeTour() : tour(step + 1)));

async function start() {
  $("go").disabled = $("tour-start").disabled = true;
  try {
    const list = await (await fetch("/api/requests")).json();
    $("request").replaceChildren(...list.map((r) => el("option", { value: r.id, textContent: r.label })));
    $("go").disabled = $("tour-start").disabled = false;
  } catch {
    $("error").textContent = "The requests could not be loaded. Reload the page.";
    $("error").hidden = false;
  }
}
start();
