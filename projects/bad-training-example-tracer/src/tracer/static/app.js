const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const number = (n) => n.toLocaleString("en-US");
const FIRST_SHOWN = 10;
let start = null;

async function get(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`The server answered ${response.status}. Reload the page and try again.`);
  return response.json();
}

function fail(error) {
  $("problem").textContent = error.message;
  $("problem").hidden = false;
}

const chosen = () => Number(document.querySelector("input[name=left]:checked").value);

function choose(k) {
  document.querySelector(`input[name=left][value="${k}"]`).checked = true;
}

async function load() {
  start = await get("/api/start");
  const { example, sizes } = start;
  $("request").textContent = example.request;
  $("old-answer").textContent = example.old;
  $("new-answer").textContent = example.new;
  $("io-in").textContent = `${number(sizes.training)} training examples`;
  $("done-before").textContent =
    `These ${start.trainings} trainings were done beforehand; your choice shows the matching one.`;
  $("weights").textContent = number(start.weights);
  $("adapter-weights").textContent = number(start.adapter_weights);
  for (const k of start.numbers) {
    const label = el("label");
    const input = el("input");
    Object.assign(input, { type: "radio", name: "left", value: k });
    label.append(input, el("span", String(k)));
    $("numbers").append(label);
  }
  choose(start.proposed);
  document.querySelector("#choice legend").textContent =
    `Suspect examples to leave out (${start.proposed} is proposed)`;
  $("go").disabled = false;
}

function cell(value, verdict) {
  const td = el("td", undefined, verdict || "");
  td.append(el("b", number(value.middle)), el("small", `${number(value.low)} to ${number(value.high)}`));
  if (verdict) td.append(el("small", verdict === "same" ? "no real change" : verdict));
  return td;
}

function header(names) {
  const tr = el("tr");
  for (const name of names) tr.append(el("th", name));
  return tr;
}

function threeNumbers(data) {
  const rows = [
    ["right", `Right answers, of ${number(start.sizes.testing)}`],
    ["moves_right", `Right when asked to move, of ${number(start.moves)}`],
    ["deleted", "Appointments deleted by mistake"],
  ];
  $("three").replaceChildren(header(["", "Old model", "New model", `Without ${data.left_out}`]));
  for (const [key, name] of rows) {
    const tr = el("tr");
    tr.append(el("td", name), cell(data.old[key]), cell(data.new[key]), cell(data.repaired[key], data.verdicts[key]));
    $("three").append(tr);
  }
}

function range(v) {
  return v.low === v.high ? `${v.middle}` : `${v.middle} (${v.low} to ${v.high})`;
}

function ways(data) {
  $("ways").replaceChildren(header(["Same number left out", "Right", "Right moves", "Deleted", "Planted found"]));
  for (const row of data.ways) {
    const tr = el("tr");
    tr.append(el("td", row.way), ...["right", "moves_right", "deleted"].map((m) => cell(row[m])),
      el("td", data.left_out ? `${row.planted.middle} of ${start.planted}` : "none left out"));
    $("ways").append(tr);
  }
  $("better").textContent = !data.left_out ? "With nothing left out all three are the new model itself."
    : data.better_elsewhere.length ? data.better_elsewhere.join(" ")
    : "Neither of the two beats the traced ranking on any of the three numbers.";
}

function item(example) {
  const li = el("li");
  li.append(el("q", example.request));
  const taught = el("div", `Taught: ${example.taught}`, example.planted ? "taught" : "fine");
  li.append(taught);
  if (example.planted) {
    li.append(el("div", `Right: ${example.right}`), el("span", "planted wrong example", "tag"));
  } else {
    li.append(el("span", "this one was right", "tag good"));
  }
  return li;
}

function list(examples, all) {
  const visible = all ? examples : examples.slice(0, FIRST_SHOWN);
  $("examples").replaceChildren(...visible.map(item));
  $("more").hidden = visible.length === examples.length;
  $("more").textContent = `Show all ${examples.length}`;
  $("more").onclick = () => list(examples, true);
}

function render(data) {
  const k = data.left_out;
  $("result-title").textContent = k ? `Trained again without ${k} examples` : "Nothing left out: this is the new model";
  threeNumbers(data);
  $("how-counted").textContent =
    `Middle of ${start.seeds} runs that differ only in their random start, with lowest to highest below. ` +
    "A change smaller than that spread counts as no real change. Counted on requests no model trained on.";
  $("count").textContent = k
    ? `${k} left out: ${range(data.planted)} of the ${start.planted} planted wrong examples are among them, ` +
      `and ${range(data.decoys)} of the ${start.decoys} odd but right ones.`
    : `0 left out: all ${start.planted} planted wrong examples stay in, so the mistake stays.`;
  $("again").textContent = `"${start.example.request}" in the first run now gives: ` +
    `${data.example_now.answer} (${data.example_now.right ? "right" : "wrong"}).`;
  const t = start.timings;
  $("answer-time").textContent =
    `The extra weights are added into the model before use, so its size and answer time stay the same; the gap below is measurement noise. ` +
    `Old: ${t.old.middle_ms} ms middle, ${t.old.p95_ms} ms for 95 of 100. Repaired (at ${start.proposed} left out): ` +
    `${t.repaired.middle_ms} ms and ${t.repaired.p95_ms} ms. Measured on a plain processor, no GPU.`;
  ways(data);
  $("list-title").textContent = k ? "Left out, worst first" : "";
  $("list-note").textContent = k ? "From the first of the five runs. Each example shows the command it taught." : "";
  list(data.examples, false);
  $("result").hidden = false;
}

async function train() {
  $("problem").hidden = true;
  try {
    render(await get(`/api/result?left_out=${chosen()}`));
    $("result").scrollIntoView({ behavior: "smooth" });
  } catch (error) {
    fail(error);
  }
}

const STEPS = [
  ["case", () => "One request, asked twice. After the extra training the helper deletes what it used to move."],
  ["choice", () => `Some training examples taught this. Choose how many suspects to drop; ${start.proposed} was picked by a rule set beforehand.`],
  ["go", () => "Press the dark button. If you press Next, the tour presses it for you."],
  ["result", () => "Read the three numbers, then the examples below them. Afterwards try 0 and 320."],
];
let step = -1;

function tour(next) {
  document.querySelector(".marked")?.classList.remove("marked");
  step = next;
  $("tour").hidden = step < 0;
  if (step < 0) return;
  const [id, text] = STEPS[step];
  $("tour-text").textContent = text();
  $("tour-count").textContent = `Step ${step + 1} of ${STEPS.length}`;
  $("tour-next").textContent = step === STEPS.length - 1 ? "Close the tour" : "Next";
  $(id).classList.add("marked");
  if (id !== "result") $(id).scrollIntoView({ block: "center", behavior: "smooth" });
}

$("go").addEventListener("click", async () => {
  await train();
  if (step === 2) tour(3);
});
$("tour-start").addEventListener("click", () => start && tour(0));
$("tour-next").addEventListener("click", async () => {
  if (step === 2) {
    await train();
    tour(3);
  } else {
    tour(step === STEPS.length - 1 ? -1 : step + 1);
  }
});
$("reset").addEventListener("click", () => {
  tour(-1);
  $("result").hidden = true;
  $("problem").hidden = true;
  for (const d of document.querySelectorAll("details")) d.open = false;
  if (start) choose(start.proposed);
  window.scrollTo({ top: 0 });
});

load().catch(fail);
