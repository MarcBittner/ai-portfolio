// Puts the answer of check.mjs on the page. Nothing here decides anything.
import { judge, spoken } from "./check.mjs";

const $ = (id) => document.getElementById(id);
const json = async (path) => (await get(path)).json();
async function get(path) {
  const r = await fetch(path);
  if (!r.ok) throw new Error(`${path}: ${r.status}`);
  return r;
}

let week;
let counts;

function answer() {
  let r;
  try {
    r = judge({ ...week, next: $("next").value });
  } catch (error) {
    $("status").textContent = error.message;
    return;
  }
  $("sentence").textContent = r.sentence;
  $("sentence").className = r.verdict;
  const num = (share) => Math.round(100 * share);
  $("pair").innerHTML =
    `<tr><td>Speed: days from finished code to the shops</td><td>${r.speed.before}</td><td>${r.speed.now}</td></tr>` +
    `<tr><td>Quality: shops that get in on the first try, out of 100, all together</td><td>${num(r.total.old)}</td><td>${num(r.total.new)}</td></tr>`;
  $("speedline").textContent = r.speed.line;
  let extra = "";
  if (r.waiting) {
    extra = `<p class="note">${r.waiting.shops} shops with a shared counter computer wait. They are not forgotten: ` +
      `${r.waiting.owner} owns them and looks again on ${spoken(r.waiting.look_again)}.</p>`;
  }
  if (r.trial?.shops) {
    extra = `<p class="note">The smallest trial that could settle it: about ${r.trial.shops} shops of this kind for five days, ` +
      "if they get in as often as with the old sign-in. A smaller one could not tell.</p>";
  }
  $("extra").innerHTML = extra;
  $("groups-title").textContent = `Five groups of shops, written down on ${spoken(week.filed.written)}, before the release`;
  $("groups").innerHTML = r.groups.map((g) => {
    let more = "";
    if (g.untried) more = "nobody has tried this version";
    else if (!g.gets) more = "waits";
    else if (g.word === "cannot tell yet") more = g.need ? `about ${g.need} more shops needed` : "too close to the line to say how many";
    return `<tr class="${g.gets ? "" : "waits"}"><td>${g.name}</td><td>${g.untried ? "none" : g.shops}</td><td>${g.old ?? "none"}</td>` +
      `<td>${g.new ?? "none"}</td><td><span class="word ${g.word.split(" ")[0]}">${g.word}</span>${more ? `<br><span class="small">${more}</span>` : ""}</td></tr>`;
  }).join("");
  const limit = week.choice.worst_fall_points;
  $("rule").textContent =
    `Broken: surely worse, and by ${limit} points or more. Fine: surely not ${limit} points worse. ` +
    `The ${limit} points are the manager's choice, not a law. Five groups are five chances to be fooled, ` +
    "so each range is worked at 99% instead of 95% (5% split over five).";
  $("people").textContent = r.people.line;
  $("result").hidden = false;
  $("status").textContent = "";
  $("sentence").scrollIntoView({ behavior: "smooth", block: "start" });
}

const KINDS = {
  one_group_broken: "one group broken", all_fine: "all fine", fault_hits_both: "a fault that hits old and new",
  mix_only_looks_bad: "a mix of shops that only looks bad", group_too_small: "a group too small to tell",
};
const SAID = { stop: "stop", go: "go", not_yet: "not yet" };

function countTable(part) {
  const p = counts[part];
  const row = (what, key, of) =>
    `<tr><td>${what}</td>${["check", "usual"].map((w) => `<td>${p.main[w][key]} of ${p.main[w][of]}</td>`).join("")}</tr>`;
  const small = (w) => `${p.small_fall[w].stop} of ${p.small_fall[w].runs}`;
  return `<div class="box"><table><thead><tr><th>${part === "work" ? "40 releases worked on" : "20 laid aside, run at the end"}</th>` +
    "<th>This check</th><th>The usual way</th></tr></thead><tbody>" +
    row("Let a broken group through", "let_through", "broken_runs") +
    row("Stopped a good release", "stopped", "good_runs") +
    row("Said cannot tell yet", "cannot_tell", "runs") +
    `<tr><td>Separate list, a fall of 3 to 5 points: stopped</td><td>${small("check")}</td><td>${small("usual")}</td></tr>` +
    "</tbody></table></div>";
}

const missName = (m) => `release ${m.release}, draw ${m.draw}`;

function missDetail(m) {
  const names = ["Own computer or phone", "Shared counter computer", "Forgetful browser", "Older computer", "Payment terminal"];
  return `<p><b>${missName(m)}</b> (${m.set === "work" ? "worked on" : "laid aside"}, ${KINDS[m.kind]}): ` +
    `the right answer was ${SAID[m.right]}, the check said ${SAID[m.said]}.</p>` +
    '<div class="box"><table class="groups"><thead><tr><th>Group</th><th>Shops on new</th><th>Old</th><th>New</th><th>Answer</th></tr></thead><tbody>' +
    m.groups.map((g, i) => `<tr><td>${names[i]}</td><td>${g[0]}</td><td>${g[1]}</td><td>${g[2]}</td><td>${g[3]}</td></tr>`).join("") +
    "</tbody></table></div>";
}

function showMiss() {
  const found = /^#miss-(\d+)-(\d+)$/.exec(location.hash);
  const m = found && counts?.misses.find((x) => x.release === +found[1] && x.draw === +found[2]);
  if (m) $("miss").innerHTML = missDetail(m);
}

function fillCounts() {
  const total = (key) => (w) => counts.work.main[w][key] + counts.aside.main[w][key];
  const through = total("let_through"), broken = total("broken_runs"), stopped = total("stopped"), good = total("good_runs");
  $("countline").textContent =
    `On made-up test releases with one kind of shop broken, this check let ${through("check")} of ${broken("check")} go out; ` +
    `one success figure for all shops, the usual way, let ${through("usual")} go out. The price: this check often says ` +
    `“not yet” (${total("cannot_tell")("check")} of ${total("runs")("check").toLocaleString("en-US")} test releases).`;
  $("counts").innerHTML =
    "<p>60 releases were prepared with their right answer before the check was written, and each was drawn 20 times. " +
    "These runs were made beforehand; the button above works its answer out live. " +
    "The usual way: one success figure for all traffic, new against old on the same days, stop when more than 2 points lower.</p>" +
    countTable("work") + countTable("aside") +
    `<p>Where the usual way wins: it never says cannot tell, and it had enough sign-in tries to decide (200) after one day in ` +
    `${(counts.work.usual_had_enough_after_one_day + counts.aside.usual_had_enough_after_one_day).toLocaleString("en-US")} of 1,200 runs, while this check waits five days. ` +
    "It also catches more small falls. This check is not made to see a fall of 3 to 5 points.</p>" +
    `<p>Total over all 60: a good release stopped, this check ${stopped("check")} of ${good("check")}, ` +
    `the usual way ${stopped("usual")} of ${good("usual")}.</p>` +
    `<p>Every miss of this check: ${counts.misses.map((m) => `<a href="#miss-${m.release}-${m.draw}">${missName(m)}</a>`).join(", ") || "none"}.</p>` +
    '<div id="miss"></div>';
}

const TOUR = [
  ["check", "Press “Check before tomorrow”. The total got better, and the answer is still stop."],
  ["next", "Under “Who gets it next?” choose “All but shared-computer shops”, then press again."],
  ["next", "Now choose “All, password first if shared” and press again. No shop has tried it, so the answer is not yet."],
  ["reset", "“Reset sample data” brings back the first visit. That is the tour."],
];
let step = -1;

function tour(to) {
  if (step >= 0) $(TOUR[step][0]).classList.remove("lit");
  step = to < TOUR.length ? to : -1;
  $("tour").hidden = step < 0;
  if (step < 0) return;
  $(TOUR[step][0]).classList.add("lit");
  $(TOUR[step][0]).scrollIntoView?.({ block: "center" });
  $("tour-text").textContent = `${step + 1} of ${TOUR.length}. ${TOUR[step][1]}`;
  $("tour-next").textContent = step === TOUR.length - 1 ? "Close tour" : "Next";
  $("tour-close").hidden = step === TOUR.length - 1;
}

$("check").addEventListener("click", answer);
$("next").addEventListener("change", () => { $("result").hidden = true; });
$("reset").addEventListener("click", () => {
  $("next").value = "all";
  $("result").hidden = true;
  $("counts").hidden = true;
  $("show-counts").textContent = "Show the test results";
  if (counts) $("miss").innerHTML = "";
  location.hash = "";
  tour(TOUR.length);
});
$("start-tour").addEventListener("click", () => tour(0));
$("tour-next").addEventListener("click", () => tour(step + 1));
$("tour-close").addEventListener("click", () => tour(TOUR.length));
$("show-counts").addEventListener("click", () => {
  $("counts").hidden = !$("counts").hidden;
  $("show-counts").textContent = $("counts").hidden ? "Show the test results" : "Hide the test results";
});
addEventListener("hashchange", showMiss);

async function load() {
  try {
    const [log, filed, record, choice] = await Promise.all([
      get("data/week.jsonl.gz").then((r) => r.text()),
      json("data/filed.json"), json("data/record.json"), json("data/choice.json"),
    ]);
    const names = { filed, record, choice };
    week = { ...names, events: log.trim().split("\n").map((line) => JSON.parse(line)) };
    $("check").disabled = false;
    $("status").textContent = "";
  } catch {
    $("status").textContent = "The week of events could not be loaded, so nothing can be checked. Reload the page.";
  }
}

async function loadCounts() {
  try {
    counts = await json("runs/count.json");
    fillCounts();
  } catch {
    $("countline").textContent = "The counts from the prepared releases could not be loaded. Reload the page.";
  }
}

export const ready = Promise.all([load(), loadCounts()]);
