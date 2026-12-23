const $ = (id) => document.getElementById(id);
let steps = [], selected = "eu-token", actions = [], view;

function el(tag, attrs = {}, ...kids) {
  const node = Object.assign(document.createElement(tag), attrs);
  node.append(...kids);
  return node;
}

async function send(next) {
  const res = await fetch("api/shift", { method: "POST", body: JSON.stringify({ steps: next }) });
  const body = await res.json();
  $("error").hidden = res.ok;
  if (!res.ok) { $("error").textContent = body.error; return; }
  steps = next;
  view = body;
  render();
}

const burnNow = (c) => c.windows[0].short.toFixed(1) + "x";

function table(head, rows) {
  return el("div", { className: "scroll" }, el("table", {},
    el("thead", {}, el("tr", {}, ...head.map((h) => el("th", {}, h)))),
    el("tbody", {}, ...rows.map((r) => el("tr", {}, ...r.map((v) => el("td", {}, v)))))));
}

const list = (items) => el("ul", {}, ...items.map((t) => el("li", {}, t)));
const shares = (title, rows) => el("div", {}, el("h3", {}, title), table(["Name", "Share"], rows.map((s) => [s.name, s.percent + "%"])));

function detail(c) {
  const peak = Math.max(...c.chart, 0.5);
  const chart = el("div", { className: "chart" }, ...c.chart.map((v) => {
    const bar = el("i", { title: v.toFixed(2) + "% failing" });
    bar.style.height = (v / peak) * 100 + "%";
    return bar;
  }));
  const parts = [
    el("h2", {}, `${c.region.toUpperCase()} ${c.endpoint}`),
    el("p", {}, `${c.failedRequests.toLocaleString("en-US")} failed requests. ${c.budgetUsedPercent.toFixed(1)}% of the 30 day error budget used.`),
    chart,
    el("div", { className: "axis" }, el("span", {}, "6 hours ago"), el("span", {}, `peak ${Math.max(...c.chart).toFixed(1)}% failing`), el("span", {}, "now")),
    el("h3", {}, "Alert rules (both windows must be over the limit to page)"),
    table(["Rule", "Long window", "Short window", "Limit"], c.windows.map((w) => [
      w.rule,
      `${w.long.toFixed(1)}x over ${w.longMinutes / 60}h`,
      `${w.short.toFixed(1)}x over ${w.shortMinutes}m`,
      w.threshold + "x",
    ])),
    el("div", { className: "facts" }, shares("Errors by cause", c.causes), shares("Errors by tenant", c.tenants)),
    el("h3", {}, "Recent changes"),
    list(c.changes),
  ];
  if (c.status === "watching") {
    parts.push(el("p", {}, "Only the 5 minute window is high, so nobody is paged."));
  } else {
    if (c.status !== "resolved") {
      parts.push(el("h3", {}, "Act"), el("div", { className: "actions" }, ...actions.map((a) =>
        el("button", { onclick: () => send([...steps, { incident: c.id, action: a.id }]) }, a.label))));
    }
    if (c.history.length) parts.push(el("h3", {}, "What you did"), list(c.history));
    if (c.status !== "resolved") {
      parts.push(el("p", {}, el("button", { className: "primary", onclick: () => send([...steps, { resolve: c.id }]) }, "Resolve"),
        c.canResolve ? " The alert has cleared." : " Refused until the short window is under the limit."));
    } else {
      parts.push(el("h3", {}, "Review draft"), el("pre", { id: "review" }, c.postmortem));
    }
  }
  $("detail").replaceChildren(...parts);
}

function render() {
  $("now").textContent = view.now;
  $("alerts").replaceChildren(...view.cards.map((c) => el("tr", { className: c.id === selected ? "selected" : "" },
    el("td", {}, `${c.region.toUpperCase()} ${c.endpoint}`),
    el("td", { className: "state " + c.status }, c.status === "watching" ? "no page" : c.status),
    el("td", {}, c.since),
    el("td", {}, burnNow(c)),
    el("td", {}, el("button", { onclick: () => { selected = c.id; render(); } }, "Open")))));
  detail(view.cards.find((c) => c.id === selected));
  $("handoff").textContent = view.handoff;
}

$("wait").onclick = () => send([...steps, { wait: 5 }]);
$("restart").onclick = () => { selected = "eu-token"; send([]); };
fetch("api/actions").then((r) => r.json()).then((a) => { actions = a; send([]); });
