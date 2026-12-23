interface Table { id: number; name: string; area: string; cuisine: string; price: number; quiet: boolean; time: number; seats: number; source: string }
interface Filters { party: number; area: string | null; cuisine: string | null; maxPrice: number | null; quiet: boolean | null; after: number | null }
interface State {
  reservations: { id: number; guest: string; party: number; deposit: number; name: string; time: number }[];
  venues: { key: string; name: string; area: string; hidden: boolean }[];
  events: { at: string; text: string }[];
  feeds: { read: number; duplicates: number; tables: number; rejected: { source: string; reason: string; row: string }[] };
}

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
const clock = (t: number) => `${((Math.floor(t / 60) + 11) % 12) + 1}:${String(t % 60).padStart(2, "0")} ${t >= 720 ? "PM" : "AM"}`;
let asked = "";
let filters: Filters | null = null;
let party = 2;

async function post(path: string, body: unknown) {
  const res = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  return res.json();
}

function el(tag: string, text: string) {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
}

function button(text: string, run: () => void, plain = false) {
  const b = el("button", text) as HTMLButtonElement;
  b.type = "button";
  if (plain) b.className = "plain";
  b.onclick = run;
  return b;
}

function fill(id: string, head: string[], rows: (string | Node)[][], empty: string) {
  const table = $(id);
  table.replaceChildren();
  if (!rows.length) {
    table.append(el("caption", empty));
    return;
  }
  const tr = document.createElement("tr");
  tr.append(...head.map((h) => el("th", h)));
  table.append(tr);
  for (const row of rows) {
    const line = document.createElement("tr");
    for (const cell of row) {
      const td = document.createElement("td");
      td.append(cell);
      line.append(td);
    }
    table.append(line);
  }
}

async function search() {
  if (!asked) return;
  const out: { filters: Filters; by: string; tables: Table[] } = await post("/api/ask", { text: asked });
  const f = (filters = out.filters);
  party = f.party;
  const parts = [
    `party of ${f.party}`, f.area, f.cuisine, f.quiet === null ? null : f.quiet ? "quiet" : "lively",
    f.after === null ? null : `from ${clock(f.after)}`, f.maxPrice === null ? null : `up to ${"$".repeat(f.maxPrice)}`,
  ].filter(Boolean);
  $("read").textContent = `Understood as: ${parts.join(", ")}. Read by ${out.by === "model" ? "a language model, checked against your words" : "built-in rules (no model answered)"}.`;
  show(out.tables);
}

async function reload() {
  if (filters) show((await post("/api/search", filters)).tables);
}

function show(tables: Table[]) {
  fill(
    "tables",
    ["Time", "Restaurant", "", "Area", "Food", "Price", "Room", "Seats", "Seen on"],
    tables.map((t) => [clock(t.time), t.name, button("Book", () => book(t.id)), t.area, t.cuisine, "$".repeat(t.price), t.quiet ? "quiet" : "lively", String(t.seats), t.source]),
    "No open table matches. Try a later time or another area.",
  );
}

async function book(slotId: number) {
  const guest = $<HTMLInputElement>("guest").value;
  const out = await post("/api/reserve", { slotId, guest, party, requestKey: `${slotId}:${guest}:${Date.now()}` });
  $("result").textContent = out.message;
}

async function refresh() {
  const s: State = await (await fetch("/api/state")).json();
  fill(
    "reservations",
    ["Time", "Restaurant", "", "Guest", "Party", "Deposit"],
    s.reservations.map((r) => [clock(r.time), r.name, button("Cancel", () => void post("/api/cancel", { id: r.id }), true), r.guest, String(r.party), `$${r.deposit}`]),
    "Nothing booked yet.",
  );
  $("events").replaceChildren(...s.events.map((e) => el("li", `${new Date(e.at).toLocaleTimeString()} ${e.text}`)));
  $("feeds").textContent = `${s.feeds.read} rows from 3 feeds became ${s.feeds.tables} tables. ${s.feeds.duplicates} duplicates merged, ${s.feeds.rejected.length} rows rejected:`;
  $("rejected").replaceChildren(...s.feeds.rejected.map((r) => el("li", `${r.source}: ${r.row}, ${r.reason}`)));
  fill(
    "venues",
    ["Restaurant", "", "Area", "Shown"],
    s.venues.map((v) => [v.name, button(v.hidden ? "Restore" : "Hide", () => void post("/api/venue", { key: v.key, hidden: !v.hidden }), true), v.area, v.hidden ? "no" : "yes"]),
    "No venues.",
  );
}

$("ask").onsubmit = (e) => {
  e.preventDefault();
  asked = $<HTMLInputElement>("text").value;
  $("result").textContent = "";
  $("read").textContent = "Reading your request…";
  void search();
};
$("reset").onclick = () => {
  $("result").textContent = "";
  void post("/api/reset", {});
};

// Re-run the last search with the filters already read, so live changes do not call the model again.
new EventSource("/api/live").onmessage = () => {
  void refresh();
  void reload();
};
asked = $<HTMLInputElement>("text").value;
void refresh();
void search();
