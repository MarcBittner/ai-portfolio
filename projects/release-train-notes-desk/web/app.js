const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
};
const button = (label, run, cls) => {
  const b = el("button", label, cls);
  b.onclick = run;
  return b;
};

async function call(path, body) {
  const res = await fetch(path, body === undefined ? undefined : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await res.json();
  $("message").textContent = res.ok ? "" : data.detail;
  return res.ok ? data : null;
}

async function act(path) {
  const data = await call(path, {});
  if (data) await render(data);
}

function row(release, f, checks) {
  const tr = el("tr");
  const item = el("td");
  item.append(el("strong", f.id), el("div", f.title), el("small", `${f.kind}, ${f.team} team`));
  const status = el("td");
  status.append(el("span", f.status, `badge ${f.status.split(" ")[0]}`));
  f.reasons.forEach((r) => status.append(el("div", r)));
  const actions = el("td");
  if (!release.published) {
    const path = `/api/features/${f.id}`;
    if (f.build_days) actions.append(button("Mark built", () => act(`${path}/built`)));
    else Object.entries(checks).filter(([k]) => !f.checks.includes(k))
      .forEach(([k, label]) => actions.append(button(label, () => act(`${path}/checks/${k}`))));
    if (f.blocker) actions.append(button("Clear blocker", () => act(`${path}/unblock`)));
    if (release.id === "27.1") actions.append(button("Move to 27.2", () => act(`${path}/move`)));
  }
  tr.append(item, status, actions);
  return tr;
}

async function render(board) {
  $("releases").replaceChildren(...board.releases.map((r) => {
    const s = el("section");
    const h = el("h2", `${r.name} `);
    h.append(el("span", r.verdict, `badge ${r.verdict}`));
    const summary = el("p", `Ships ${r.ship}, ${r.working_days} working days from now. ${r.not_ready} of ${r.features.length} items not ready.`);
    const table = el("table");
    const head = el("tr");
    ["Item", "Readiness", "Actions"].forEach((t) => head.append(el("th", t)));
    table.append(head, ...r.features.map((f) => row(r, f, board.checks)));
    const wrap = el("div", undefined, "scroll");
    wrap.append(table);
    s.append(h, summary, wrap);
    if (!r.published) {
      const publish = button("Publish release notes", () => act(`/api/releases/${r.id}/publish`), "primary");
      publish.disabled = r.verdict !== "Go";
      s.append(publish);
    }
    return s;
  }));
  $("standup").replaceChildren(...board.standup.map((t) => el("li", t)));

  const first = board.releases[0];
  const text = await call("/api/releases/27.1/preview");
  if (!text) return;
  const state = first.published ? "Published. The release is locked." : "Preview. Nothing is published until every item is ready.";
  const parts = [el("p", state), el("pre", text.notes)];
  [["customers", "Customer announcement"], ["support", "Support briefing"], ["stakeholders", "Stakeholder summary"]]
    .forEach(([key, label]) => parts.push(el("h3", label), el("pre", text[key])));
  $("notes").replaceChildren(...parts);
}

$("reset").onclick = async () => {
  await act("/api/reset");
  $("draft").value = "";
  $("problems").replaceChildren();
};
$("sample").onclick = () => {
  $("draft").value = [
    "What is new in 27.1",
    "- Sign in with your company account (HUB-101)",
    "- Filter the usage dashboard by team (HUB-104)",
    "- Cloud accounts are now set up automatically (HUB-107)",
    "- Lots of speed improvements",
  ].join("\n");
};
$("check").onclick = async () => {
  const result = await call("/api/releases/27.1/check-draft", { text: $("draft").value });
  if (!result) return;
  const lines = result.ok ? ["The draft matches the release."] : result.problems;
  $("problems").replaceChildren(...lines.map((t) => el("li", t)));
};

call("/api/board").then((b) => b && render(b));
