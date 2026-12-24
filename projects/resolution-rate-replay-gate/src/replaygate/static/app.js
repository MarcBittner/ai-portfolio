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
  const signal = AbortSignal.timeout(30000);
  const response = await fetch(path, body === undefined ? { signal } : {
    signal, method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) throw Object.assign(new Error("refused"), { detail: data.detail });
  return data;
}

function opener(id) {
  const button = el("button", id, "link");
  button.type = "button";
  button.onclick = () => show(id, true);
  return button;
}

function cause(text, ids) {
  const li = el("li", `${text}: `);
  ids.forEach((id) => li.append(opener(id), " "));
  return li;
}

function say(text, good) {
  $("publish-result").className = text ? `box ${good ? "good" : "bad"}` : "";
  $("publish-result").textContent = text;
}

function summary(data) {
  const r = data.report;
  const text = `Replayed: closes ${r.closed_pct}% of tickets, ${r.resolved_pct}% correctly, ${money(r.wrong_cents)} sent wrongly. `;
  say(text + (data.ready ? "Passes the check." : "Fails the check."), data.ready);
}

function render(data, settings) {
  const report = data.report;
  version = data.version;
  shown = settings;
  results = report.results;
  $("closed-count").textContent = ` (${report.closed} of ${report.total})`;
  $("resolved-count").textContent = ` (${report.resolved} of ${report.total}, target ${target}%)`;
  $("closed").textContent = `${report.closed_pct}%`;
  $("resolved").textContent = `${report.resolved_pct}%`;
  $("wrong").textContent = money(report.wrong_cents);
  $("wrong").className = report.wrong_cents ? "bad" : "good";
  $("resolved").className = report.resolved_pct < target ? "bad" : "good";
  const right = results.filter((r) => r.correct).length;
  const who = data.is_live ? `The live agent (version ${version})` : "Not ready to go live: this change";
  const good = data.is_live ? `Version ${version} is live` : "Ready to go live";
  $("headline").textContent = data.ready
    ? `${good}: ${right} of ${report.total} past tickets handled right, no money sent wrongly`
    : `${who} closes ${report.closed_pct}% of tickets, but only ${report.resolved_pct}% correctly`;

  const verdict = $("verdict");
  verdict.className = data.ready ? "box good" : "box bad";
  verdict.replaceChildren();
  if (data.ready) {
    verdict.append(el("p", `Passes the check. ${report.total - report.closed} tickets go to a person, as the support lead wants.`));
    if (data.is_live) verdict.append(el("p", "The four causes are already fixed, by you or by another visitor. Press Reset sample data to start again from version 1."));
  } else {
    verdict.append(el("p", "Why it fails the check:"));
    const list = el("ul");
    data.reasons.forEach((r) => list.append(el("li", r)));
    verdict.append(list);
  }
  const causes = {};
  results.filter((r) => r.issue).forEach((r) => (causes[r.issue] ||= []).push(r.id));
  if (Object.keys(causes).length) {
    verdict.append(el("p", "Why tickets go wrong:"));
    const why = el("ul");
    Object.entries(causes).forEach(([c, ids]) => why.append(cause(c, ids)));
    verdict.append(why);
  }

  $("rows").replaceChildren(...results.map((r) => {
    const row = el("tr", undefined, r.correct ? "" : "wrong");
    const first = el("td");
    first.append(opener(r.id));
    const result = el("td", r.correct ? "Right" : r.wrong_cents ? `Wrong: ${money(r.wrong_cents)} sent` : "Wrong");
    if (data.fixed.includes(r.id)) result.append(el("span", "now fixed", "tag good"));
    if (data.broke.includes(r.id)) result.append(el("span", "newly broken", "tag bad"));
    row.append(first, result, el("td", WORDS[r.expected]), el("td", WORDS[r.action]), el("td", r.message, "message"));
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
  if (scroll) {
    $("detail").scrollIntoView({ behavior: "smooth" });
    $("detail-title").focus({ preventScroll: true });
  }
}

async function replay() {
  const settings = chosen();
  const data = await call("/api/replay", settings);
  render(data, settings);
  summary(data);
}

async function load() {
  const data = await call("/api/state");
  target = data.target_pct;
  tick(data.settings);
  render(data, data.settings);
}

let busy = false;

// One action at a time: a second press while the first is on its way does nothing.
function guard(action) {
  return async () => {
    if (busy) return;
    busy = true;
    try {
      await action();
      $("error").hidden = true;
    } catch (error) {
      $("error").textContent = "The server did not answer. Wait a moment and press the button again.";
      $("error").hidden = false;
      if (!results.length) {
        $("headline").textContent = "The past tickets could not be loaded";
        $("error").textContent = "The server did not answer. Wait a moment and reload this page.";
      }
    } finally {
      busy = false;
    }
  };
}

const preset = (values) => guard(async () => {
  tick(values);
  await replay();
});

$("shortcut").onclick = preset({ approve_all: true, store_amounts: true, cancel_article: true });
$("causes").onclick = preset({ policy_window: true, store_amounts: true, cancel_article: true, request_key: true });
$("replay").onclick = guard(replay);
$("settings").onchange = () => say("You changed the settings. Press Replay tickets to see what they do.", true);

$("publish").onclick = guard(async () => {
  const settings = chosen();
  let done;
  let refused;
  try {
    done = await call("/api/publish", { settings, based_on: version });
  } catch (error) {
    if (!error.detail?.reasons) throw error;
    refused = error.detail.reasons;
  }
  render(await call("/api/replay", settings), settings);
  if (refused) say(`Go live refused. ${refused.join(". ")}.`, false);
  else if (done.changed) say(`Version ${done.version} is live. The next change will be compared with it.`, true);
  else say(`These settings are already live as version ${done.version}. Nothing changed.`, true);
});

$("draft").onclick = async () => {
  const id = openId;
  const settings = shown;
  const put = (...nodes) => {
    // The reader may have opened another ticket or replayed while the draft was written.
    if (openId === id && shown === settings) $("reply").replaceChildren(...nodes);
  };
  $("draft").disabled = true;
  put(el("p", "Writing the reply…"));
  try {
    const d = await call(`/api/tickets/${id}/reply`, settings);
    put(el("blockquote", d.text), el("p", `${d.source}. ${d.checked}.`, "hint"));
  } catch (error) {
    put(el("p", typeof error.detail === "string" ? `${error.detail}.` : "The server did not answer. Press Draft customer reply again."));
  } finally {
    $("draft").disabled = false;
  }
};

$("back").onclick = () => $("headline").scrollIntoView({ behavior: "smooth" });

$("reset").onclick = guard(async () => {
  await call("/api/reset", {});
  openId = null;
  $("detail").hidden = true;
  await load();
  say("", true);
});

guard(load)();
