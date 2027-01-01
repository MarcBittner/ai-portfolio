const $ = (id) => document.getElementById(id);
const FIRST = { release: "android", day: 8, share: 10, margin: 3 };
const LAST_DAY = 14;
const TOUR = [
  ["The Android update crashes less and starts more free trials. Yet fewer subscribers renew, so the answer is stop.",
    FIRST],
  ["The same update on day 3. Few people have reached a renewal day, so the page waits instead of guessing.",
    { ...FIRST, day: 3 }],
  ["The iOS update holds all three protected figures. It can go to everyone.", { ...FIRST, release: "ios" }],
  ["The web app has few users. The page says how many more it needs before it can answer.",
    { ...FIRST, release: "web" }],
];
let tourAt = 0;
let asked = 0;

for (let d = 1; d <= LAST_DAY; d++) $("day").add(new Option(`day ${d}`, d));

const choice = () => Object.fromEntries(Object.keys(FIRST).map((k) => [k, $(k).value]));

function show(values) {
  for (const [key, value] of Object.entries(values)) $(key).value = String(value);
  load();
}

function el(tag, text, cls) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

const percent = (name, v) => (v === null ? "none yet" : `${(v * 100).toFixed(name === "crash_free" ? 2 : 1)}%`);
const points = (v) => +(v * 100).toFixed(1);

async function load() {
  const mine = ++asked;
  const last = Number($("day").value) >= LAST_DAY;
  $("next").disabled = last;
  $("next").textContent = last ? `Day ${LAST_DAY} is the last recorded day` : "Move one day forward";
  let data;
  try {
    const reply = await fetch(`api/decision?${new URLSearchParams(choice())}`);
    if (!reply.ok) throw new Error(reply.status);
    data = await reply.json();
  } catch {
    if (mine !== asked) return;
    $("verdict").className = "verdict";
    $("headline").textContent = "No answer";
    for (const id of ["reason", "figures", "step", "limits", "work", "split", "events"]) $(id).textContent = "";
    $("error").hidden = false;
    return;
  }
  if (mine !== asked) return;
  $("error").hidden = true;
  $("verdict").className = `verdict ${data.verdict}`;
  $("headline").textContent = data.headline;
  $("reason").textContent = data.reason;
  $("step").textContent = data.next_step;
  $("figures").replaceChildren(...Object.entries(data.metrics).map(([name, m]) => {
    const row = document.createElement("tr");
    const first = el("td", m.label);
    first.append(el("small", m.words, m.state === "harm" ? "harm" : ""));
    row.append(first, el("td", percent(name, m.new)), el("td", percent(name, m.old)));
    return row;
  }));
  const m = data.metrics;
  const unit = (v) => `${points(v)} ${points(v) === 1 ? "point" : "points"}`;
  $("limits").textContent = "A point is 1 in 100. \"Sure\" means wrong at most 1 time in 20, even if you look every day. "
    + `Your choice sets three limits: renewals down ${unit(m.renewals.margin)}, cancellations up `
    + `${unit(m.cancellations.margin)}, app opens without a crash down ${unit(m.crash_free.margin)}. `
    + "Free trials are shown but do not decide.";
  $("work").replaceChildren(...data.work.map((w) => {
    const item = el("li", w.piece);
    item.append(el("span", `${w.figure}: ${percent(w.figure.includes("crash") ? "crash_free" : "", w.new)} new, `
      + `${percent(w.figure.includes("crash") ? "crash_free" : "", w.old)} old. `
      + w.words.charAt(0).toUpperCase() + w.words.slice(1)));
    return item;
  }));
  const s = data.split;
  $("split").textContent = `Group sizes: ${s.set}% meant for the new version, ${s.seen}% got it `
    + `(${s.new.toLocaleString("en-US")} of ${(s.new + s.old).toLocaleString("en-US")} users). `
    + (s.ok ? "That matches." : "That does not match, so no answer is given.");
  $("events").textContent = `${data.events.stored.toLocaleString("en-US")} events had arrived by day ${data.day}. `
    + `${data.events.duplicates.toLocaleString("en-US")} more were sent a second time and counted once.`;
}

function tour(step) {
  tourAt = step;
  $("tour").hidden = false;
  const [text, values] = TOUR[step];
  $("tourtext").textContent = `${step + 1} of ${TOUR.length}. ${text}`;
  $("tournext").textContent = step === TOUR.length - 1 ? "End tour" : "Next step";
  show(values);
  window.scrollTo({ top: 0 });
}

for (const key of Object.keys(FIRST)) $(key).addEventListener("change", load);
$("next").addEventListener("click", () => show({ day: Number($("day").value) + 1 }));
$("retry").addEventListener("click", load);
$("reset").addEventListener("click", () => { $("tour").hidden = true; show(FIRST); });
$("tourstart").addEventListener("click", () => tour(0));
$("tournext").addEventListener("click", () => {
  if (tourAt === TOUR.length - 1) $("tour").hidden = true;
  else tour(tourAt + 1);
});
show(FIRST);
