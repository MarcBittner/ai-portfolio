const KEEP = "stock-push";
const TABLES = ["stock", "products", "channels", "listings"];
const START = { minute: 16, seed: 2, settings: { penalty: 5, buffer: 2, pace: 1, outage: "" }, tables: null };
const $ = (id) => document.getElementById(id);
const esc = (v) => String(v).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const clock = (m) => `${14 + Math.floor(m / 60)}:${String(m % 60).padStart(2, "0")}`;
const count = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
const some = (v) => (v < 0.05 ? (v > 0 ? "under 0.1" : "0") : v.toFixed(1));

let sample = null;
let state = structuredClone(START);
let hour = null;
let turn = 0;

try { state = { ...state, ...JSON.parse(localStorage.getItem(KEEP)) }; } catch { /* Nothing kept, or not readable. */ }

async function ask(path, body) {
  let r;
  try {
    r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  } catch {
    throw new Error("The server did not answer. Try again in a few seconds.");
  }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(data.detail || `The server answered ${r.status}. Try again.`), { status: r.status });
  return data;
}

function problem(text) {
  $("problem").textContent = text || "";
  $("problem").hidden = !text;
}

/* Changes run one after another, each on the result of the one before, so two quick ones do not undo each other. */
let line = Promise.resolve(true);
function change(part) {
  const mine = ++turn;
  const run = async () => {
    const add = typeof part === "function" ? part(state) : part;
    const wanted = { ...state, ...add, settings: { ...state.settings, ...add.settings } };
    document.body.classList.add("busy");
    try {
      const got = await ask("/api/hour", { ...wanted, tables: wanted.tables || undefined });
      if (add.settings || add.tables !== undefined) $("average").innerHTML = "";
      [state, hour] = [wanted, got];
      try { localStorage.setItem(KEEP, JSON.stringify(state)); } catch { /* Only costs the return to the sample. */ }
      problem("");
      if (!add.tables) $("used").textContent = "";
      if (mine === turn) draw();
      return "";
    } catch (e) {
      if (!add.tables) problem(e.message);
      if (hour) draw();
      return e.message;
    } finally {
      if (mine === turn) document.body.classList.remove("busy");
    }
  };
  return (line = line.then(run));
}

const NAMES = {
  planner: () => ["This planner", "Riskiest first. Each listing holds back what the others are likely to sell."],
  buffer: () => [`Hold back ${state.settings.buffer} everywhere`, "First changed, first sent. A flat reserve on each listing."],
  full: () => ["Show full stock", "First changed, first sent. No reserve."],
};

function score() {
  const scores = Object.values(hour.rules).map((r) => r.score);
  const best = Math.max(...scores) > Math.min(...scores) ? Math.max(...scores) : null;
  $("score").innerHTML = `<div class="scroll"><table class="score"><thead><tr><th>Rule</th><th class="num">Shipped</th><th class="num">Cancelled</th><th class="num">Score</th></tr></thead><tbody>${
    Object.entries(NAMES).map(([key, name]) => {
      const r = hour.rules[key];
      const [title, text] = name();
      return `<tr class="${key}"><td><b>${esc(title)}</b><br><span class="soft">${text}</span></td><td class="num big">${r.sold}</td>
        <td class="num big ${r.cancelled ? "bad" : ""}">${r.cancelled}</td><td class="num big">${r.score}${r.score === best ? '<span class="best">best</span>' : ""}</td></tr>`;
    }).join("")}</tbody></table></div>
    <p class="soft">Orders since 14:00. Score is shipped orders minus ${state.settings.penalty} for each cancelled one. The three rules meet the same buyers.</p>`;
}

function why(row, channel) {
  if (row.real === 0) return `No ${esc(row.part)} left.`;
  const wait = count(row.wait, "minute");
  const parts = [`Limited by ${esc(row.part)}. The other listings sell about ${some(row.others)} of them in the ${wait} before this number can be replaced.`];
  if (channel.delay && row.shows) parts.push("Its own orders while the update travels count too.");
  parts.push(row.held ? `Keep ${row.held} back.` : "Nothing to keep back.");
  return parts.join(" ");
}

function calls() {
  $("calls").innerHTML = hour.channels.map((c) => {
    const rest = c.waiting - (c.go || Math.min(3, c.next.length));
    const head = `<h3>${esc(c.name)} <span class="soft">${count(c.perMinute, "update")} a minute, shown ${c.delay ? `after ${count(c.delay, "minute")}` : "at once"}</span></h3>`;
    if (!c.waiting) return `<div class="channel">${head}<p>No number to change.</p></div>`;
    const away = c.away ? `<p class="bad"><b>Has refused updates for ${count(c.away, "minute")}.</b> The planner expects it to stay away as long again. These go first when it is back:</p>`
      : hour.minute === 60 ? "<p>The hour is over. These were next:</p>" : "";
    const rows = c.next.slice(0, c.go || 3);
    const shown = rows.length > 4 ? rows.slice(0, 4) : rows;
    const more = rest + rows.length - shown.length;
    return `<div class="channel">${head}${away}<div class="scroll"><table class="calls"><thead><tr><th>Listing</th><th class="num">Shows</th><th class="num">In stock</th><th class="num">Send</th><th class="num">Risk</th><th>Why this number</th></tr></thead><tbody>${
      shown.map((r) => `<tr><td><b>${esc(r.product)}</b></td><td class="num" data-name="Shows">${r.shows}</td><td class="num" data-name="In stock">${r.real}</td><td class="num send" data-name="Send">${r.send}</td><td class="num" data-name="Risk">${some(r.score)}</td><td class="soft">${why(r, c)}</td></tr>`).join("")
    }</tbody></table></div>${more ? `<p class="soft">${count(more, "more listing")} with a number to change: ${
      c.go && rows.length > shown.length ? `${rows.length - shown.length} also go now${rest ? `, ${rest} wait` : ""}.` : c.go ? "these wait." : "these come after."}</p>` : ""}</div>`;
  }).join("");
}

function events() {
  $("events").innerHTML = Object.entries(NAMES).map(([key, name]) => {
    const { events: list, cancelled } = hour.rules[key];
    return `<div><h3>${esc(name()[0])}: ${cancelled}</h3>${list.length ? `<ul>${[...list].reverse().map((e) => {
      const l = hour.listings[e.listing];
      const sent = e.sent === null ? "Its number was not updated since 14:00." : `Its last update left at ${clock(e.sent)}.`;
      return `<li><b>${clock(e.minute)}</b> ${esc(l.product)} on ${esc(l.channel)}. ${sent}</li>`;
    }).join("")}</ul>${cancelled > list.length ? `<p class="soft">And ${cancelled - list.length} earlier.</p>` : ""}` : "<p>None.</p>"}</div>`;
  }).join("");
}

function fields() {
  const s = state.settings;
  $("outage").innerHTML = `<option value="">None</option>${hour.channels.map((c) => `<option value="${esc(c.name)}">${esc(c.name)}</option>`).join("")}`;
  for (const k of ["outage", "penalty", "buffer", "pace"]) $(k).value = s[k];
  $("seed").value = state.seed;
}

function draw() {
  $("time").textContent = clock(hour.minute);
  $("caption").textContent = hour.outage && hour.minute > hour.from && hour.minute < hour.to ? `${hour.outage} refuses updates.`
    : hour.minute === 0 ? "The sale starts." : hour.minute === 60 ? "The hour is over." : `Minute ${hour.minute} of the sale hour.`;
  $("next").disabled = $("jump").disabled = $("end").disabled = hour.minute >= 60;
  $("begin").disabled = hour.minute === 0;
  score();
  fields();
  calls();
  events();
}

const go = (minute) => change({ minute });
$("next").onclick = () => change((s) => ({ minute: Math.min(60, s.minute + 1) }));
$("jump").onclick = () => change((s) => ({ minute: Math.min(60, s.minute + 10) }));
$("end").onclick = () => go(60);
$("begin").onclick = () => go(0);

for (const k of ["outage", "penalty", "buffer", "pace", "seed"]) {
  $(k).addEventListener("change", () => {
    const text = $(k).value;
    if (k !== "outage" && (text === "" || !$(k).checkValidity())) {
      const { min, max } = $(k);
      problem(`Use a whole number from ${min} to ${Number(max).toLocaleString("en-US")}.`);
      return;
    }
    const value = k === "outage" ? text : Number(text);
    change(k === "seed" ? { seed: value } : { settings: { [k]: value } });
  });
}

$("many").onclick = async () => {
  $("many").disabled = true;
  $("average").innerHTML = "<p>Playing…</p>";
  const asked = JSON.stringify([state.settings, state.tables]);
  try {
    const m = await ask("/api/many", { settings: state.settings, tables: state.tables || undefined });
    if (asked !== JSON.stringify([state.settings, state.tables])) {
      $("average").innerHTML = "";
      return;
    }
    $("average").innerHTML = `<p><b>Average of ${count(m.hours, "hour")}.</b>${m.hours < 100 ? " Large tables take longer, so it stopped after 8 seconds." : ""}</p>
      <div class="scroll"><table><thead><tr><th>Rule</th><th class="num">Shipped</th><th class="num">Cancelled</th><th class="num">Score</th></tr></thead><tbody>${
      Object.entries(NAMES).map(([k, name]) => `<tr><td><b>${esc(name()[0])}</b></td><td class="num">${m[k].sold}</td><td class="num">${m[k].cancelled}</td><td class="num">${m[k].score}</td></tr>`).join("")
    }</tbody></table></div>${Object.entries(m.wins).map(([k, w]) =>
      `<p>Against <b>${esc(NAMES[k]()[0])}</b> the planner scored better in ${count(w.better, "hour")}, equal in ${w.same} and worse in ${w.worse}.</p>`).join("")}`;
  } catch (e) {
    $("average").innerHTML = `<p class="problem">${esc(e.message)}</p>`;
  } finally {
    $("many").disabled = false;
  }
};

const fill = () => TABLES.forEach((t) => { $(t).value = (state.tables || sample)[t]; });
$("use").onclick = async () => {
  $("used").textContent = "";
  const fault = await change({ tables: Object.fromEntries(TABLES.map((t) => [t, $(t).value])), minute: 0, settings: { outage: "" } });
  $("used").innerHTML = fault ? `<span class="bad">${esc(fault)}</span>` : "In use. The clock is back at 14:00.";
};
$("reset").onclick = async () => {
  if (await change(structuredClone(START))) return;
  fill();
  $("used").textContent = "";
  $("average").innerHTML = "";
};

async function open() {
  try {
    sample = await ask("/api/sample");
    // What the browser kept can be from an older version of this page.
    if (await change({})) await change(structuredClone(START));
    if (!hour) throw new Error("The server did not answer. Try again in a few seconds.");
    fill();
  } catch (e) {
    problem(e.message);
    $("score").innerHTML = '<button onclick="location.reload()">Try again</button>';
  }
}
open();
