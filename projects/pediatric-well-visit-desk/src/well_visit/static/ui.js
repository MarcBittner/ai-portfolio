// Small composable pieces: every screen is built from these and the CSS tokens in index.html.
export function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (v !== false && v != null) node.setAttribute(k, v === true ? "" : v);
  }
  node.append(...children.filter((c) => c != null));
  return node;
}

export const Badge = (tone, text) => el("span", { class: `badge badge-${tone}` }, text);
export const Row = (tone, label, title, detail) =>
  el("li", { class: "row" }, Badge(tone, label), el("span", {}, el("strong", {}, title), detail ? ` · ${detail}` : ""));
export const List = (rows, empty) => (rows.length ? el("ul", { class: "list" }, ...rows) : el("p", { class: "muted" }, empty));
export const Section = (title, body) => el("section", {}, el("h3", {}, title), body);

export function GrowthChart(weights) {
  const NS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", "0 0 320 120");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", "Weight percentile by age: " + weights.map(([a, p]) => `${a} months, ${p}`).join("; "));
  const add = (tag, attrs, text) => {
    const n = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    if (text) n.textContent = text;
    svg.append(n);
  };
  const first = weights[0][0], span = weights.at(-1)[0] - first || 1;
  const x = (a) => 34 + ((a - first) / span) * 260, y = (p) => 100 - p * 0.9;
  for (const p of [10, 50, 90]) {
    add("line", { x1: 30, x2: 305, y1: y(p), y2: y(p), class: "grid" });
    add("text", { x: 4, y: y(p) + 4, class: "axis" }, String(p));
  }
  add("polyline", { points: weights.map(([a, p]) => `${x(a)},${y(p)}`).join(" "), class: "trace" });
  for (const [a, p] of weights) {
    add("circle", { cx: x(a), cy: y(p), r: 3.5, class: "dot" });
    add("text", { x: x(a) - 10, y: 116, class: "axis" }, `${a} mo`);
  }
  return svg;
}
