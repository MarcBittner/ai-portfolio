const $ = (id) => document.getElementById(id);
const DATA_WORDS = { reads: "reads only", changes: "can change or send" };
const TOUR = [
  ["asked", "Read the answers: needed, too wide (a narrower one would do) or not needed."],
  ["calls", "Press \u201cUse the smallest set\u201d. Every call is checked again."],
  ["calls", "With the smallest set held, press \u201cTake out\u201d on one permission and find the call now refused."],
  ["calls", "That is the check. \u201cBack to what it asks for\u201d undoes your change."],
];
let automations = [];
let result = null;
let step = 0;

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function row(labels, cells) {
  const tr = document.createElement("tr");
  for (const [i, cell] of cells.entries()) {
    const td = document.createElement("td");
    td.dataset.label = labels[i];
    td.append(cell);
    tr.append(td);
  }
  return tr;
}

const tag = (word) => el("span", word, "tag " + word.replace(" ", "-"));

async function request(url, body) {
  const options = body && {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
  const response = await fetch(url, options || undefined);
  if (!response.ok) throw new Error(response.status);
  return response.json();
}

function fail() {
  $("error").textContent = "The check did not reach the server. Press the button again.";
  $("error").hidden = false;
}

async function run(held) {
  const automation = $("automation").value;
  try {
    const answer = await request("/api/check", held ? { automation, held } : { automation });
    if (automation !== $("automation").value) return;
    result = answer;
    $("error").hidden = true;
    render();
  } catch {
    fail();
  }
}

function sameSet(a, b) {
  return a.length === b.length && a.every((name) => b.includes(name));
}

function render() {
  const count = (verdict) => result.asked.filter((p) => p.verdict === verdict).length;
  $("asked-summary").textContent =
    `Asks for ${result.asked.length}: ${count("needed")} needed, ${count("too wide")} too wide, ` +
    `${count("not needed")} not needed.`;
  const unknown = result.counts.unknown;
  $("smallest-line").replaceChildren(
    `Smallest set that lets every ${unknown ? "call Microsoft's list knows" : "call"} through: `,
    ...result.smallest.flatMap((p, i) => [i ? ", " : "", el("code", p.name)]), ".");
  $("asked-rows").replaceChildren(...result.asked.map((p) =>
    row(["Permission", "Verdict", "Data", "Microsoft calls it", "Why"],
      [el("code", p.name), tag(p.verdict), DATA_WORDS[p.access], p.title, p.reason])));

  const held = result.held.map((p) => p.name);
  const asked = result.asked.map((p) => p.name);
  const smallest = result.smallest.map((p) => p.name);
  $("held").replaceChildren(...result.held.map((p) => {
    const li = el("li");
    li.append(el("code", p.name), el("span", DATA_WORDS[p.access], "fine"));
    if (!asked.includes(p.name)) li.append(el("span", "not asked for before", "tag unknown"));
    const out = el("button", "Take out");
    out.type = "button";
    out.setAttribute("aria-label", "Take out " + p.name);
    out.onclick = () => run(held.filter((name) => name !== p.name));
    li.append(out);
    return li;
  }));
  if (!held.length) $("held").append(el("li", "None held."));

  const atSmallest = sameSet(held, smallest);
  const atAsked = sameSet(held, asked);
  $("smallest").disabled = atSmallest;
  $("back").disabled = atAsked;
  $("actions-note").textContent = atSmallest && atAsked
    ? "What it asks for is already the smallest set, so both buttons are off."
    : atSmallest ? "You hold the smallest set now." : atAsked ? "You hold what it asks for now." : "";

  const c = result.counts;
  $("call-summary").textContent =
    `${result.calls.length} calls checked: ${c.pass} pass, ${c.refused} refused, ${c.unknown} unknown.`;
  $("call-rows").replaceChildren(...result.calls.map((call) => {
    let detail;
    if (call.status === "pass") detail = "Allowed by " + call.allowed_by.join(", ");
    else if (call.status === "refused") {
      const more = call.would_do.length - 3;
      detail = "Nothing held covers it. Would do: " + call.would_do.slice(0, 3).join(", ") +
        (more > 0 ? ` (and ${more} more)` : "");
    } else detail = "Microsoft's list has no entry for this call: check that it exists. It is not called allowed.";
    return row(["Result", "Call", "What for", "Data", "Permission"],
      [tag(call.status), el("code", call.call), call.why, DATA_WORDS[call.access], detail]);
  }));
  $("result").hidden = false;
  $("reset").hidden = false;
}

function showStep() {
  $("tour").hidden = step >= TOUR.length;
  for (const id of ["asked", "calls"]) $(id).classList.toggle("lit", step < TOUR.length && TOUR[step][0] === id);
  if (step >= TOUR.length) return;
  $("tour-count").textContent = `Step ${step + 1} of ${TOUR.length}.`;
  $("tour-text").textContent = TOUR[step][1];
  $("tour-next").textContent = step === TOUR.length - 1 ? "Close" : "Next";
}

function describe() {
  const chosen = automations.find((a) => a.id === $("automation").value);
  $("does").textContent = chosen ? chosen.does : "";
  $("asks").textContent = chosen
    ? "It asks to: " + chosen.asks
      .map((t) => t.replace(/\.$/, "").replace("site collections", "team sites (files and lists)"))
      .join("; ") + "."
    : "";
}

function start() {
  $("automation").selectedIndex = 0;
  describe();
  result = null;
  step = 0;
  showStep();
  $("result").hidden = true;
  $("reset").hidden = true;
  $("error").hidden = true;
}

$("pick").onsubmit = (event) => {
  event.preventDefault();
  step = 0;
  showStep();
  run().then(() => !$("result").hidden && $("result").scrollIntoView({ behavior: "smooth" }));
};
$("automation").onchange = () => {
  describe();
  $("result").hidden = true;
};
$("smallest").onclick = () => run(result.smallest.map((p) => p.name));
$("back").onclick = () => run();
$("tour-next").onclick = () => {
  step += 1;
  showStep();
  if (step < TOUR.length) $(TOUR[step][0]).scrollIntoView({ block: "nearest", behavior: "smooth" });
};
$("reset").onclick = () => {
  start();
  window.scrollTo(0, 0);
};

request("/api/automations").then((body) => {
  automations = body.automations;
  $("automation").replaceChildren(...automations.map((a) => {
    const option = el("option", a.title);
    option.value = a.id;
    return option;
  }));
  $("downloaded").textContent = body.downloaded;
  start();
}).catch(fail);
