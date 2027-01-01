"use strict";
const $ = (id) => document.getElementById(id);
let checked = null; // the half hour on screen
let mended = {}; // service -> what this visitor has mended; only in this tab

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function api(url, body) {
  const res = await fetch(url, body === undefined ? undefined
    : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) throw new Error(`The request failed (${res.status}). Try again.`);
  return res.json();
}

function fail(error) {
  $("status").textContent = error.message || "Something went wrong. Try again.";
}

async function check(event) {
  event.preventDefault();
  const halfhour = $("halfhour").value;
  $("go").disabled = true;
  $("status").textContent = "Reading the records…";
  try {
    const data = await api("/api/check", { halfhour });
    checked = halfhour;
    mended = {};
    show(data);
    $("status").textContent = `${$("halfhour").selectedOptions[0].text}: ${data.lines.toLocaleString("en-US")} request records read.`;
    $("verdict").scrollIntoView({ behavior: "smooth" });
  } catch (error) {
    fail(error);
  } finally {
    $("go").disabled = false;
  }
}

function show(data) {
  $("result").hidden = false;
  $("footer").hidden = false;
  $("records").hidden = true;
  $("answer").replaceChildren();
  const verdict = $("verdict");
  verdict.className = data.incident ? "yes" : data.ticket ? "ticket" : "no";
  verdict.replaceChildren(
    el("strong", data.incident ? "Incident: act now" : data.ticket ? "Not an incident: open a ticket"
      : "Not an incident: nobody is woken"),
    el("span", data.incident ? `Starts in ${data.origin || "no single service"}${data.owner ? `, owned by the ${data.owner}` : ""}.`
      : "No promise is failing fast enough, and still failing, to wake anyone."));

  const chain = $("chain");
  chain.replaceChildren();
  if ((data.incident || data.ticket) && data.path.length) {
    const list = el("ol");
    data.path.forEach((name) => list.append(el("li", name, name === data.origin ? "origin" : "")));
    const follow = el("button", "Follow one request down this chain", "link");
    follow.type = "button";
    follow.onclick = () => openRecords("chain");
    chain.append(list, el("p", `Owner of ${data.origin}: ${data.owner}.`), follow);
  } else {
    chain.append(el("p", "Nothing to hand to an owner tonight."
      + (data.origin ? ` The brief trouble was in ${data.origin} (${data.owner}).` : "")));
  }

  const report = $("report");
  report.replaceChildren();
  data.report.forEach((parts) => {
    const p = el("p");
    parts.forEach((part) => {
      if (typeof part === "string") return p.append(part);
      const button = el("button", part.text, "fig");
      button.type = "button";
      button.dataset.fig = part.fig;
      button.onclick = () => openRecords(part.fig);
      p.append(button);
    });
    report.append(p);
  });

  const wording = $("wording");
  wording.replaceChildren(el("h3", "The same, worded by a model"));
  if (data.wording) {
    const { sentences, refused } = data.wording;
    wording.append(el("p", sentences.join(" ")),
      el("p", `Recorded answers of a Claude model, made while building. Code checked the figures: `
        + `${sentences.length} of ${sentences.length + refused.length} sentences passed.`, "small"));
    refused.forEach((r) => wording.append(el("p", `Refused: "${r.sentence}" (${r.why})`, "small")));
  } else {
    wording.append(el("p", "No recorded wording matches these figures, so only the report by code is shown.", "small"));
  }

  $("min-failed").textContent = data.min_failed;
  windows(data.services);
}

function windows(services) {
  const table = $("windows");
  const head = el("tr");
  ["Promise", "Windows", "Burn, long / short", "Limit", "Failed, long", "Result"].forEach((t) => head.append(el("th", t)));
  table.replaceChildren(head);
  const names = { "5m": "5 min", "30m": "30 min", "1h": "1 hour", "6h": "6 hours", "3d": "3 days" };
  services.forEach((s) => {
    s.pairs.forEach((p, i) => {
      const row = el("tr");
      if (i === 0) {
        const cell = el("td", `${s.title}: ${s.promise}. Lasts: ${s.hours_left}. Worst minute: ${s.worst_minute_bad} failed.`);
        cell.rowSpan = s.pairs.length;
        row.append(cell);
      }
      row.append(el("td", `${names[p.long]} and ${names[p.short]}`),
        el("td", `${p.long_burn.toFixed(1)} / ${p.short_burn.toFixed(1)}`),
        el("td", `${p.threshold}`), el("td", p.long_bad.toLocaleString("en-US")),
        el("td", p.fires ? (p.severity === "page" ? "Page" : "Ticket") : "Quiet", p.fires ? "hot" : ""));
      table.append(row);
    });
  });
}

async function openRecords(fig, start = 0) {
  try {
    const data = await api(`/api/records?halfhour=${encodeURIComponent(checked)}&fig=${fig}&start=${start}`);
    const box = $("records");
    const close = el("button", "Close records");
    close.type = "button";
    close.onclick = () => { box.hidden = true; };
    const shown = data.total ? `Lines ${start + 1} to ${start + data.lines.length} of ${data.total.toLocaleString("en-US")}.`
      : "No lines.";
    box.replaceChildren(el("b", data.title), el("div", shown, "small"), el("pre", data.lines.join("\n")), close);
    if (start + data.lines.length < data.total) {
      const more = el("button", "Next lines");
      more.type = "button";
      more.onclick = () => openRecords(fig, start + data.lines.length);
      box.append(" ", more);
    }
    box.hidden = false;
    box.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } catch (error) {
    fail(error);
  }
}

async function askRelease() {
  const service = $("service").value;
  try {
    const data = await api("/api/release", { halfhour: checked, service, ...mended[service] });
    const list = el("ul", undefined, "checks");
    data.checks.forEach((c) => {
      const item = el("li", undefined, c.ok ? "" : "no");
      item.append(el("b", `${c.ok ? "Passed" : "Failed"}: ${c.title}. `), el("span", c.why));
      if (c.mend) {
        const button = el("button", c.mend);
        button.type = "button";
        button.dataset.mend = c.key;
        button.onclick = () => {
          mended[service] = { ...mended[service], [c.key]: true };
          askRelease();
        };
        item.append(el("br"), button);
      } else if (!c.ok) {
        item.append(el("div", "Nothing on this page can mend this: only a fix, and time, bring the allowance back.", "small"));
      }
      list.append(item);
    });
    const title = $("service").selectedOptions[0].textContent;
    $("answer").replaceChildren(
      el("p", data.allowed ? `Let through: ${title} may be released.` : `Refused: do not release ${title} tonight.`,
        data.allowed ? "allowed" : "refused"), list);
  } catch (error) {
    fail(error);
  }
}

async function score() {
  try {
    const s = await api("/api/score");
    if (s.done < s.total) {
      $("score").textContent = `The server has just started and is testing itself on ${s.total} other half hours: ${s.done} done. `
        + "You need not wait.";
      setTimeout(score, 1000);
      return;
    }
    $("score").textContent = `Tested on ${s.total} made-up half hours whose right answer was written down first, ${s.incidents} of them incidents. `
      + `The fixed rules in the code got ${s.right} right, missed ${s.missed} incident${s.missed === 1 ? "" : "s"} and woke someone `
      + `for nothing ${s.woken} time${s.woken === 1 ? "" : "s"}. They pointed at the right starting service in `
      + `${s.origin_right} of the ${s.incidents} incidents, counting any they did not wake anyone for. `
      + `The same author wrote the cases and the rules.`;
    const head = el("tr");
    ["What happened", "Incident?", "Rules said"].forEach((t) => head.append(el("th", t)));
    $("cases").replaceChildren(head, ...s.cases.map((c) => {
      const row = el("tr");
      row.append(el("td", c.what), el("td", c.expected ? "yes" : "no"),
        el("td", c.said ? "yes" : "no", c.said === c.expected ? "" : "hot"));
      return row;
    }));
  } catch (error) {
    $("score").textContent = error.message;
  }
}

// The tour: four steps, each marks the control to use. The last one closes it.
const TOUR = [
  ["1 of 4. Press “Check this half hour”.", () => $("go")],
  ["2 of 4. The answer is at the top. Now press an underlined figure in the report to see its records.", () => document.querySelector("#report .fig")],
  ["3 of 4. Keep “documents” and press “Ask to release”.", () => $("ask-release")],
  ["4 of 4. Press “Try the way back now”: the answer changes.", () => document.querySelector("[data-mend]")],
];
let step = -1;

function tour(next) {
  document.querySelectorAll(".marked").forEach((n) => n.classList.remove("marked"));
  step = next;
  if (step < 0 || step >= TOUR.length) {
    $("tour").hidden = true;
    return;
  }
  const [text, target] = TOUR[step];
  $("tour").hidden = false;
  $("tour-text").textContent = text;
  if (step === 2) $("service").value = "documents";
  const node = target();
  if (node) {
    node.classList.add("marked");
    node.scrollIntoView({ behavior: "smooth", block: "center" });
  }
}

// A step is done when its control is used; wait until the next control is on screen.
document.addEventListener("click", (event) => {
  if (step < 0) return;
  if (step === TOUR.length - 1) {
    if (event.target.closest("[data-mend]")) tour(-1);
    return;
  }
  const done = [
    () => event.target.closest("#go"),
    () => event.target.closest("#report .fig"),
    () => event.target.closest("#ask-release"),
  ][step]();
  if (!done) return;
  const next = step + 1;
  const wait = (tries) => {
    if (TOUR[next][1]() && !$("result").hidden) return tour(next);
    if (tries > 0) setTimeout(() => wait(tries - 1), 200);
  };
  setTimeout(() => wait(25), 200);
});

async function init() {
  $("ask").onsubmit = check;
  $("ask-release").onclick = askRelease;
  $("halfhour").onchange = () => { $("result").hidden = true; $("footer").hidden = true; $("status").textContent = ""; };
  $("service").onchange = () => $("answer").replaceChildren();
  $("tour-start").onclick = () => tour(0);
  $("tour-close").onclick = () => tour(-1);
  $("reset").onclick = () => { window.scrollTo(0, 0); window.location.reload(); };
  score();
  try {
    const data = await api("/api/start");
    data.halfhours.forEach((h) => $("halfhour").add(new Option(h.label, h.key)));
    data.services.forEach((s) => $("service").add(new Option(s.title, s.name)));
    $("halfhour").selectedIndex = 0;
    $("service").value = "documents";
  } catch (error) {
    fail(error);
  }
}
init();
