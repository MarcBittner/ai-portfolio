const $ = id => document.getElementById(id);
const visitor = localStorage.getItem("visitor") ||
  Array.from(crypto.getRandomValues(new Uint32Array(4)), n => n.toString(16)).join("-");
localStorage.setItem("visitor", visitor);
const NAMES = {salesforce: "Salesforce, unless empty", latest: "entered last", proven: "best proven"};
const SOURCES = {recorded: "Written by: recorded answer of a Claude model, from the believed facts only.",
  live: "Written by: a live model, from the believed facts only.",
  plain: "Written by: a plain template, no model."};
const SUBTITLE = {Salesforce: "sales records", HubSpot: "mail and web forms", "Last calls": "sales calls, recorded in Gong"};
let start, current, shownSetting;

function el(tag, text, attrs = {}) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  return node;
}
const setting = () => document.querySelector("input[name=setting]:checked").value;

async function post(path, body) {
  try {
    const reply = await fetch(path, {method: "POST", headers: {"X-Visitor": visitor}, body: JSON.stringify(body)});
    return {ok: reply.ok, data: await reply.json()};
  } catch {
    return {ok: false, data: {error: "The page could not reach the server. Try again."}};
  }
}

function showLines() {
  const firm = start.firms.find(f => f.name === $("firm").value);
  $("lines").replaceChildren(...firm.lines.map(line => {
    const row = el("div"), name = el("dt", line.system);
    name.append(el("small", SUBTITLE[line.system]));
    row.append(name, el("dd", line.says));
    return row;
  }));
}

function countText(s) {
  const c = start.counts.settings[s];
  return `Over ${start.counts.firms} made-up firms: right step ${c.right}, wrong step ${c.wrong}, ` +
    `left to a person ${c.left}.`;
}

function showRecord(fact, modal = true) {
  const r = fact.record;
  $("record-title").textContent = `${r.fact}: ${r.value}`;
  const rows = [["System", r.system], ["Field", r.field], ["Entered by", r.who], ["Entered on", r.entered],
    ["True as of", r.true_as_of], ["Quote", r.quote]].filter(([, v]) => v);
  $("record-body").replaceChildren(...rows.map(([k, v]) => {
    const row = el("div");
    row.append(el("dt", k), el("dd", v));
    return row;
  }));
  $("record").close();
  if (modal) $("record").showModal(); else $("record").show();
}

function markButton(number, fact) {
  const b = el("button", String(number), {type: "button", "aria-label": `Source of fact ${number}`});
  b.onclick = () => showRecord(fact, $("tour").hidden);
  return b;
}

function showDraft(text, facts) {
  const box = $("draft");
  box.replaceChildren();
  let at = 0;
  const seen = new Set();
  const low = text.toLowerCase();
  while (at < text.length) {
    let best = null;
    facts.forEach((fact, i) => {
      const found = low.indexOf(fact.text.toLowerCase(), at);
      if (found >= 0 && !seen.has(i) && (!best || found < best.found ||
        (found === best.found && fact.text.length > best.fact.text.length))) best = {found, fact, i};
    });
    if (!best) break;
    const sup = el("sup");
    sup.append(markButton(best.i + 1, best.fact));
    box.append(text.slice(at, best.found), el("mark", text.slice(best.found, best.found + best.fact.text.length)), sup);
    seen.add(best.i);
    at = best.found + best.fact.text.length;
  }
  box.append(text.slice(at));
}

function showClaims(claims) {
  const head = ["rank", "fact", "value", "system", "field", "who", "entered", "true_as_of"];
  const rows = claims.map(c => {
    const tr = el("tr");
    head.forEach(k => tr.append(el("td", String(c[k] || "nothing"))));
    return tr;
  });
  const top = el("tr");
  head.forEach(k => top.append(el("th", k.replaceAll("_", " "))));
  $("claims").replaceChildren(top, ...rows);
}

async function work() {
  $("go").disabled = true;
  $("error").textContent = "";
  const asked = {firm: $("firm").value, setting: setting()};
  const {ok, data} = await post("/api/next", asked);
  $("go").disabled = false;
  if (!ok) { $("error").textContent = data.error; return false; }
  current = data;
  const p = data.proposal;
  $("result").hidden = false;
  $("sentence").textContent = p.sentence;
  $("why").textContent = `Rule: ${p.rule}. ${p.why}`;
  $("disagreements").replaceChildren(...p.disagreements.map(d => el("li", d)));
  $("count").textContent = countText(asked.setting);
  if (shownSetting && shownSetting !== asked.setting) {
    $("count-before").textContent = `Before (${NAMES[shownSetting]}): ${countText(shownSetting)}`;
  }
  shownSetting = asked.setting;
  const d = data.draft;
  $("draft-title").textContent = `Draft: ${d.kind}`;
  $("draft-source").textContent = SOURCES[d.source];
  $("refused").hidden = !d.refused.length;
  $("refused").textContent = d.refused.length
    ? `The model's draft is not shown: it holds ${d.refused.join(", ")}, which no believed fact holds.` : "";
  const facts = p.facts.filter(f => f.key !== "today");
  showDraft(d.text, facts);
  $("facts").replaceChildren(...facts.map((f, i) => {
    const li = el("li");
    li.append(markButton(i + 1, f), el("span", f.text));
    return li;
  }));
  showClaims(data.claims);
  $("outcome").replaceChildren();
  $("yes").disabled = false;
  $("arrive").disabled = !!data.arrived;
  $("arrive-note").textContent = data.arrived
    ? `Arrived: ${data.arrived} Press "Reset sample data" to take it back.`
    : "A yes only holds for the facts you saw. Try it.";
  return true;
}

async function sayYes() {
  const p = current.proposal;
  $("yes").disabled = true;
  const {ok, data} = await post("/api/yes", {firm: p.firm, setting: p.setting, version: p.version});
  if (!ok) {
    if (data.changed) {
      await work();
      $("outcome").replaceChildren(el("p", `${data.error} New: ${data.changed} The step above is worked out again.`,
        {class: "warn"}));
    } else {
      $("outcome").replaceChildren(el("p", data.error, {class: "warn"}));
      $("yes").disabled = false;
    }
    return;
  }
  $("yes").disabled = false;
  const note = data.again ? "Already prepared: still one task." : "Task prepared, not sent.";
  $("outcome").replaceChildren(el("p", `${note} This is the JSON that would create a Salesforce Task.`),
    el("pre", JSON.stringify(data.task, null, 2)));
}

async function arrive() {
  const {ok, data} = await post("/api/arrive", {firm: current.proposal.firm, setting: current.proposal.setting});
  if (!ok) { $("error").textContent = data.error; return; }
  $("arrive").disabled = true;
  $("arrive-note").textContent = `Arrived: ${data.arrived} The step above has not seen it yet. Now press yes.`;
}

function clearResult() {
  $("result").hidden = true;
  $("count-before").textContent = "";
  shownSetting = current = undefined;
}

const TOUR = [
  ["1 of 4. Three systems, three stories. Ask for the next step.", "Tell me the next step", work],
  ["2 of 4. Every fact has a source. Open the first one.", "Show the record",
    async () => { document.querySelector("#facts button").click(); }],
  ["3 of 4. Believe the newest entry instead, and watch the step move.", "Change the choice", async () => {
    $("record").close();
    document.querySelector("input[value=latest]").checked = true;
    await work();
    $("sentence").scrollIntoView();
  }],
  ["4 of 4. Say yes. A task is prepared; nothing is sent.", "Yes, prepare the task", async () => {
    await sayYes();
    $("outcome").scrollIntoView();
  }],
];
let step = 0;
function showStep() {
  $("tour").hidden = false;
  $("tour-text").textContent = TOUR[step][0];
  $("tour-do").textContent = TOUR[step][1];
  $("tour-do").disabled = false;
}
$("tour-do").onclick = async () => {
  $("tour-do").disabled = true;
  await TOUR[step][2]();
  step += 1;
  if (step < TOUR.length) showStep();
  else $("tour").hidden = true;
};
$("tour-end").onclick = () => { $("record").close(); $("tour").hidden = true; };
$("tour-start").onclick = async () => {
  await reset();
  step = 0;
  showStep();
};

async function reset() {
  await post("/api/reset", {});
  $("firm").selectedIndex = 0;
  document.querySelector("input[value=proven]").checked = true;
  $("tour").hidden = true;
  $("error").textContent = "";
  clearResult();
  showLines();
  scrollTo(0, 0);
}

$("firm").onchange = () => { clearResult(); showLines(); };
$("go").onclick = work;
$("yes").onclick = sayYes;
$("arrive").onclick = arrive;
$("reset").onclick = reset;
document.querySelectorAll("input[name=setting]").forEach(r => { r.onchange = work; });

(async () => {
  $("go").disabled = true;
  start = await (await fetch("/api/start")).json();
  $("firm").replaceChildren(...start.firms.map(f => el("option", f.name)));
  $("today").textContent = `Today in this demo: ${start.today}.`;
  $("sql").textContent = start.sql;
  const head = el("tr");
  ["Kind of firm", "Firms", ...Object.values(NAMES)].forEach(t => head.append(el("th", t)));
  $("kinds").replaceChildren(head, ...start.counts.kinds.map(k => {
    const tr = el("tr");
    tr.append(el("td", k.kind), el("td", String(k.firms)),
      ...Object.keys(NAMES).map(s => el("td", `${k[s].right} / ${k[s].wrong} / ${k[s].left}`)));
    return tr;
  }));
  $("held").replaceChildren(...start.held.map(h => {
    const box = el("div");
    box.append(el("h3", h.firm), el("p", `Held back, in no fact: ${h.not_in_facts.join(", ")}.`, {class: "warn"}),
      el("pre", h.text, {class: "scroll"}));
    return box;
  }));
  showLines();
  $("go").disabled = false;
})();
