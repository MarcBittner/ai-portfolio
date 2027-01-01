const $ = (id) => document.getElementById(id);
const form = $("ask");
const seconds = (ms) => `${(ms / 1000).toFixed(2)} s`;
let asked = false;
let turn = 0;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function showLimit() {
  $("limitout").textContent = `${(Number($("limit").value) / 1000).toFixed(1)} s`;
}

async function getJson(url) {
  const reply = await fetch(url);
  const body = await reply.json();
  if (!reply.ok) throw new Error(typeof body.detail === "string" ? body.detail : "The request was refused.");
  return body;
}

function fail(error) {
  $("error").textContent = error.message || "The page could not reach its server. Try again.";
  $("error").hidden = false;
}

function word([kind, text, said]) {
  if (kind === "missing") return el("del", text);
  if (kind === "same") return document.createTextNode(text);
  const node = el("mark", text, kind);
  if (kind === "wrong") node.append(el("small", ` (said: ${said})`));
  return node;
}

let shownFor = null;

function showClips(listen) {
  $("clips").replaceChildren(...listen.map((clip, i) => {
    const item = el("li");
    const player = el("audio");
    player.controls = true;
    player.preload = "none";
    player.src = `audio/${clip.file}`;
    player.setAttribute("aria-label", `Recording ${i + 1}, ${clip.seconds} seconds`);
    const said = el("p");
    item.append(el("strong", `Recording ${i + 1}`));
    said.append(el("span", "Said", "who"), clip.said);
    item.append(player, said);
    for (const line of clip.lines) {
      const p = el("p");
      p.append(el("span", line.ways.length === 4 ? "All four wrote" : `${line.ways.join("; ")} wrote`, "who"));
      for (const w of line.words) p.append(word(w), " ");
      item.append(p);
    }
    return item;
  }));
}

function show(v) {
  $("headline").textContent = v.headline;
  $("ways").tBodies[0].replaceChildren(...v.rows.map((r) => {
    const tr = el("tr", undefined, r.way === v.take ? "take" : "");
    tr.append(el("td", r.name), el("td", seconds(r.slowest_ms)), el("td", seconds(r.typical_ms)), el("td", r.wrong_per_hundred.toFixed(1)),
      el("td", r.size_mb.toFixed(0)), el("td", r.under ? "yes" : "no", r.under ? "yes" : "no"));
    return tr;
  }));
  const first = v.rows[0];
  $("samples").textContent = `Each row: ${first.samples} waits timed (${v.sentences} sentences, ${v.rounds} times each), ${first.slower_samples} of them longer than the figure shown.`;
  $("findings").replaceChildren(...v.findings.map((f) => el("li", f)));
  if (shownFor !== v.speakers) {
    showClips(v.listen);
    shownFor = v.speakers;
  }
  $("answer").hidden = false;
}

async function answer() {
  const mine = ++turn;
  try {
    const v = await getJson(`api/verdict?speakers=${form.elements.speakers.value}&limit_ms=${$("limit").value}`);
    if (mine !== turn) return;
    $("error").hidden = true;
    show(v);
  } catch (error) {
    fail(error);
  }
}

async function about() {
  try {
    const a = await getJson("api/about");
    const lines = [
      `${a.model.name}, a small open speech model (${a.model.licence} licence), run with ONNX Runtime ${a.versions.onnxruntime}.`,
      `${a.machine.int8_instructions ? "This processor has instructions made for 8-bit arithmetic (VNNI). Without them the 8-bit copy may behave differently." : "This processor has no instructions made for 8-bit arithmetic."}`,
      `The smaller copy is made with ONNX Runtime's dynamic quantisation: stored numbers go from 32 bits to 8 where it supports that.`,
      `Processor: ${a.machine.processor}, ${a.machine.cores} virtual cores, ${a.machine.threads} threads for every way. Measured ${a.measured_at}.`,
      `${a.speech.sentences} sentences (${a.ref_words} words), drawn with seed ${a.speech.seed} from the ${a.speech.pool} of ${a.speech.set}, ${a.speech.mean_seconds} s long on average.`,
      `${a.rounds} rounds, ways taken in a changing order, ${a.warmup_moments} warm-up moments thrown away each time.`,
      `When several speak, their sentences end within ${a.spread_ms} milliseconds of each other. That spread is made up.`,
    ];
    const list = $("method");
    list.replaceChildren(...lines.map((t) => el("li", t)));
    const credit = el("li", "Speech: ");
    const link = el("a", "LibriSpeech");
    link.href = "https://www.openslr.org/12";
    const licence = el("a", "CC BY 4.0");
    licence.href = "https://creativecommons.org/licenses/by/4.0/";
    credit.append(link, " by its authors, ", licence, ". The ten recordings are converted to MP3.");
    list.append(credit);
  } catch (error) {
    fail(error);
  }
}

const TOUR = [
  ["#ask", "1 of 4. Choose how many speak at once and the longest wait you accept. The button gives the answer."],
  ["#headline", "2 of 4. This line is the answer. The table below shows why, for all four ways."],
  ["#limitbox", "3 of 4. Move the limit, or change the number of people. The answer follows at once."],
  ["#listen", "4 of 4. Play a recording and see which words each copy got wrong."],
];
let step = -1;

function tour(next) {
  document.querySelectorAll(".spot").forEach((n) => n.classList.remove("spot"));
  step = next;
  $("tour").hidden = step < 0;
  if (step < 0) return;
  const [target, text] = TOUR[step];
  $("tourtext").textContent = text;
  $("tournext").textContent = step === TOUR.length - 1 ? "Close tour" : "Next";
  const node = document.querySelector(target);
  node.classList.add("spot");
  node.scrollIntoView({ block: "start", behavior: "smooth" });
}

$("tourstart").addEventListener("click", () => tour(0));
$("tournext").addEventListener("click", async () => {
  if (step === TOUR.length - 1) return tour(-1);
  if (step === 0 && !asked) {
    asked = true;
    await answer();
  }
  tour(step + 1);
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  asked = true;
  await answer();
  $("headline").scrollIntoView({ block: "start", behavior: "smooth" });
});
form.addEventListener("input", () => {
  showLimit();
  if (asked) answer();
});
$("startover").addEventListener("click", () => {
  turn++;
  asked = false;
  shownFor = null;
  form.reset();
  showLimit();
  tour(-1);
  $("answer").hidden = true;
  $("error").hidden = true;
  $("clips").replaceChildren();
  window.scrollTo({ top: 0 });
});

// A reload is a first visit too: some browsers would otherwise keep the old choices.
form.reset();
showLimit();
about();
