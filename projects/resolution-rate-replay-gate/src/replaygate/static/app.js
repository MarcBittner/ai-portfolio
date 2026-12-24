const $ = (id) => document.getElementById(id);
const WORDS = { refund: "Refund", decline: "Decline", answer: "Answer", handoff: "Hand to a person" };
const money = (cents) => `$${(cents / 100).toFixed(2)}`;
let version = 1;
let shown = {}; // settings behind the results on screen
let results = [];
let openId = null;
let target = 70;

const boxes = () => [...document.querySelectorAll("#settings input")];
const chosen = () => Object.fromEntries(boxes().map((b) => [b.name, b.checked]));
const tick = (values) => boxes().forEach((b) => (b.checked = !!values[b.name]));

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function call(path, body) {
  const response = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) throw Object.assign(new Error("refused"), { detail: data.detail });
  return data;
}

function render(data, settings) {
  const report = data.report;
  version = data.version;
  shown = settings;
  results = report.results;
  $("version").textContent = `Live version ${version}.`;
  $("closed").textContent = `${report.closed_pct}%`;
  $("resolved").textContent = `${report.resolved_pct}%`;
  $("wrong").textContent = money(report.wrong_cents);
  $("wrong").className = report.wrong_cents ? "bad" : "good";
  $("resolved").className = report.resolved_pct < target ? "bad" : "good";
  const right = results.filter((r) => r.correct).length;
  $("headline").textContent = data.ready
    ? `Ready to go live: ${right} of ${report.total} past tickets handled right, no wrong refunds`
    : `Not ready to go live: the agent closes ${report.closed_pct}% of tickets, only ${report.resolved_pct}% correctly`;

  const verdict = $("verdict");
  verdict.className = data.ready ? "box good" : "box bad";
  verdict.replaceChildren();
  if (data.ready) verdict.append(el("p", "Passes the go-live gate."));
  const list = el("ul");
  data.reasons.forEach((r) => list.append(el("li", r)));
  verdict.append(list);
  const causes = {};
  results.filter((r) => r.issue).forEach((r) => (causes[r.issue] ||= []).push(r.id));
  if (Object.keys(causes).length) {
    verdict.append(el("p", "Why tickets go wrong:"));
    const why = el("ul");
    Object.entries(causes).forEach(([c, ids]) => why.append(el("li", `${c}: ${ids.join(", ")}`)));
    verdict.append(why);
  }

  $("rows").replaceChildren(...results.map((r) => {
    const row = el("tr", undefined, r.correct ? "" : "wrong");
    const open = el("button", r.id, "link");
    open.type = "button";
    open.onclick = () => show(r.id, true);
    const first = el("td");
    first.append(open);
    const result = el("td", r.correct ? "Right" : r.wrong_cents ? `Wrong: ${money(r.wrong_cents)} lost` : "Wrong");
    if (data.fixed.includes(r.id)) result.append(el("span", "now fixed", "tag good"));
    if (data.broke.includes(r.id)) result.append(el("span", "newly broken", "tag bad"));
    row.append(first, result, el("td", r.message, "message"), el("td", WORDS[r.expected]), el("td", WORDS[r.action]));
    return row;
  }));
  if (openId) show(openId, false);
}

function show(id, scroll) {
  const r = results.find((x) => x.id === id);
  openId = id;
  $("detail").hidden = false;
  $("detail-title").textContent = `${r.id}: ${r.correct ? "handled right" : r.issue || "wrong outcome"}`;
  $("detail-message").textContent = `“${r.message}”`;
  $("steps").replaceChildren(...r.steps.map((s) => {
    const li = el("li", undefined, s.status);
    li.append(el("b", s.label), el("span", s.detail));
    return li;
  }));
  $("draft").hidden = !r.correct;
  $("reply").replaceChildren(...(r.correct ? [] : [el("p", "No reply is drafted for a ticket the agent gets wrong.")]));
  if (scroll) $("detail").scrollIntoView({ behavior: "smooth" });
}

async function replay() {
  const settings = chosen();
  render(await call("/api/replay", settings), settings);
  $("publish-result").replaceChildren();
}

async function load() {
  const data = await call("/api/state");
  target = data.target_pct;
  $("target").textContent = `${target}%`;
  tick(data.settings);
  render(data, data.settings);
}

function guard(action) {
  return async () => {
    try {
      await action();
    } catch (error) {
      const out = $("publish-result");
      out.className = "box bad";
      out.textContent = "The server could not be reached. Try again.";
    }
  };
}

function preset(values) {
  return guard(async () => {
    tick(values);
    $("publish-result").className = "";
    await replay();
  });
}

$("shortcut").onclick = preset({ approve_all: true, store_amounts: true, cancel_article: true });
$("causes").onclick = preset({ policy_window: true, store_amounts: true, cancel_article: true, request_key: true });
$("replay").onclick = guard(async () => {
  $("publish-result").className = "";
  await replay();
});

$("publish").onclick = guard(async () => {
  const settings = chosen();
  const out = $("publish-result");
  try {
    const { version: next } = await call("/api/publish", { settings, based_on: version });
    render(await call("/api/replay", settings), settings);
    out.className = "box good";
    out.textContent = `Version ${next} is live. Later changes are compared with it.`;
  } catch (error) {
    if (!error.detail) throw error;
    render(await call("/api/replay", settings), settings);
    out.className = "box bad";
    out.textContent = `Go live refused. ${error.detail.reasons.join(". ")}.`;
  }
});

$("draft").onclick = guard(async () => {
  $("reply").replaceChildren(el("p", "Writing…"));
  try {
    const d = await call(`/api/tickets/${openId}/reply`, shown);
    $("reply").replaceChildren(el("blockquote", d.text), el("p", `${d.source}. ${d.checked}.`, "hint"));
  } catch (error) {
    $("reply").replaceChildren(el("p", typeof error.detail === "string" ? error.detail : "Could not draft a reply."));
  }
});

$("reset").onclick = guard(async () => {
  await call("/api/reset", {});
  openId = null;
  $("detail").hidden = true;
  $("publish-result").className = "";
  $("publish-result").replaceChildren();
  await load();
});

guard(load)();
