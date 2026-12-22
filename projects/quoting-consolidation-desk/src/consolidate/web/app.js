const captured = new Set();
let open = "machining";

const money = (n) => Math.round(n).toLocaleString("en-US");

function el(tag, props = {}, ...kids) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids);
  return node;
}

function button(label, onClick, quiet) {
  return el("button", { type: "button", textContent: label, onclick: onClick, className: quiet ? "quiet" : "" });
}

async function load() {
  const res = await fetch("/api/replay", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ captured: [...captured] }),
  });
  if (!res.ok) {
    document.getElementById("totals").textContent = `The replay failed (${res.status}). Reload the page.`;
    return;
  }
  render(await res.json());
}

function render({ products, totals }) {
  document.getElementById("totals").replaceChildren(
    ...[
      [`${totals.mismatched} of ${totals.quotes}`, "past quotes would change"],
      [money(totals.price_gap), "price difference"],
      [totals.unmarked_export_jobs, "export-controlled jobs unmarked"],
      [`${totals.retirable} of ${products.length}`, "systems safe to retire"],
    ].map(([value, label]) => el("div", {}, el("b", { textContent: value }), label)),
  );

  document.getElementById("cards").replaceChildren(
    ...products.map((p) =>
      el(
        "article",
        { className: `card ${p.verdict}${p.key === open ? " open" : ""}` },
        el("h2", { textContent: p.name }),
        el("p", { textContent: `${p.what}. ${p.age_years} years old, ${p.team} team.` }),
        el("p", { className: "verdict", textContent: p.verdict }),
        el("p", { textContent: p.reason }),
        el("p", {
          className: "estimate",
          textContent: `Team estimate ${p.estimate.team_days} days. Rules found: ${p.estimate.rules_days} days, ${p.estimate.unwritten_days} of them written down nowhere.`,
        }),
        button(`Inspect ${p.name}`, () => { open = p.key; render({ products, totals }); }, true),
      ),
    ),
  );

  const p = products.find((x) => x.key === open);
  const titles = Object.fromEntries(p.rules.map((r) => [r.key, r.title]));
  const rules = p.rules.map((r) => {
    const info = el(
      "div",
      {},
      el("b", { textContent: r.title }),
      " ",
      r.written_down ? "" : el("span", { className: "tag", textContent: "not written down" }),
      el("p", { textContent: r.detail }),
      el("small", { textContent: `Found in: ${r.source}. ${r.jobs_affected} past jobs. ${r.days} days to move.` }),
    );
    const toggle = r.captured
      ? button("Undo", () => { captured.delete(r.key); load(); }, true)
      : button(`Move "${r.title}"`, () => { captured.add(r.key); load(); });
    return el("div", { className: "rule" }, info, toggle);
  });

  const head = ["Job", "Material", "Qty", "Legacy price", "Platform price", "Difference", "Lost at the factory", "Why"];
  const body = p.rows.map((row) =>
    el(
      "tr",
      {},
      ...[
        row.job,
        row.material,
        row.quantity,
        money(row.legacy),
        money(row.unified),
        money(row.difference),
        row.dropped.join(", ") || "nothing",
        row.causes.map((key) => titles[key]).join(", "),
      ].map((value) => el("td", { textContent: value })),
    ),
  );
  const table = p.rows.length
    ? el("div", { className: "scroll" }, el("table", {},
        el("thead", {}, el("tr", {}, ...head.map((h) => el("th", { textContent: h })))),
        el("tbody", {}, ...body)))
    : el("p", { textContent: "No quote changes and no field is lost." });

  const all = button(`Move all ${p.name} rules`, () => { p.rules.forEach((r) => captured.add(r.key)); load(); }, true);

  document.getElementById("detail").replaceChildren(
    el("h2", { textContent: `${p.name}: knowledge to move before retiring it` }),
    ...rules,
    all,
    el("h2", { textContent: `Quotes that would change (${p.mismatched})` }),
    table,
    el("h2", { textContent: "Decision note" }),
    el("p", { className: "note", textContent: p.note }),
  );
}

document.getElementById("reset").onclick = () => { captured.clear(); open = "machining"; load(); };
load();
