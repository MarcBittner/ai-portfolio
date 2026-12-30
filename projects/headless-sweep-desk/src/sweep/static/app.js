const $ = (id) => document.getElementById(id);
const form = $("form");
const DEFAULTS = {
  place: "cluster", data: "open", cell_min: 5, cell_max: 14, cell_steps: 12, wall_min: 0.4, wall_max: 2.4, wall_steps: 10,
  minutes_at_8mm: 6, workers: 24, seats: 32, memory_gb: 8, retries: 2, timeout_min: 30, pressure_max_kpa: 40,
};
let history = [];
let result = null;

const fill = (values) => Object.entries(values).forEach(([k, v]) => (form.elements[k].value = v));

function read() {
  const out = {};
  for (const [k, v] of new FormData(form)) out[k] = k === "place" || k === "data" ? v : v === "" ? null : Number(v);
  return out;
}

const clock = (m) => (m < 90 ? `${Math.round(m)} min` : `${(m / 60).toFixed(1)} h`);
const usd = (v) => `$${v.toFixed(2)}`;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

const tr = (cells) => {
  const row = el("tr");
  cells.forEach((c) => row.append(el("td", c)));
  return row;
};

function describe(r) {
  const head = `Variant ${r.variant}: cell ${r.cell_mm} mm, wall ${r.wall_mm} mm`;
  return r.heat_kw === null ? `${head}: no result (${r.status}).` : `${head}: ${r.heat_kw} kW, ${r.pressure_kpa} kPa, ${r.mass_kg} kg (${r.status}).`;
}

function draw(study) {
  $("blocked").hidden = !result.blocked;
  $("results").hidden = !!result.blocked;
  $("again").disabled = !!result.blocked || result.succeeded === result.variants;
  if (result.blocked) {
    $("blocked-text").textContent = result.blocked;
    return;
  }
  const lost = result.variants - result.succeeded;
  $("n-ok").textContent = `${result.succeeded}/${result.variants}`;
  $("n-failed").textContent = lost;
  $("n-time").textContent = clock(result.minutes);
  $("n-cost").textContent = usd(result.cost_usd);
  $("n-slots").textContent = result.slots;
  $("n-retried").textContent = result.retried;
  const top = Math.max(1, ...result.load);
  $("load").replaceChildren(...result.load.map((n) => {
    const bar = el("i");
    bar.style.height = `${(100 * n) / top}%`;
    return bar;
  }));
  $("load").setAttribute("aria-label", `Up to ${result.peak} jobs at once over ${clock(result.minutes)}`);
  $("limit").textContent = `Peak ${result.peak}. You asked for ${study.workers} workers with ${study.seats} licence seats.` +
    (study.seats < study.workers ? " The seats are the limit." : "") + (result.reused ? ` ${result.reused} earlier results reused, ${result.ran} run.` : "");
  $("failures").replaceChildren(...(result.failed.length ? result.failed.map((f) => el("li", `${f.count} × ${f.reason}: ${f.advice}.`)) : [el("li", "Nothing failed.")]));
  $("events").replaceChildren(...result.events.map((e) => tr([e.minute, e.variant, e.attempt, e.what, e.then])));
  $("more").textContent = result.event_count > result.events.length ? `The first ${result.events.length} of ${result.event_count} events.` : "";
  const cells = result.rows;
  $("map").style.gridTemplateColumns = `repeat(${study.cell_steps}, minmax(0, 44px))`;
  const squares = [];
  for (let w = 0; w < study.wall_steps; w++) {
    for (let c = 0; c < study.cell_steps; c++) {
      const r = cells[c * study.wall_steps + w];
      const square = el("button", undefined, r.status + (result.best && result.best.variant === r.variant ? " best" : ""));
      square.type = "button";
      square.setAttribute("aria-label", describe(r));
      square.onclick = () => ($("picked").textContent = describe(r));
      squares.push(square);
    }
  }
  $("map").replaceChildren(...squares);
  $("picked").textContent = "";
  $("best").textContent = result.best
    ? `Most heat within ${study.pressure_max_kpa} kPa (outlined): ${describe(result.best)} ${result.feasible} variants are within the limit.`
    : `No successful variant is within ${study.pressure_max_kpa} kPa.`;
  $("places").replaceChildren(...result.places.map((p) => tr(p.blocked ? [p.place, "refused: export-controlled", "", "", ""] : [p.place, p.slots, clock(p.minutes), usd(p.cost_usd), p.failed])));
  $("file-name").textContent = result.job_file.name;
  $("file").textContent = result.job_file.text;
  $("copy").textContent = "Copy";
}

async function run(reuse) {
  const study = read();
  const missing = Object.keys(study).find((k) => study[k] === null);
  $("error").textContent = missing ? `${missing}: enter a number` : "";
  if (missing) return false;
  $("note").textContent = "Running…";
  try {
    const res = await fetch("/api/sweep", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ study, previous: reuse ? history : [] }),
    });
    const body = await res.json();
    if (!res.ok) {
      $("error").textContent = body.detail;
      $("note").textContent = "";
      return false;
    }
    result = body;
    if (!body.blocked) history = reuse ? [...history, study].slice(-5) : [study];
    draw(study);
    $("note").textContent = body.blocked ? "" : reuse ? `Second run: ${body.reused} reused, ${body.ran} run again.` : `Sweep finished: ${body.variants} variants.`;
    return true;
  } catch {
    $("error").textContent = "The server did not answer. Try again.";
    $("note").textContent = "";
    return false;
  }
}

const STEPS = [
  ["form", "A study is one parametric design and the ranges to try. These defaults make 120 variants."],
  ["s-run", "All 120 were run with nobody at the keyboard. The number of jobs at once is the smallest of workers, licence seats and what the place has."],
  ["s-fail", "Out of memory is retried with more memory, an interrupted node is retried, and a shape that cannot exist is never retried."],
  ["s-map", "Every variant keeps its state, so you can see which part of the design space has no answer and why."],
  ["s-places", "The same study on three places. Set Data class to Export-controlled and the commercial cloud is refused."],
  ["s-file", "The job file for the chosen place. Change retries or memory, then use Run only what did not succeed."],
];
let step = 0;

function show(i) {
  step = i;
  $("coach").hidden = false;
  document.body.classList.add("touring");
  $("coach-text").textContent = `${i + 1} of ${STEPS.length}. ${STEPS[i][1]}`;
  $("coach-next").textContent = i === STEPS.length - 1 ? "Finish" : "Next";
  document.querySelectorAll(".focus").forEach((n) => n.classList.remove("focus"));
  $(STEPS[i][0]).classList.add("focus");
  $(STEPS[i][0]).scrollIntoView({ behavior: "smooth", block: "start" });
}

function end() {
  $("coach").hidden = true;
  document.body.classList.remove("touring");
  document.querySelectorAll(".focus").forEach((n) => n.classList.remove("focus"));
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (await run(false)) $(result.blocked ? "blocked" : "s-run").scrollIntoView({ behavior: "smooth" });
});
$("again").onclick = async () => {
  if (await run(true)) $(result.blocked ? "blocked" : "s-run").scrollIntoView({ behavior: "smooth" });
};
$("to-cluster").onclick = () => {
  form.elements.place.value = "cluster";
  form.requestSubmit();
};
$("tour").onclick = async () => {
  fill(DEFAULTS);
  if (await run(false)) show(0);
};
$("reset").onclick = () => {
  end();
  fill(DEFAULTS);
  run(false);
};
$("coach-next").onclick = () => (step === STEPS.length - 1 ? end() : show(step + 1));
$("coach-end").onclick = end;
$("copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText($("file").textContent);
    $("copy").textContent = "Copied";
  } catch {
    $("copy").textContent = "Select the text and copy it";
  }
};
$("csv").onclick = () => {
  const keys = ["variant", "cell_mm", "wall_mm", "status", "mass_kg", "heat_kw", "pressure_kpa"];
  const text = [keys.join(","), ...result.rows.map((r) => keys.map((k) => r[k] ?? "").join(","))].join("\n");
  const link = el("a");
  link.href = URL.createObjectURL(new Blob([text], { type: "text/csv" }));
  link.download = "sweep-results.csv";
  link.click();
  URL.revokeObjectURL(link.href);
};

fill(DEFAULTS);
run(false);
