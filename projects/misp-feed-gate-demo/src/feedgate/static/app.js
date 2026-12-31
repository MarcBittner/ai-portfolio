const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
let overrides = {}, files = {};

const body = () => JSON.stringify({ event: $("#event").value, as_of: $("#asof").value, overrides });

async function post(path) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: body() });
  if (!r.ok) {
    const d = (await r.json().catch(() => ({}))).detail;
    throw new Error(typeof d === "string" ? d : Array.isArray(d) ? `${d[0].loc.at(-1)}: ${d[0].msg}` : `request failed (${r.status})`);
  }
  return r;
}

function showFile() { $("#content").textContent = files[$("#file").value] || "Nothing of this kind passed the screen."; }

async function run() {
  $("#error").textContent = "";
  let a;
  try { a = await (await post("/api/screen")).json(); } catch (e) { $("#out").hidden = true; $("#error").textContent = e.message; return; }
  const p = a.replay;
  $("#numbers").innerHTML = `<div><b>${p.everything}</b>alerts if every indicator is loaded</div><div><b>${p.screened}</b>alerts after screening</div>`;
  $("#hits").innerHTML = p.rows.map((r) => `<li class="${r.kept ? "kept" : "held"}"><div><span class="tag">${r.kept ? "KEPT" : "HELD"}</span>${esc(r.value)}</div><b>${r.alerts}</b></li>`).join("");
  $("#rows").innerHTML = a.rows.map((r) => `<li class="${r.keep ? "kept" : "held"}"><div><span class="tag">${r.keep ? "KEPT" : "HELD"}</span><b>${esc(r.value)}</b><div class="note">${esc(r.type)} · ${esc(r.comment)}</div>${r.reason ? `<div class="note">${r.keep ? "You kept it despite: " : ""}${esc(r.reason)}</div>` : !r.keep ? '<div class="note">Held by you</div>' : ""}</div>${r.valid ? `<button data-key="${r.key}" data-to="${r.keep ? "hold" : "keep"}">${r.keep ? "Hold" : "Keep"}</button>` : ""}</li>`).join("");
  files = a.files;
  const chosen = $("#file").value;
  $("#file").innerHTML = Object.keys(files).map((n) => `<option>${esc(n)}</option>`).join("");
  if (files[chosen] !== undefined) $("#file").value = chosen;
  showFile();
  $("#out").hidden = false;
}

async function sample() {
  const s = await (await fetch("/api/sample")).json();
  $("#event").value = s.event;
  $("#asof").value = s.as_of;
  overrides = {};
  $("#out").hidden = true;
  $("#error").textContent = "";
}

$("#run").onclick = run;
$("#sample").onclick = sample;
$("#event").oninput = () => { overrides = {}; };
$("#file").onchange = showFile;
$("#rows").onclick = (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  overrides[b.dataset.key] = b.dataset.to;
  run();
};
$("#bundle").onclick = async () => {
  try {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(await (await post("/api/bundle")).blob());
    a.download = "detection-bundle.zip";
    a.click();
  } catch (e) { $("#error").textContent = e.message; }
};

const STEPS = [
  ["#input", "An invented MISP event with 15 indicators, the sort of mix a shared feed carries. Next screens it."],
  ["#replay", "Loading everything would bury the analysts: public DNS, their own hosts and a common vendor site all alert. Screening leaves the hits that matter."],
  ["#gate", "Each indicator is kept or held, with the reason. An analyst can overrule either way."],
  ["#rules", "The kept ones become Suricata, YARA, Splunk and Elastic files. Pick a file to read it."],
  ["#rules", "Download the bundle with its checksum list to carry it to a closed network. You can also paste your own event at the top."],
];
let step = -1;
async function go(i) {
  step = i;
  document.querySelectorAll(".lit").forEach((x) => x.classList.remove("lit"));
  if (i < 0 || i >= STEPS.length) { $("#tour").hidden = true; document.body.classList.remove("touring"); return; }
  if (i === 0) await sample();
  if (i === 1) await run();
  const [sel, text] = STEPS[i];
  $("#tour-text").textContent = `${i + 1} of ${STEPS.length}. ${text}`;
  $("#tour-next").textContent = i === STEPS.length - 1 ? "Finish" : "Next";
  $("#tour").hidden = false;
  document.body.classList.add("touring");
  $(sel).classList.add("lit");
  $(sel).scrollIntoView();
}
$("#tour-start").onclick = () => go(0);
$("#tour-next").onclick = () => go(step + 1);
$("#tour-end").onclick = () => go(-1);

sample();
