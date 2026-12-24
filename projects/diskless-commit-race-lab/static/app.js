const KEY = "diskless-commit-race-lab-1";
const START = { rules: { free_number: true, check_sequence: false, check_again: false, bar_first: false }, setup: { p: 1, q: 1, retries: 1, lost: 1, cleaner: true }, steps: null };
const RULES = [
  ["free_number", "Take a number only if it is free", "A commit is created with a conditional write. Off: it writes over whatever is there."],
  ["check_again", "Check again after a lost answer", "A taken number or a lost answer sends the engine back to the log. Off: it moves on to the next number."],
  ["bar_first", "Bar an upload before deleting it", "The cleaner writes into the same log that an upload is barred. Off: it deletes what looks unused."],
  ["check_sequence", "Check the sequence in the shared log", "A resend is compared with what all engines wrote. Off: an engine knows only its own batches."],
];
const RULE = Object.fromEntries(RULES.map((r) => [r[0], r[1]]));
const LANES = ["Producers", "Engine A", "Engine B", "Cleaner"];
const TABS = [["race", "Find the race"], ["run", "Real engines"], ["wire", "Wire bytes"]];
const $ = (id) => document.getElementById(id);
const n = (x) => x.toLocaleString("en-US");
const many = (x, one) => `${n(x)} ${one}${x === 1 ? "" : "s"}`;

let state = load();
let race = null;
let report = null;
let hex = "";
let told = null;
let busy = "";
let asked = 0;

function load() {
  const s = structuredClone(START);
  try {
    const old = JSON.parse(localStorage.getItem(KEY));
    for (const part of ["rules", "setup"]) for (const k of Object.keys(s[part])) if (typeof old?.[part]?.[k] === typeof s[part][k]) s[part][k] = old[part][k];
    if (Array.isArray(old?.steps) && old.steps.length <= 200 && old.steps.every((x) => typeof x === "string")) s.steps = old.steps;
  } catch { /* unreadable storage is the same as none */ }
  return s;
}
function save() {
  try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private mode: works until reload */ }
}
function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (v === true) el.setAttribute(k, "");
    else if (v !== false && v != null) el.setAttribute(k, v);
  }
  el.append(...kids.flat().filter((k) => k != null && k !== false && k !== ""));
  return el;
}
async function call(path, body) {
  let res;
  // The server gives up on a run after 65 seconds at the latest.
  const signal = AbortSignal.timeout(70_000);
  try {
    res = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal } : { signal });
  } catch { throw new Error("The server did not answer. Your settings are safe in this browser."); }
  const out = await res.json().catch(() => null);
  if (res.ok && out) return out;
  if (res.status === 413) throw new Error("This is too long. At most 65,536 bytes are read.");
  throw new Error(out?.problem || "The server is starting. Your settings are safe in this browser.");
}
function problem(e, again) {
  $("problem").hidden = !e;
  if (e) {
    $("problem").replaceChildren(h("p", {}, e.message), ...(again ? [h("button", { onclick: again }, "Try again")] : []));
    $("problem").scrollIntoView({ block: "nearest" });
  }
}
/* Only the newest question may change the screen: a slow answer to an older one is dropped. */
async function ask(what, job, again, failed) {
  const mine = ++asked;
  busy = what;
  problem(null);
  draw();
  try {
    const done = await job();
    if (mine === asked) done();
  } catch (e) {
    if (mine === asked) { failed?.(); problem(e, again); }
  } finally {
    if (mine === asked) { busy = ""; draw(); }
  }
}

/* The answer to an open question no longer fits the settings. */
function forget() {
  asked++;
  busy = "";
  problem(null);
}

/* ---------- find the race ---------- */
const search = () => ask("race", async () => {
  const { rules, setup, steps } = state;
  const found = await call("/api/explore", { rules, setup });
  const own = steps && await call("/api/walk", { rules, setup, steps });
  return () => { race = { ...found, own }; };
}, search, () => { race = null; });
function change(part, key, value) {
  state[part][key] = value;
  state.steps = null;
  report = null;
  save();
  if (tab() === "run") { race = null; forget(); draw(); } else search();
}
function walkOwn(steps) {
  state.steps = steps;
  save();
  if (!steps) { race.own = null; problem(null); draw(); return; }
  ask("walk", async () => {
    const own = await call("/api/walk", { rules: state.rules, setup: state.setup, steps });
    return () => { race.own = own; };
  }, () => walkOwn(steps)).then(() => $("next")?.scrollIntoView({ block: "nearest" }));
}
const broken = (f) => ({
  lost: `The producer was told that batch ${f.batch} is stored, and it cannot be read`,
  twice: `Batch ${f.batch} is in the log twice`,
  out_of_order: `Batch ${f.batch} stands behind a later batch of its producer`,
})[f.kind];
const TITLE = { lost: "An acknowledged batch is lost", twice: "A batch is stored twice", out_of_order: "Two batches changed places" };

function raceVerdict() {
  if (busy === "race") return h("section", { class: "verdict", "aria-live": "polite" }, h("div", { class: "say" }, h("h2", {}, "Trying orders of events…"), h("p", {}, "The search uses the rules and the traffic that are set now.")));
  const own = race.own, f = own ? own.fault : race.fault;
  let cls, title, text, act;
  if (own) {
    cls = f ? "bad" : "";
    title = f ? `${TITLE[f.kind]} in your own order` : `Your own order: ${many(own.rows.length, "step")}, ${own.rows.length ? "no promise broken so far" : "pick the first one below"}`;
    text = f ? `${broken(f)}.` : own.choices.length ? "Pick what happens next below." : "Nothing is left to happen.";
    act = [h("button", { onclick: () => walkOwn(null) }, "Back to the search")];
  } else if (f) {
    cls = "bad";
    title = `${TITLE[f.kind]}, in only ${race.steps.length} steps`;
    text = `${broken(f)}. No shorter order of events does this. The search looked at ${many(race.states, "state")}.`;
    act = race.cure.length ? [h("button", { class: "main", onclick: () => { race.cure.forEach((r) => { state.rules[r] = true; }); change("rules", race.cure[0], true); } }, `Turn on: ${race.cure.map((r) => RULE[r]).join(" + ")}`)] : [];
  } else if (race.complete) {
    cls = "ok";
    title = "No order of events breaks a promise";
    text = `The search went through all ${many(race.states, "state")} that this traffic can reach. More traffic can be set under Traffic.`;
    act = [h("button", { class: "main", onclick: () => { location.hash = "run"; run(); } }, "Run real engines with these rules")];
  } else {
    cls = "";
    title = "Nothing broken so far, but the search is not complete";
    text = `It stopped after ${many(race.states, "state")}. Choose less traffic for a complete answer.`;
    act = [];
  }
  return h("section", { class: `verdict ${cls}`, "aria-live": "polite" }, h("div", { class: "say" }, h("h2", {}, title), h("p", {}, text)), act.length > 0 && h("div", { class: "act" }, act));
}
function ruleList() {
  return h("div", { class: "rules" }, RULES.map(([k, name, why]) => h("label", { class: `rule ${state.rules[k] ? "on" : ""}` },
    h("input", { type: "checkbox", id: k, checked: state.rules[k], onchange: (e) => change("rules", k, e.target.checked) }), h("span", {}, name, h("span", { class: "small soft" }, why)))));
}
let trafficOpen = false;
function traffic() {
  const pick = (k, label, options) => {
    const s = h("select", { id: `t-${k}`, onchange: (e) => change("setup", k, Number(e.target.value)) }, options.map((o) => h("option", { value: o, selected: o === state.setup[k] }, String(o))));
    return h("label", {}, label, s);
  };
  const el = h("details", { class: "traffic", open: trafficOpen }, h("summary", {}, "Traffic", h("span", { class: "small soft" }, `${many(state.setup.p + state.setup.q, "batch").replace("batchs", "batches")}, ${many(state.setup.retries, "resend")}, ${many(state.setup.lost, "lost answer")}, cleaner ${state.setup.cleaner ? "on" : "off"}`)), h("div", { class: "fields" },
    pick("p", "Batches of producer P", [1, 2, 3]), pick("q", "Batches of producer Q", [0, 1, 2]), pick("retries", "Resends to the other engine", [0, 1, 2]), pick("lost", "Lost answers to a commit", [0, 1, 2]),
    h("label", {}, "Cleaner", h("input", { type: "checkbox", id: "t-cleaner", checked: state.setup.cleaner, onchange: (e) => change("setup", "cleaner", e.target.checked) }))));
  el.addEventListener("toggle", () => { trafficOpen = el.open; });
  return el;
}
function timeline(w) {
  const codes = w.rows.map((r) => r.code);
  return h("div", { class: "scroll" }, h("table", { class: "lanes" },
    h("thead", {}, h("tr", {}, h("th", {}, "Step"), LANES.map((l) => h("th", {}, l)))),
    h("tbody", {}, w.rows.map((r, i) => h("tr", {}, h("td", { class: "num" }, String(i + 1)), LANES.map((l, k) => h("td", {}, k === r.lane && h("span", { class: `ev l${k}`, "data-who": l }, r.text,
      h("button", { class: "link", onclick: () => walkOwn(codes.slice(0, i)), "aria-label": `Change step ${i + 1}` }, "Change")))))),
    w.fault && h("tr", { class: "broken" }, h("td", { colspan: 5 }, `Broken promise: ${broken(w.fault)}.`)))));
}
function logCells(w) {
  return w.log.length ? h("div", { class: "log" }, w.log.map((c) => h("div", { class: `cell ${c.deleted ? "gone" : ""}` }, h("span", { class: "soft" }, `Commit ${c.number}`), h("b", {}, c.text === "bar" ? "Barred" : c.text),
    c.offsets && h("span", {}, `Offsets ${c.offsets}`), h("span", { class: c.deleted ? "badtext" : "soft" }, c.deleted ? `${c.object} is deleted` : c.object), c.acked && h("span", {}, "Acknowledged")))) : h("p", { class: "soft" }, "The log is empty.");
}
function viewRace() {
  const side = h("div", {}, h("h2", {}, "Commit rules"), ruleList(), traffic());
  if (!race) return [busy === "race" && raceVerdict(), h("div", { class: "sides" }, side)];
  const w = race.own || race.walk;
  const right = h("div", { class: busy === "race" && "old" });
  if (w.rows.length) right.append(h("h2", {}, race.own ? "Your own order" : "The shortest way to break it"), timeline(w), h("h2", {}, "The commit log after these steps"), logCells(w));
  if (race.own) {
    right.append(h("div", { id: "next" }, h("h2", {}, "What can happen next"), w.choices.length
      ? h("div", { class: "choices" }, w.choices.map((c) => h("button", { class: `l${c.lane}`, onclick: () => walkOwn([...w.rows.map((r) => r.code), c.code]) }, h("span", { class: "who" }, LANES[c.lane]), c.text)))
      : h("p", { class: "soft" }, "Nothing is left to happen.")));
  } else if (!race.fault) {
    right.append(h("h2", {}, "Try to break it yourself"), h("p", {}, "Pick the order of events by hand: which engine goes first, which answer gets lost, when the cleaner wakes up."), h("button", { onclick: () => walkOwn([]) }, "Start an order by hand"),
      h("h2", {}, "The three promises"), h("ul", { class: "plain" }, ["An acknowledged batch can be read at the offset the producer was told.", "A batch is in the log once, however often it was sent.", "The batches of one producer keep their order."].map((x) => h("li", {}, x))));
  }
  return [raceVerdict(), h("div", { class: `sides ${w.rows.length ? "steps" : ""}` }, side, right)];
}

/* ---------- real engines ---------- */
const run = () => ask("run", async () => {
  const out = await call("/api/run", { rules: state.rules });
  return () => { report = out; };
}, run);
function table(rows, cls) {
  return h("div", { class: "scroll" }, h("table", { class: cls || "" }, h("tbody", {}, rows.map(([a, b, c]) => h("tr", {}, h("td", {}, a), h("td", { class: `num ${c || ""}` }, String(b)))))));
}
function viewRun() {
  const r = report, off = RULES.filter(([k]) => !state.rules[k]).map((x) => x[1]);
  let cls = "", title, text;
  if (busy === "run") { title = "Three engines are under load…"; text = "Six producers send 1,200 records over TCP. This takes a few seconds."; }
  else if (!r) { title = "Three engines, six producers, 1,200 records"; text = "The engines speak the Kafka protocol over TCP and use the same commit code as the search. The run breaks connections, loses answers, kills two engines and cleans up too early."; }
  else {
    const wrong = r.lost + r.twice + r.out_of_order;
    cls = wrong ? "bad" : "ok";
    title = wrong ? [r.lost && `${n(r.lost)} acknowledged records lost`, r.twice && `${n(r.twice)} records stored twice`, r.out_of_order && `${n(r.out_of_order)} out of order`].filter(Boolean).join(", ")
      : r.not_acknowledged ? `No promise broken, but ${n(r.not_acknowledged)} records were not accepted` : `${n(r.acknowledged)} records acknowledged, none lost, none twice, all in order`;
    text = off.length && !wrong ? "This run was lucky. With a rule turned off, another run can break." : "Read back by a new engine that was not there during the writes.";
  }
  const zero = (x) => (x ? "badtext" : "zero");
  return [
    h("section", { class: `verdict ${cls}`, "aria-live": "polite" }, h("div", { class: "say" }, h("h2", {}, title), h("p", {}, text)),
      h("div", { class: "act" }, h("button", { class: "main", onclick: run }, r ? "Run the engines again" : "Run the engines"))),
    h("div", { class: "sides" }, h("div", {}, h("h2", {}, "Commit rules"), ruleList()),
      r ? h("div", {},
        h("h2", {}, "The promises"), table([["Records acknowledged to a producer", n(r.acknowledged)], ["Acknowledged and not at their offset", n(r.lost), zero(r.lost)], ["Stored twice", n(r.twice), zero(r.twice)], ["Out of order", n(r.out_of_order), zero(r.out_of_order)], ["Not accepted, producer gave up", n(r.not_acknowledged)]], "big"),
        r.examples.length > 0 && h("div", {}, h("h2", {}, "Examples"), h("ul", { class: "plain" }, r.examples.map((x) => h("li", {}, x)))),
        h("div", { class: "cards" },
          h("div", {}, h("h2", {}, "What went wrong on purpose"), table([["Broken connections", n(r.broken_connections)], ["Batches sent again", n(r.resent_batches)], ["Engines killed and replaced", n(r.engines_killed)], ["Commit answers lost", n(r.lost_answers)], ["Slow writes to storage", n(r.stalls)], ["Uploads deleted by the cleaner", n(r.cleaned)]])),
          h("div", {}, h("h2", {}, "What it cost"), table([["Half of the batches answered within", `${n(r.p50_ms)} ms`], ["99 of 100 answered within", `${n(r.p99_ms)} ms`], ["Commits written", n(r.commits)], ["Commit number taken or answer lost", n(r.taken)], ["Writes to object storage", n(r.puts)], ["Reads from object storage", n(r.gets)]]))),
        h("p", { class: "small soft" }, "Object storage is simulated with 2 to 6 ms a call, so the times show the effect of the faults and not the speed of a product."))
        : h("div", {}, h("h2", {}, "What this run does"), h("ul", { class: "plain" }, ["Each producer keeps up to 3 batches in flight and moves to another engine when a connection breaks or an answer takes longer than 120 ms.", "Its first engine may still be at work then, so two engines hold the same batch.", "One write in 12 to object storage stalls. The cleaner takes uploads for leftovers after 40 ms, far too early.", "At the end a new engine reads both partitions, and each record is compared with what its producer was told."].map((x) => h("li", {}, x))))),
  ];
}

/* ---------- wire bytes ---------- */
const KINDS = [["produce", "Produce request"], ["damaged", "One damaged byte"], ["claim", "False length"], ["newer", "Newer client"]];
const readBytes = () => ask("wire", async () => {
  const out = await call("/api/wire", { hex });
  return () => { told = out; };
}, null);
const example = (kind) => ask("wire", async () => {
  const text = (await call(`/api/example/${kind}`)).hex;
  const out = await call("/api/wire", { hex: text });
  return () => { hex = text; told = out; };
}, () => example(kind));
function dump() {
  const bytes = hex.replace(/0x|\\x|[\s,]/g, "").match(/../g) || [];
  const out = h("pre", { class: "hex", tabindex: "0" });
  for (let i = 0; i < Math.min(bytes.length, 2048); i += 16) {
    out.append(h("span", { class: "at" }, `${String(i).padStart(5)}  `));
    bytes.slice(i, i + 16).forEach((b, k) => out.append(told.error?.at === i + k ? h("mark", {}, b) : b, " "));
    out.append("\n");
  }
  if (bytes.length > 2048) out.append(`… and ${n(bytes.length - 2048)} more bytes`);
  return out;
}
function viewWire() {
  const area = h("textarea", { id: "hex", spellcheck: "false", readonly: busy !== "", placeholder: "00 00 00 2c 00 00 00 07 …", oninput: (e) => { hex = e.target.value; if (told) { told = null; $("told")?.remove(); } } });
  area.value = hex;
  return [
    h("h2", {}, "Read the bytes of a Kafka request"),
    h("p", { class: "soft" }, "Paste a request as hexadecimal digits, for example from a packet capture, with or without its size field. Leave out line numbers. A real engine gets the same bytes and answers."),
    h("div", { class: "row" }, KINDS.map(([k, name]) => h("button", { onclick: () => example(k) }, `Example: ${name}`))),
    h("div", { class: "field" }, h("label", { for: "hex" }, "Request bytes"), area),
    h("button", { class: "main", onclick: readBytes }, "Read the bytes"),
    told && h("div", { id: "told" },
      h("section", { class: `verdict ${told.error ? "bad" : "ok"}`, "aria-live": "polite" }, h("div", { class: "say" }, h("h2", {}, told.error ? `${told.title}: stops at byte ${told.error.at}` : `${told.title}: ${many(told.bytes, "byte")}, all read`),
        h("p", {}, told.error ? `${told.error.what}. ${told.engine}` : told.engine))),
      h("div", { class: "cards" },
        h("div", {}, h("h2", {}, "Bytes"), h("div", { class: "scroll" }, dump()), told.answer && h("h2", {}, "The engine's answer"), told.answer && h("p", { class: "mono" }, told.answer)),
        h("div", {}, h("h2", {}, "Fields"), h("div", { class: "scroll fieldsbox" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", { class: "num" }, "Byte"), h("th", {}, "Field"), h("th", {}, "Value"))),
          h("tbody", {}, told.fields.slice(0, 500).map((f) => h("tr", {}, h("td", { class: "num" }, String(f.at)), h("td", { class: "mono" }, f.name), h("td", { class: "mono" }, f.value))))))))),
  ];
}

/* ---------- shell ---------- */
const tab = () => (TABS.find((t) => `#${t[0]}` === location.hash) || TABS[0])[0];
function draw() {
  const focus = document.activeElement?.id;
  $("tabs").replaceChildren(...TABS.map(([id, name]) => h("a", { href: `#${id}`, "aria-current": id === tab() && "page" }, name)));
  $("view").replaceChildren(...{ race: viewRace, run: viewRun, wire: viewWire }[tab()]().filter(Boolean));
  if (busy) $("view").querySelectorAll("button").forEach((b) => { b.disabled = true; });
  if (focus && focus !== "hex") $(focus)?.focus({ preventScroll: true });
}
function open() {
  problem(null);
  if (tab() === "race" && !race) search(); else draw();
}
window.addEventListener("hashchange", open);
$("reset").addEventListener("click", () => {
  state = structuredClone(START); race = report = told = null; hex = ""; trafficOpen = false;
  save();
  if (tab() === "race") search(); else { forget(); draw(); }
});
open();
