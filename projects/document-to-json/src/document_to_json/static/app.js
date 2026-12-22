const el = (id) => document.getElementById(id);
const labels = { ok: "OK", needs_review: "Needs review", rejected: "Rejected" };

const cell = (tag, text, className = "") => {
  const node = document.createElement(tag);
  node.textContent = text ?? "—";
  node.className = className;
  return node;
};

const table = (id, head, rows) => {
  const node = el(id);
  node.replaceChildren();
  if (!rows.length) return;
  const header = node.insertRow();
  header.append(...head.map((text) => cell("th", text)));
  rows.forEach((row) => {
    const tr = node.insertRow();
    tr.append(...row.map((value) => (value instanceof Node ? value : cell("td", value))));
  });
};

const clear = () => {
  el("reasons").replaceChildren();
  ["fields", "items", "checks"].forEach((id) => el(id).replaceChildren());
};

const summarise = (text, status) => {
  el("summary").textContent = text;
  el("summary").className = status;
};

const showDocument = (result) => {
  const kind = result.type?.replace("_", " ") ?? "unknown type";
  summarise(`${labels[result.status]}: ${kind} (id ${result.id})`, result.status);
  el("reasons").append(...result.reasons.map((reason) => cell("li", reason)));
  table("fields", ["Field", "Value", "Line"], Object.entries(result.data ?? {}).map(
    ([name, value]) => [name, value, result.source_lines[name]]));
  table("items", ["Qty", "Item", "Unit price", "Amount"], (result.items ?? []).map(
    (i) => [i.quantity, i.description, i.unit_price, i.amount]));
  table("checks", ["Check", "Result", "Detail"], (result.checks ?? []).map(
    (c) => [c.name, cell("td", c.passed ? "pass" : "FAIL", c.passed ? "ok" : "rejected"), c.detail]));
};

const showBatch = ({ counts, milliseconds, results }) => {
  summarise(`${results.length} documents in ${milliseconds} ms: ${counts.ok} OK, `
    + `${counts.needs_review} need review, ${counts.rejected} rejected`, "");
  table("fields", ["#", "Type", "Status", "First reason"], results.slice(0, 10).map(
    (r, n) => [n + 1, r.type, labels[r.status], r.reasons[0]]));
};

const post = async (url, options, show) => {
  clear();
  summarise("Working…", "");
  try {
    const response = await fetch(url, { method: "POST", ...options });
    const body = await response.json();
    el("raw").textContent = JSON.stringify(body, null, 2).slice(0, 20000);
    if (!response.ok) return summarise(body.error, "rejected");
    show(body);
  } catch {
    summarise("The request failed. Try again.", "rejected");
  }
};

const json = (body) => ({ headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

const start = async () => {
  const samples = await (await fetch("/api/v1/samples")).json();
  Object.entries(samples).forEach(([name, text]) => {
    const button = cell("button", name);
    button.onclick = () => { el("text").value = text; };
    el("samples").append(button);
  });
  el("text").value = Object.values(samples)[0];
  el("extract").onclick = () => post("/api/v1/documents", json({ text: el("text").value }), showDocument);
  el("batch").onclick = () => {
    const all = Object.values(samples);
    const documents = Array.from({ length: 500 }, (_, n) => all[n % all.length]);
    post("/api/v1/documents/batch", json({ documents }), showBatch);
  };
  el("pdf").onchange = ({ target }) => {
    const form = new FormData();
    form.append("file", target.files[0]);
    post("/api/v1/documents", { body: form }, showDocument);
    target.value = "";
  };
};

start();
