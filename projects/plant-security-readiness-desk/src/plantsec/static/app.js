const fresh = () => ({ fixed: [], received: [], proposed: [], team: {} });
let state = fresh();
let catalog;
const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const row = (...cells) => {
  const tr = el("tr");
  for (const c of cells) {
    const td = el("td");
    td.append(...[c].flat());
    tr.append(td);
  }
  return tr;
};
const button = (label, onClick) => {
  const b = el("button", label, "small");
  b.type = "button";
  b.onclick = onClick;
  return b;
};

async function render() {
  const res = await fetch("/api/assess", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(state),
  });
  if (!res.ok) throw new Error(`review failed (${res.status})`);
  const data = await res.json();

  $("gates").replaceChildren(...data.milestones.map((m) => {
    const card = el("div", undefined, `gate ${m.status === "at risk" ? "risk" : m.status === "on plan" ? "plan" : ""}`);
    card.append(el("span", `${m.name}, ${m.weeks} weeks away`), el("b", m.status),
      el("span", `${m.blockers.length} open items. ${m.basis}.`));
    if (m.short.length) card.append(el("div", `Not enough people: ${m.short.map((s) => s.name).join(", ")}`, "why"));
    return card;
  }));

  $("flows").replaceChildren(...data.flows.map((f) => {
    const name = [el("div", f.name), el("div", f.how === "media" ? "removable media" : "network", "why")];
    const route = `${f.src_name} → ${f.dst_name}`;
    if (!f.findings.length) return row(name, route, el("span", "Meets standard", "tag"), "");
    const detail = f.findings.map((x) => {
      const d = el("div");
      d.append(el("strong", x.rule), el("div", `${x.why} (NIST SP 800-171 ${x.ref})`, "why"));
      return d;
    });
    detail.push(el("div", f.plan), button("Apply fix", () => { state.fixed.push(f.id); render(); }));
    return row(name, route, el("span", "Breaks standard", "tag bad"), detail);
  }));

  const open = new Map();
  for (const m of data.milestones) {
    for (const b of m.blockers) {
      const item = open.get(b.id) || { ...b, blocks: [] };
      item.blocks.push(m.name);
      open.set(b.id, item);
    }
  }
  $("blockers").replaceChildren(...[...open.values()].map((b) => row(
    b.title, b.blocks.join(", "), b.ref, catalog.roles[b.role], `${b.weeks} person-weeks`,
    b.kind === "evidence"
      ? button("Mark evidence received", () => { state.received.push(b.id); render(); })
      : el("span", "Fix in section 1", "why"),
  )));
  if (!open.size) $("blockers").replaceChildren(row("Nothing is open.", "", "", "", "", ""));

  $("team").replaceChildren(...Object.entries(catalog.roles).map(([key, label]) => {
    const wrap = el("label", label);
    const input = el("input");
    input.type = "number";
    input.min = 0;
    input.max = 20;
    input.name = key;
    input.value = data.team[key];
    input.onchange = () => { state.team[key] = Math.max(0, Math.min(20, Math.round(Number(input.value) || 0))); render(); };
    wrap.append(input);
    return wrap;
  }));
  $("brief").textContent = data.brief;
}

async function start() {
  catalog = await (await fetch("/api/catalog")).json();
  const form = $("propose");
  for (const sel of [form.src, form.dst]) {
    for (const [value, label] of Object.entries(catalog.zones)) sel.add(new Option(label, value));
  }
  form.src.value = "internet";
  form.dst.value = "corp";
  for (const [key, label] of Object.entries(catalog.controls)) {
    const wrap = el("label");
    const box = el("input");
    box.type = "checkbox";
    box.value = key;
    wrap.append(box, label);
    $("controls").append(wrap);
  }
  form.onsubmit = (event) => {
    event.preventDefault();
    if (form.src.value === form.dst.value) { $("formerror").textContent = "Pick two different zones."; return; }
    if (state.proposed.length >= 20) { $("formerror").textContent = "Reset the sample plant to add more."; return; }
    $("formerror").textContent = "";
    state.proposed.push({
      name: form.elements.name.value, src: form.src.value, dst: form.dst.value, how: form.how.value,
      controls: [...form.querySelectorAll("input[type=checkbox]:checked")].map((b) => b.value),
    });
    render();
  };
  $("reset").onclick = () => { state = fresh(); form.reset(); form.src.value = "internet"; form.dst.value = "corp"; render(); };
  $("copy").onclick = async () => {
    await navigator.clipboard.writeText($("brief").textContent);
    $("copy").textContent = "Copied";
    setTimeout(() => ($("copy").textContent = "Copy brief"), 1500);
  };
  await render();
}

start();
