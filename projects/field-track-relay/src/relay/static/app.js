const $ = (id) => document.getElementById(id);
const session = localStorage.getItem("relay-session") || crypto.randomUUID();
localStorage.setItem("relay-session", session);
let sources = {};

function el(tag, text, attrs = {}) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  return node;
}

async function call(path, body, method = "POST") {
  const response = await fetch(path, {
    method,
    headers: { "X-Session": session, "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof data.detail === "string" ? data.detail : "check the values and try again";
    $("status").textContent = `Not done: ${detail}`;
    throw new Error(detail);
  }
  return data;
}

function drawMap(messages) {
  const svg = $("map");
  svg.replaceChildren();
  const add = (tag, attrs, text) => {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
    if (text) node.textContent = text;
    svg.append(node);
  };
  for (let x = 50; x < 400; x += 50) add("line", { x1: x, y1: 0, x2: x, y2: 260, stroke: "#222b1d" });
  for (let y = 52; y < 260; y += 52) add("line", { x1: 0, y1: y, x2: 400, y2: y, stroke: "#222b1d" });
  const placed = messages.filter((m) => m.track && m.status !== "rejected");
  for (const m of placed) {
    const x = ((m.track.lon + 116.48) / 0.055) * 400;
    const y = ((34.537 - m.track.lat) / 0.037) * 260;
    add("circle", { cx: x, cy: y, r: 5, class: m.status });
    const near = x > 300;
    add("text", { x: near ? x - 8 : x + 8, y: y + 3, "text-anchor": near ? "end" : "start" },
      m.source === "idcheck" ? m.track.uid.split(".")[1] : m.track.label);
  }
  if (!placed.length) add("text", { x: 200, y: 130, "text-anchor": "middle" }, "Nothing on the map yet");
}

function drawAdapters(data) {
  $("adapters").replaceChildren(...Object.entries(data.sources).map(([key, source]) => {
    const form = el("form", undefined, { class: "adapter" });
    const waiting = data.messages.filter((m) => m.source === key && m.status === "rejected").length;
    form.append(el("strong", waiting ? `${source.name}: ${waiting} rejected` : source.name));
    const inputs = {};
    for (const [field, label] of [["id", "Id field"], ["lat", "Latitude field"], ["lon", "Longitude field"], ["scale", "Divide by"]]) {
      const wrap = el("label", label);
      const input = el("input", undefined, field === "scale" ? { type: "number", min: "1", step: "any" } : { maxlength: "40" });
      input.value = source.mapping[field];
      input.required = true;
      input.setAttribute("aria-label", `${source.name} ${label}`);
      inputs[field] = input;
      wrap.append(input);
      form.append(wrap);
    }
    form.append(el("button", "Save and replay", { "aria-label": `Save and replay ${source.name}` }));
    form.onsubmit = async (event) => {
      event.preventDefault();
      render(await call(`/api/adapters/${key}`, {
        id: inputs.id.value, lat: inputs.lat.value, lon: inputs.lon.value, scale: Number(inputs.scale.value),
      }));
    };
    return form;
  }));
}

async function open(seq) {
  const data = await call(`/api/messages/${seq}`, undefined, "GET");
  $("detail").hidden = false;
  $("detail-title").textContent = `Report ${seq}`;
  $("raw").textContent = JSON.stringify(data.raw, null, 2);
  $("cot").textContent = data.cot || `Not converted: ${data.reason}`;
  $("grpc").textContent = data.grpc || "Not converted";
}

function render(data) {
  sources = data.sources;
  $("status").textContent = data.message;
  $("link").value = data.link;
  const count = (status) => data.messages.filter((m) => m.status === status).length;
  $("counts").replaceChildren(...[["delivered", "Delivered"], ["queued", "Waiting"], ["rejected", "Rejected"]].map(([key, label]) => {
    const item = el("li");
    item.append(el("b", count(key)), label);
    return item;
  }));
  drawMap(data.messages);
  drawAdapters(data);
  $("rows").replaceChildren(...data.messages.map((m) => {
    const row = el("tr");
    const status = { delivered: "Delivered", queued: "Waiting", rejected: "Rejected" }[m.status];
    row.append(el("td", m.seq), el("td", sources[m.source].name),
      el("td", m.status === "rejected" ? m.reason : m.track.label, m.status === "rejected" ? { class: "why" } : {}),
      el("td", status), el("td", m.status === "rejected" ? "-" : m.priority === 1 ? "Urgent" : "Routine"),
      el("td", m.bytes || "-"));
    const button = el("button", "View", { class: "quiet", "aria-label": `View report ${m.seq}` });
    button.onclick = () => open(m.seq);
    const cell = el("td");
    cell.append(button);
    row.append(cell);
    return row;
  }));
  $("notes").replaceChildren(...data.notes.map((n) => el("li", `${n.who}: ${n.text}`)));
}

$("receive").onclick = async () => render(await call("/api/receive"));
$("send").onclick = async () => render(await call("/api/send"));
$("reset").onclick = async () => {
  $("detail").hidden = true;
  render(await call("/api/reset"));
};
$("link").onchange = async () => render(await call("/api/link", { link: $("link").value }));
$("note").onsubmit = async (event) => {
  event.preventDefault();
  render(await call("/api/notes", { who: $("who").value, text: $("text").value }));
  $("text").value = "";
};
$("report").href = `/api/report?session=${session}`;
call("/api/state", undefined, "GET").then(render);
