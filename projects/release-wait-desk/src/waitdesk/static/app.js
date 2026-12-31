const $ = (s) => document.querySelector(s);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const SVG = "http://www.w3.org/2000/svg";
let sample = "", pipeline = "", picked = new Set(), typed = {}, last = null, ticket = 0;

async function run() {
  const mine = ++ticket;
  const body = JSON.stringify({ pipeline, apply: [...picked], cache_percent: Number($("#cache").value) || 0, minutes: typed });
  let res, data;
  try {
    res = await fetch("api/plan", { method: "POST", headers: { "content-type": "application/json" }, body });
    data = await res.json();
  } catch { data = { error: "The server did not answer. Try again." }; }
  if (mine !== ticket) return;
  $("#error").hidden = !data.error;
  if (data.error) { $("#error").textContent = data.error; $("#error").scrollIntoView({ block: "center" }); return; }
  last = data;
  draw(data);
}

function draw(d) {
  $("#t-before").textContent = `${d.before.total} min`;
  $("#t-after").textContent = `${d.after.total} min`;
  $("#t-compute").textContent = `${d.before.compute} → ${d.after.compute}`;
  const kept = d.gates.every((g) => g.kept);
  $("#t-gates").textContent = d.gates.length ? (kept ? `${d.gates.reduce((n, g) => n + g.after.length, 0)} kept` : "LOST") : "no deploy";
  $("#gates").textContent = d.gates.map((g) => `${g.job} waits for: ${g.after.join(", ") || "no test or scan"}.`).join(" ");

  $("#changes").replaceChildren(...d.changes.map((c) => {
    const box = el("input", { type: "checkbox", checked: c.on, disabled: !c.applies, id: `c-${c.id}` });
    box.onchange = () => { box.checked ? picked.add(c.id) : picked.delete(c.id); run(); };
    const effect = !c.applies ? "nothing to change" : c.kind === "safety" ? "safety" : c.saves > 0 ? `alone −${c.saves} min` : "helps with others";
    return el("label", { className: c.applies ? "" : "off" }, box, el("span", { textContent: c.title }), el("em", { textContent: effect }));
  }));
  $("#notes").replaceChildren(...d.notes.map((n) => el("li", { textContent: n })));

  const scale = Math.max(d.before.total, d.after.total) || 1;
  gantt($("#g-before"), d.before.jobs, scale, true);
  gantt($("#g-after"), d.after.jobs, scale, false);

  $("#diff").replaceChildren(...(d.diff || "No change ticked yet.").split("\n").map((line) =>
    el("i", { textContent: line || " ", className: /^\+(?!\+\+)/.test(line) ? "add" : /^-(?!--)/.test(line) ? "del" : "" })));
}

function gantt(box, jobs, scale, editable) {
  box.replaceChildren(...jobs.map((j) => {
    const svg = document.createElementNS(SVG, "svg");
    svg.setAttribute("viewBox", "0 0 1000 18");
    svg.setAttribute("preserveAspectRatio", "none");
    svg.setAttribute("aria-label", `${j.job}: from minute ${j.start} to ${j.end}`);
    const r = document.createElementNS(SVG, "rect");
    for (const [k, v] of Object.entries({ x: (j.start / scale) * 1000, y: 2, width: Math.max(4, (j.minutes / scale) * 1000), height: 14 })) r.setAttribute(k, v);
    if (j.critical) r.setAttribute("class", "critical");
    svg.append(r);
    let end;
    if (editable) {
      end = el("input", { type: "number", min: 0.5, max: 600, step: "any", value: j.minutes, title: "minutes" });
      end.setAttribute("aria-label", `minutes of ${j.job}`);
      end.onchange = () => { const v = Number(end.value); if (v > 0 && v <= 600) typed[j.job] = v; else delete typed[j.job]; run(); };
    } else end = el("output", { textContent: `${j.minutes}${j.shards > 1 ? ` ×${j.shards}` : ""}` });
    return el("div", { className: "bar" }, el("span", { textContent: j.job }), svg, end);
  }));
}

const all = async () => { await loaded; for (const c of last.changes) if (c.applies) picked.add(c.id); return run(); };
const fresh = (text) => { pipeline = text; picked = new Set(); typed = {}; $("#text").value = text; return run(); };
$("#all").onclick = all;
$("#none").onclick = () => { picked.clear(); run(); };
$("#cache").onchange = run;
$("#read").onclick = () => { pipeline = $("#text").value; picked = new Set(); typed = {}; run().then(() => $("#error").hidden && $("#figures").scrollIntoView()); };
$("#reset").onclick = () => fresh(sample);
$("#download").onclick = () => {
  const a = el("a", { href: URL.createObjectURL(new Blob([last.proposed], { type: "text/yaml" })), download: "proposed.yml" });
  a.click();
  URL.revokeObjectURL(a.href);
};

const STEPS = [
  ["#sec-time", "Five jobs run one after another, so every bar is red and the release takes as long as all of them together.", () => fresh(sample)],
  ["#sec-changes", "Lint, tests and the scan use nothing from each other. They now run side by side.", () => { picked.add("parallel"); return run(); }],
  ["#figures", "All changes ticked: compare the two times, and the gates. Production still waits for lint, tests and the scan.", all],
  ["#sec-diff", "This is the edited file: cached image build, four test parts, a short-lived AWS role, and a rollback when pods do not get ready.", () => {}],
  ["#sec-own", "Now paste your own workflow here, then type your real job times.", () => {}],
];
let step = -1;
async function show(n) {
  document.querySelector(".lit")?.classList.remove("lit");
  step = n;
  $("#tour").hidden = n < 0 || n >= STEPS.length;
  if ($("#tour").hidden) return;
  const [target, text, action] = STEPS[n];
  $("#tour-text").textContent = text;
  $("#tour-count").textContent = `${n + 1} of ${STEPS.length}`;
  $("#tour-next").textContent = n === STEPS.length - 1 ? "Done" : "Next";
  await action();
  $(target).classList.add("lit");
  $(target).scrollIntoView({ block: "start" });
}
$("#tour-start").onclick = () => show(0);
$("#tour-next").onclick = () => show(step + 1);
$("#tour-close").onclick = () => show(-1);

const loaded = fetch("api/sample").then((r) => r.json()).then((d) => { sample = d.pipeline; return fresh(sample); });
