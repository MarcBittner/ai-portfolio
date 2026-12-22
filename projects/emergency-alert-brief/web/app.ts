import type { Blocked, Fact, Incident } from "../src/types.js";
import type { Row } from "../src/eval.js";

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const esc = (s: unknown) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]!);
const added: { note: string; near: string }[] = [];
let incidents: Incident[] = [];
let selected = "";
let reading: { id: string; model: boolean; facts: Fact[]; blocked: Blocked[]; why?: string } | null = null;

async function post<T>(url: string, body: unknown): Promise<T> {
  const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error(`request failed: ${r.status}`);
  return r.json() as Promise<T>;
}

function factRows(facts: Fact[]): string {
  return facts
    .map((f) => `<tr><td>${esc(f.field)}</td><td><b>${esc(f.value)}</b></td><td>“${esc(f.quote)}”<small>${esc(f.alertId)} · ${f.by === "model" ? "AI reading" : f.by === "device" ? "device data" : "text rule"}</small></td></tr>`)
    .join("");
}

function card(i: Incident): string {
  const l = i.location;
  const ai =
    reading?.id !== i.id
      ? ""
      : !reading.model
        ? `<p class="note" id="aiResult">The model did not answer (${esc(reading.why)}). The brief above uses device data and text rules only.</p>`
        : `<div id="aiResult"><h3>What the AI read</h3>${reading.facts.length ? `<div class="scroll"><table>${factRows(reading.facts)}</table></div>` : "<p>No fact passed the check.</p>"}
           <h3>Stopped by the check</h3>${reading.blocked.length ? `<ul>${reading.blocked.map((b) => `<li><b>${esc(b.field)}: ${esc(b.value)}</b> “${esc(b.quote)}”, ${esc(b.reason)}</li>`).join("")}</ul>` : "<p>Nothing this time.</p>"}</div>`;
  return `<h2><span class="p p${i.priority}">P${i.priority}</span> ${esc(i.type.toUpperCase())} · ${esc(l.address)}</h2>
  <p>${l.lat.toFixed(5)}, ${l.lon.toFixed(5)} · within ${l.accuracyM} m, from ${esc(l.from)}${l.accuracyM > 100 ? ' <b class="warn">Location is rough: confirm it.</b>' : ""}</p>
  <p><b>Send:</b> ${esc(i.send.join(", ") || "not decided")}</p>
  <h3>Ask first</h3>${i.ask.length ? `<ol>${i.ask.map((q) => `<li>${esc(q)}</li>`).join("")}</ol>` : "<p>Nothing missing.</p>"}
  <h3>Facts and where each came from</h3><div class="scroll"><table>${factRows(i.facts)}</table></div>
  <h3>Alerts joined (${i.alerts.length})</h3><ul>${i.alerts.map((a) => `<li><small>${esc(a.at)} ${esc(a.source)}</small> ${esc(a.note)}</li>`).join("")}</ul>
  <button id="ai">Read the messages with AI</button>${ai}`;
}

function draw() {
  $("queue").innerHTML = incidents
    .map((i) => `<button class="item${i.id === selected ? " on" : ""}" data-id="${i.id}"><span class="p p${i.priority}">P${i.priority}</span> <b>${esc(i.type)}</b> ${esc(i.location.address)}<small>${esc(i.alerts[0]!.at)} · ${i.alerts.length} alert${i.alerts.length > 1 ? "s" : ""}</small></button>`)
    .join("");
  const current = incidents.find((i) => i.id === selected)!;
  $("card").innerHTML = card(current);
  $("queue").querySelectorAll<HTMLButtonElement>("button").forEach((b) => b.addEventListener("click", () => { selected = b.dataset.id!; reading = null; draw(); }));
  $<HTMLButtonElement>("ai").addEventListener("click", async (event) => {
    const button = event.target as HTMLButtonElement;
    button.disabled = true;
    button.textContent = "Reading, up to 45 seconds…";
    const id = selected;
    reading = { id, ...(await post<Omit<NonNullable<typeof reading>, "id">>("/api/read", { added, incident: id })) };
    draw();
  });
}

async function load() {
  const data = await post<{ incidents: Incident[]; alerts: number }>("/api/incidents", { added });
  incidents = data.incidents;
  if (!incidents.some((i) => i.id === selected)) selected = incidents[0]!.id;
  $("count").textContent = `${data.alerts} alerts became ${incidents.length} incidents`;
  $<HTMLSelectElement>("near").innerHTML = incidents.map((i) => `<option value="${i.id}">${esc(i.type)}, ${esc(i.location.address)}</option>`).join("");
  draw();
}

$<HTMLFormElement>("add").addEventListener("submit", async (event) => {
  event.preventDefault();
  const note = $<HTMLInputElement>("note").value.trim();
  if (!note) return;
  added.push({ note, near: $<HTMLSelectElement>("near").value });
  const id = `V${added.length}`;
  await load();
  selected = incidents.find((i) => i.alerts.some((a) => a.id === id))?.id ?? selected;
  $<HTMLInputElement>("note").value = "";
  draw();
});

async function measure() {
  const rows = (await (await fetch("/api/eval")).json()) as Row[];
  $("eval").innerHTML = `<table><tr><th>Version</th><th>Cards to read</th><th>Facts found</th><th>Wrong facts</th><th>Questions left</th><th>Wrong joins</th><th>Missed joins</th></tr>${rows
    .map((r) => `<tr><td><b>${esc(r.name)}</b><small>${esc(r.change)}</small></td><td>${r.cards}</td><td>${r.factsFound} of ${r.factsTotal}</td><td>${r.wrongFacts}</td><td>${r.questions}</td><td>${r.wronglyMerged}</td><td>${r.missedMerges}</td></tr>`)
    .join("")}</table>`;
}

void load();
void measure();
