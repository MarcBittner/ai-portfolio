"use strict";
const $ = (id) => document.getElementById(id);
let data = null;
let list = "held";
let at = 0;
let asked = 0;

const setting = () => document.querySelector("input[name=setting]:checked").value;

async function load(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

function fail() {
  $("error").textContent = "The server did not answer. Press the button again.";
  $("error").hidden = false;
}

async function check() {
  const ticket = ++asked;
  try {
    const answer = await load("/api/check?setting=" + setting());
    if (ticket !== asked) return;
    data = answer;
  } catch (error) {
    fail();
    return;
  }
  $("error").hidden = true;
  $("intro").hidden = true;
  $("result").hidden = false;
  list = "held";
  at = 0;
  show();
}

function why() {
  const passedBad = data.kinds.filter((k) => k.bad && k.passed);
  if (!passedBad.length) return "No bad label of these 60 got through at this setting.";
  const parts = passedBad.map((k) => k.passed + " of " + k.of + " with " + k.name.toLowerCase());
  return "What got through: " + parts.join("; ") +
    ". In each, the check measured less damage than this setting allows.";
}

function show() {
  $("n-passed").textContent = data.passed;
  $("n-person").textContent = data.person;
  $("cost").textContent = "Bad labels let through: " + data.bad_passed + " of " + data.bad +
    ". Good labels sent to a person: " + data.good_stopped + " of " + data.good + ".";
  const most = data.one_in > 1 ? "1 in " + data.one_in : Math.ceil(data.bound * 100) + " in 100";
  const ahead = data.bad_passed ? "The true share of bad labels slipping through could be up to " + most
    : "Even so, up to " + most + " bad labels could slip through";
  $("bound").textContent = ahead + "; more test labels would narrow this.";
  $("slipped-why").textContent = why();
  $("record").href = "/record.csv?setting=" + data.setting;
  const rows = data.kinds.map((k) => {
    const row = document.createElement("tr");
    for (const text of [k.name, k.of, k.passed, k.person]) {
      row.insertCell().textContent = text;
    }
    return row;
  });
  $("kinds").replaceChildren(...rows);
  label();
}

function label() {
  const items = data[list];
  const item = items[at];
  const held = list === "held";
  $("viewer-title").textContent = item ? (held ? "For a person: " : "Let through: ") + item.name : "Nothing to show";
  $("switch").textContent = held ? "See what got through (" + data.missed.length + ")" : "Back to the held labels";
  $("switch").disabled = held && !data.missed.length;
  $("reason").textContent = item ? item.reason : "No bad label got through at this setting.";
  $("box-tag").textContent = held ? "Look here" : "Closest call";
  $("position").textContent = item ? (at + 1) + " of " + items.length + (held ? ", worst first" : "") : "";
  $("previous").disabled = at <= 0;
  $("next").disabled = at >= items.length - 1;
  $("box").hidden = true;
  $("zoom-wrap").hidden = true;
  if (!item) {
    $("photo").removeAttribute("src");
    return;
  }
  $("photo").alt = "Photo of " + item.name;
  $("photo").onload = () => mark(item);
  $("photo").src = "/photos/" + item.id + ".jpg";
  if ($("photo").complete) mark(item);
}

function mark(item) {
  if (!item.box || data[list][at] !== item) return;
  const [x, y, w, h] = item.box;
  const pad = 0.006;
  Object.assign($("box").style, {
    left: (x - pad) * 100 + "%", top: (y - pad) * 100 + "%",
    width: (w + 2 * pad) * 100 + "%", height: (h + 2 * pad) * 100 + "%",
  });
  $("box").hidden = false;
  const image = $("photo");
  if (!image.naturalWidth) return;
  const canvas = $("zoom");
  const width = image.naturalWidth;
  const height = image.naturalHeight;
  const scale = Math.min(6, canvas.width / (w * width * 2.5), canvas.height / (h * height * 1.6));
  const sw = canvas.width / scale;
  const sh = canvas.height / scale;
  const sx = Math.max(0, Math.min(width - sw, (x + w / 2) * width - sw / 2));
  const sy = Math.max(0, Math.min(height - sh, (y + h / 2) * height - sh / 2));
  canvas.getContext("2d").drawImage(image, sx, sy, sw, sh, 0, 0, canvas.width, canvas.height);
  $("zoom-wrap").hidden = false;
}

const TOUR = [
  ["Step 1 of 4. The lot record and the 240 photos are loaded. Run the check.", "Check the labels",
    async () => { pick("middle"); await check(); $("counts").scrollIntoView(); }],
  ["Step 2 of 4. The worst held label is first. Read the reason and the marked place.", "Show the held label",
    async () => { if (!data) await check(); list = "held"; at = 0; label(); $("viewer").scrollIntoView(); }],
  ["Step 3 of 4. Loosen the print check and see which bad labels now get through.", "Choose loose",
    async () => { pick("loose"); await check(); list = "missed"; label(); $("counts").scrollIntoView(); }],
  ["Step 4 of 4. Every label, its decision and the reason go into one file.", "Open the record and finish",
    async () => { if (!data) await check(); $("record").click(); }],
];
let step = 0;

function pick(value) {
  document.querySelector("input[value=" + value + "]").checked = true;
}

function tour(number) {
  step = number;
  const on = number < TOUR.length;
  $("tour").hidden = !on;
  document.body.classList.toggle("touring", on);
  if (!on) return;
  $("tour-text").textContent = TOUR[number][0];
  $("tour-do").textContent = TOUR[number][1];
}

$("tour-do").addEventListener("click", async () => {
  $("tour-do").disabled = true;
  await TOUR[step][2]();
  $("tour-do").disabled = false;
  tour(step + 1);
});
$("tour-start").addEventListener("click", () => tour(0));
$("tour-close").addEventListener("click", () => tour(TOUR.length));
$("check").addEventListener("click", async () => { await check(); $("counts").scrollIntoView({ behavior: "smooth" }); });
$("strictness").addEventListener("change", () => { if (data) check(); });
$("switch").addEventListener("click", () => { list = list === "held" ? "missed" : "held"; at = 0; label(); });
$("previous").addEventListener("click", () => { at -= 1; label(); });
$("next").addEventListener("click", () => { at += 1; label(); });
$("reset").addEventListener("click", () => {
  asked += 1;
  data = null;
  pick("middle");
  document.querySelector("details").open = false;
  $("result").hidden = true;
  $("intro").hidden = false;
  $("error").hidden = true;
  tour(TOUR.length);
  window.scrollTo(0, 0);
});

load("/api/info").then(({ record }) => {
  $("r-gtin").textContent = record.gtin;
  $("r-lot").textContent = record.lot;
  $("r-expiry").textContent = record.expiry;
  $("r-storage").textContent = record.storage_low + " to " + record.storage_high + " °C";
  $("r-artwork").textContent = "TS-L7 REV " + record.artwork;
}).catch(fail);
