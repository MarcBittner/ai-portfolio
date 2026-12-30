const $ = id => document.getElementById(id);
const el = (tag, text, cls) => { const e = document.createElement(tag); e.textContent = text; if (cls) e.className = cls; return e; };
let last;

async function post(url, body) {
  const r = await fetch(url, {method: "POST", body: JSON.stringify(body)});
  const data = await r.json().catch(() => ({error: "the server did not answer"}));
  if (!r.ok) throw new Error(data.error);
  return data;
}

for (const id of ["hidden", "samples", "units"]) $(id).oninput = () => { $(id + "-out").textContent = $(id).value; };
$("scenario").onchange = () => { $("hidden").disabled = $("scenario").value === "honest"; };

$("run").onclick = async () => {
  $("error").textContent = "";
  $("run").disabled = true;
  try {
    last = await post("/api/inspect", {scenario: $("scenario").value, hidden: Number($("hidden").value),
      samples: Number($("samples").value), units: Number($("units").value), seed: Number($("seed").value)});
    show(last);
  } catch (e) {
    $("error").textContent = e.message;
  }
  $("run").disabled = false;
};

function show(d) {
  const flagged = d.rows.filter(r => r.failures.length);
  $("result").hidden = false;
  $("verdict").textContent = d.caught ? `Inspection failed: ${flagged.length} of ${d.samples} opened records ${flagged.length === 1 ? "does" : "do"} not hold`
    : d.truth.bad_records ? "Nothing found, although a hidden job ran" : "Nothing found: every opened record holds";
  $("verdict").className = d.caught ? "bad" : d.truth.bad_records ? "warn" : "good";
  const pct = (d.truth.catch_chance * 100).toFixed(1) + " %";
  const facts = [["Chance this much looking catches it", d.truth.bad_records ? pct : "nothing to catch"],
    ["Records needed for a 95 % chance", d.truth.samples_for_95 ?? "nothing to catch"],
    ["Records that hide something (the inspector cannot see this)", d.truth.bad_records],
    ["Filler answers you recomputed", d.work_recomputed]];
  $("facts").replaceChildren(...facts.flatMap(([k, v]) => [el("dt", k), el("dd", v)]));
  $("root").textContent = d.root;
  const ordered = [...flagged, ...d.rows.filter(r => !r.failures.length)];
  $("rows").replaceChildren(...ordered.map(r => {
    const li = el("li", "", r.failures.length ? "bad" : "good");
    li.append(el("b", `${r.id}: ${r.failures.length ? "fails" : "holds"}`),
      el("span", `declared ${r.declared} + filler ${r.filled} of 40 · ${r.traffic} GB · ${r.recomputed} recomputed`),
      el("span", r.failures.join("; ")));
    return li;
  }));
  const row = d.rows[0];
  $("tamper").hidden = false;
  $("t-id").textContent = row.id;
  $("t-value").value = row.traffic;
  $("t-result").textContent = "";
}

$("t-check").onclick = async () => {
  const row = last.rows[0];
  const record = {...row.record, interconnect_gb: Number($("t-value").value)};
  try {
    const d = await post("/api/proof", {record, proof: row.proof, root: last.root});
    $("t-result").textContent = d.matches ? "Matches the commitment." : "Does not match the commitment: the record was changed.";
    $("t-result").className = d.matches ? "good" : "bad";
  } catch (e) {
    $("t-result").textContent = e.message;
  }
};

const steps = [
  ["setup", "An operator has run a job it did not declare. It invents the filler answers that job left no room for. Press Run inspection."],
  ["result", "You opened only some records. The chance shows how often this much looking would catch the cheat. Raise the two sliders and run again."],
  ["setup", "Choose 'log edited after commitment' and run again: edited records no longer match the root."],
  ["tamper", "Now edit a figure yourself and check it. Any change breaks the match."],
];
let step = 0;
function guide() {
  const [target, text] = steps[step];
  $("tour").hidden = false;
  $("tour-text").textContent = `${step + 1} of ${steps.length}. ${text}`;
  $("tour-next").textContent = step === steps.length - 1 ? "Finish" : "Next";
  document.querySelectorAll(".focus").forEach(e => e.classList.remove("focus"));
  if (!$(target).hidden) { $(target).classList.add("focus"); $(target).scrollIntoView({behavior: "smooth", block: "start"}); }
}
function endTour() { $("tour").hidden = true; document.querySelectorAll(".focus").forEach(e => e.classList.remove("focus")); }
$("tour-start").onclick = () => { step = 0; guide(); };
$("tour-next").onclick = async () => {
  if (++step >= steps.length) return endTour();
  if (!last) await $("run").onclick();
  guide();
};
$("tour-end").onclick = endTour;
