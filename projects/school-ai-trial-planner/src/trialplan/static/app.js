const $ = (id) => document.getElementById(id);
const form = $("form");
let defaults = {};
let last = null;

const effect = (v) => (v === null ? "not estimable" : v.toFixed(3));
const schools = (v) => (v === null ? "over 5,000" : v.toLocaleString("en-US"));

function lines(row, s) {
  return [
    ["Smallest effect the study can find", effect(row.mdes)],
    ["Effect needed on a user", effect(row.effect_per_user)],
    [`Schools needed to find ${s.target} on a user`, schools(row.schools_needed)],
    [`Smallest effect, ${Math.round(s.subgroup * 100)}% subgroup`, effect(row.mdes_subgroup)],
    [s.versions > 1 ? `Smallest effect, each of ${s.versions} versions` : "Smallest effect, one version", effect(row.mdes_per_version)],
  ];
}

function show(out) {
  const best = out.rows.find((r) => r.design === out.fewest_schools);
  $("verdict").textContent = best
    ? `Fewest schools: "${best.label}", ${schools(best.schools_needed)} schools. The count assumes the comparison groups get the tool no more often than you entered above.`
    : "No design reaches the target with up to 5,000 schools.";
  $("cards").replaceChildren(...out.rows.map((row) => {
    const card = document.createElement("article");
    card.className = "card" + (row === best ? " best" : "");
    const title = document.createElement("h3");
    title.textContent = row.label + " ";
    if (row === best) {
      const tag = document.createElement("span");
      tag.className = "tag";
      tag.textContent = "fewest schools";
      title.append(tag);
    }
    const list = document.createElement("dl");
    for (const [name, value] of lines(row, out.settings)) {
      const line = document.createElement("div");
      const dt = document.createElement("dt");
      const dd = document.createElement("dd");
      dt.textContent = name;
      dd.textContent = value;
      line.append(dt, dd);
      list.append(line);
    }
    card.append(title, list);
    return card;
  }));
  $("results").hidden = false;
}

async function compare() {
  const body = {};
  for (const input of form.querySelectorAll("input")) {
    body[input.name] = input.value === "" ? null : Number(input.value);
    input.removeAttribute("aria-invalid");
  }
  $("error").hidden = true;
  $("compare").disabled = true;
  try {
    const answer = await fetch("/api/plan", { method: "POST", body: JSON.stringify(body) });
    const out = await answer.json();
    if (!answer.ok) throw out;
    last = out;
    show(out);
    return true;
  } catch (problem) {
    last = null;
    $("results").hidden = true;
    $("error").textContent = problem.error || "The server did not answer. Try again.";
    $("error").hidden = false;
    const input = form.elements[problem.field];
    if (input) {
      input.closest("details")?.setAttribute("open", "");
      input.setAttribute("aria-invalid", "true");
      input.focus();
    }
    return false;
  } finally {
    $("compare").disabled = false;
  }
}

function fill() {
  for (const [name, value] of Object.entries(defaults)) form.elements[name].value = value;
}

function memo() {
  const s = last.settings;
  const text = [
    "Design memo: trial of an AI learning tool in K-12 classrooms",
    "Planning figures from assumed values. Not data from any study.",
    "",
    "Settings",
    ...Object.entries(s).map(([name, value]) => `  ${name}: ${value}`),
    "",
    ...last.rows.flatMap((row) => [row.label, ...lines(row, s).map(([name, value]) => `  ${name}: ${value}`), ""]),
    "Method: minimum detectable effect sizes for cluster and blocked randomized designs (Dong and Maynard, 2013),",
    "80% power, two-sided 5% test, half assigned to the tool.",
  ].join("\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  link.download = "design-memo.txt";
  link.click();
  URL.revokeObjectURL(link.href);
}

const STEPS = [
  ["group-size", "Set the size of the study: schools, classrooms, students, and the smallest effect worth finding."],
  ["group-use", "An AI tool is not used by everyone assigned to it, and comparison students may get hold of it. Say how much."],
  ["results", "Three designs side by side. Read the effect each can find, and how many schools it needs."],
  ["memo", "Take the settings and results away as a plain-text memo for a proposal draft."],
];
let step = 0;

function unspot() {
  document.querySelectorAll(".spot").forEach((el) => el.classList.remove("spot"));
}

async function tour(index) {
  step = index;
  unspot();
  if (step >= STEPS.length) return endTour();
  const [id, text] = STEPS[step];
  if (id === "results" && !(await compare())) {
    fill();
    await compare();
  }
  $(id).classList.add("spot");
  $(id).scrollIntoView({ block: "start" });
  $("tour-text").textContent = `${step + 1} of ${STEPS.length}. ${text}`;
  $("tour-next").textContent = step === STEPS.length - 1 ? "Done" : "Next";
  $("tour").hidden = false;
}

function endTour() {
  unspot();
  $("tour").hidden = true;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (await compare()) $("results").scrollIntoView({ block: "start" });
});
$("reset").addEventListener("click", () => {
  fill();
  compare();
});
$("memo").addEventListener("click", memo);
$("tour-start").addEventListener("click", () => tour(0));
$("tour-next").addEventListener("click", () => tour(step + 1));
$("tour-end").addEventListener("click", endTour);

fetch("/api/defaults").then((r) => r.json()).then((values) => {
  defaults = values;
  fill();
});
