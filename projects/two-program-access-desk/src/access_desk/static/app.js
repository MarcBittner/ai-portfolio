let data;
const $ = (id) => document.getElementById(id);

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key.startsWith("on")) node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.filter((c) => c !== null && c !== false));
  return node;
}

async function call(path, body) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });
  const json = await res.json();
  $("message").textContent = res.ok ? "" : json.detail;
  if (res.ok) {
    data = json;
    render();
  }
  return res.ok ? json : null;
}

function stat(value, label) {
  return el("div", { class: `stat ${value ? "bad" : "good"}` }, el("b", {}, String(value)), label);
}

function accessRow(row) {
  const note = el("input", { type: "text", "aria-label": `Reason for ${row.name}, ${row.app}`, id: `note-${row.id}`,
    placeholder: row.manual ? "What you removed" : "Why" });
  const decide = (decision) => call(`/api/access/${row.id}`, { decision, note: note.value });
  let action;
  if (!row.active) action = el("span", {}, "Removed");
  else if (row.decision === "keep") action = el("span", {}, "Kept");
  else action = el("span", {},
    el("button", { onclick: () => decide("keep") }, "Keep"), " ",
    el("button", { onclick: () => decide("remove") }, "Remove"));
  const open = row.active && !row.decision;
  return el("tr", { "data-account": row.id },
    el("td", {}, row.name),
    el("td", {}, row.app, el("small", {}, row.side)),
    el("td", {}, row.role),
    el("td", {}, ...row.flags.map((f) => el("span", { class: "flag" }, f))),
    el("td", {}, open ? note : row.note),
    el("td", {}, action));
}

function controlRow(c) {
  const result = c.passing
    ? el("span", { class: "pass" }, "Pass")
    : el("details", {}, el("summary", { class: "fail" }, `${c.failing.length} exception${c.failing.length > 1 ? "s" : ""}`),
        ...c.failing.map((f) => el("small", {}, f)));
  let finding = null;
  if (c.finding && c.finding.state === "closed") finding = el("span", { class: "pass" }, "Closed and verified");
  else if (c.finding) finding = el("span", {}, el("small", {}, c.finding.plan),
    el("button", { onclick: () => call(`/api/findings/${c.id}/verify`) }, "Verify fix"));
  else if (!c.passing) {
    const plan = el("input", { type: "text", "aria-label": `Plan for ${c.name}`, placeholder: "Fix and due date" });
    finding = el("span", {}, plan, " ",
      el("button", { onclick: () => call(`/api/findings/${c.id}`, { plan: plan.value }) }, "Raise finding"));
  }
  return el("tr", { "data-control": c.id },
    el("td", {}, c.name, el("small", {}, `${c.criterion} · ${c.owner} · ${c.evidence} evidence`)),
    el("td", {}, c.Kestrel), el("td", {}, c.Tidewater), el("td", {}, result), el("td", {}, finding));
}

async function offboard(person) {
  const json = await call(`/api/offboard/${person.id}`);
  if (!json) return;
  $("steps").replaceChildren(...json.steps.map((s) => el("li", {}, `${s.step}: ${s.result}`)));
}

function render() {
  const s = data.summary;
  $("stats").replaceChildren(
    stat(s.leaver_accounts, "accounts still on for people who left"),
    stat(s.undecided, "accounts not yet reviewed"),
    stat(s.failing_controls, `of ${s.controls} controls have exceptions`));
  $("leavers").replaceChildren(...data.leavers.map((p) => {
    const left = data.access.filter((a) => a.person === p.id && a.active).length;
    return el("p", {}, `${p.name} (${p.company}, ${p.team}), last day ${p.last_day}: ${left} account${left === 1 ? "" : "s"} on `,
      el("button", { class: "primary", onclick: () => offboard(p) }, `Offboard ${p.name}`));
  }));
  const flagged = $("flagged").checked;
  const touched = new Set([...document.querySelectorAll("tr[data-account]")].map((r) => r.dataset.account));
  $("access").replaceChildren(...data.access
    .filter((a) => !flagged || a.flags.length || (touched.has(a.id) && (!a.active || a.decision)))
    .map(accessRow));
  $("controls").replaceChildren(...data.controls.map(controlRow));
  $("log").replaceChildren(...(data.log.length
    ? data.log.map((e) => el("li", {}, `${e.subject}: ${e.action} (${e.controls.join(", ")})`))
    : [el("li", {}, "Nothing recorded yet.")]));
}

async function load() {
  data = await (await fetch("/api/state")).json();
  render();
}

$("flagged").onchange = render;
$("reset").onclick = async () => {
  $("steps").replaceChildren();
  $("access").replaceChildren();
  await call("/api/reset");
};
load();
