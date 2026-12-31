const $ = (id) => document.getElementById(id);
const METHODS = ["fp", "net"];
const TOUR = [
  "Step 1 of 4: with Tune 1, speed 100% and key not changed, press Ask both.",
  "Step 2 of 4: move Key two half tones up, press Ask both and listen.",
  "Step 3 of 4: now also move Speed to 125% and press Ask both again.",
  "Step 4 of 4: look at How often each one is right, below: all 90 settings at once.",
];
let start = null;
let step = -1;
let asked = 0;

const keyText = (k) =>
  k === 0 ? "not changed" : `${Math.abs(k)} half tone${Math.abs(k) > 1 ? "s" : ""} ${k > 0 ? "up" : "down"}`;
const pieceText = (n) => {
  const p = start.pieces[n - 1];
  return `Tune ${p.number}: ${p.sound}, ${p.bpm} beats a minute`;
};
const current = () => ({ piece: +$("piece").value, speed: +$("speed").value, key: +$("key").value });

async function json(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(response.status);
  return response.json();
}

async function load() {
  $("error").hidden = true;
  try {
    start = await json("/api/start");
  } catch {
    $("error").hidden = false;
    return;
  }
  $("piece").replaceChildren(...start.pieces.map((p) => new Option(pieceText(p.number), p.number)));
  for (const method of METHODS) drawGrid(method);
  const tried = start.grid.reduce((sum, c) => sum + c.tried, 0);
  const [fp, net] = METHODS.map((m) => start.grid.reduce((sum, c) => sum + c[m], 0));
  const fpAhead = start.grid.filter((c) => c.fp > c.net).length;
  const tied = start.grid.filter((c) => c.fp === c.net).length;
  const keyChanged = start.grid.filter((c) => c.key !== 0).reduce((sum, c) => sum + c.fp, 0);
  const plain = start.grid.find((c) => c.speed === 100 && c.key === 0);
  $("totals").textContent =
    `Over all ${tried} copies (every setting of every tune) the fingerprint was right ${fp} times and the network ${net} times. ` +
    `With the key changed, the fingerprint was right ${keyChanged} times. With nothing changed, it was right on ` +
    `${plain.fp} of ${plain.tried} tunes and the network on ${plain.net}. The fingerprint did better on ` +
    `${fpAhead} of ${start.grid.length} squares and equally well on ${tied}.`;
  $("ask").disabled = false;
  mark();
}

function drawGrid(method) {
  const table = $(`grid-${method}`);
  table.replaceChildren();
  const head = table.insertRow();
  head.append(th("key"), ...start.speeds.map((s) => th(`${s}`)));
  for (const key of [...start.keys].reverse()) {
    const row = table.insertRow();
    row.append(th(key > 0 ? `+${key}` : `${key}`));
    for (const speed of start.speeds) {
      const c = start.grid.find((g) => g.speed === speed && g.key === key);
      const cell = row.insertCell();
      const share = c[method] / c.tried;
      cell.textContent = c[method];
      cell.dataset.at = `${speed},${key}`;
      cell.style.background = `hsl(231 55% ${96 - share * 56}%)`;
      cell.style.color = share > 0.55 ? "#fff" : "#17212b";
      cell.title = `speed ${speed}%, key ${keyText(key)}: ${c[method]} of ${c.tried}`;
    }
  }
  table.createCaption().textContent = "Across: speed in percent. Down: half tones up (+) or down (-).";
}

function th(text) {
  const cell = document.createElement("th");
  cell.textContent = text;
  return cell;
}

function mark() {
  const { speed, key } = current();
  $("speed-out").textContent = `${speed}%`;
  $("key-out").textContent = keyText(key);
  document.querySelectorAll("td").forEach((c) => c.classList.toggle("here", c.dataset.at === `${speed},${key}`));
}

function show(method, a) {
  const card = $(`card-${method}`);
  card.dataset.verdict = a.verdict;
  card.querySelector(".says").textContent =
    a.verdict === "none" ? "Names no tune" : `Says Tune ${a.named}: ${a.verdict}`;
  card.querySelector(".why").textContent =
    `Closest match scored ${a.score.toFixed(3)} (1 is the most). ` +
    `It takes more than ${a.bar.toFixed(3)} to name a tune.`;
}

async function ask(event) {
  event.preventDefault();
  const now = current();
  const turn = ++asked;
  $("error").hidden = true;
  let answer;
  try {
    answer = await json(`/api/ask?piece=${now.piece}&speed=${now.speed}&key=${now.key}`);
  } catch {
    $("error").hidden = false;
    return;
  }
  if (turn !== asked) return;
  $("waiting").hidden = true;
  $("answer").hidden = false;
  $("asked").textContent = `You asked about Tune ${now.piece} at ${now.speed}% speed, key ${keyText(now.key)}.`;
  for (const method of METHODS) show(method, answer[method]);
  $("changed").src = `/api/sound/${now.piece}/${now.speed}/${now.key}`;
  $("original").src = `/api/sound/${now.piece}/100/0`;
  // A browser may refuse to play by itself; the player's own button still works then.
  $("changed").play().catch(() => {});
  if (window.innerWidth < 820) $("asked").scrollIntoView({ behavior: "smooth" });
}

function tour(next) {
  step = next;
  $("tour").hidden = step < 0;
  if (step < 0) return;
  $("tour-text").textContent = TOUR[step];
  $("tour-next").textContent = step === TOUR.length - 1 ? "Close tour" : "Next step";
}

function reset() {
  asked++;
  $("controls").reset();
  for (const id of ["changed", "original"]) {
    $(id).pause();
    $(id).removeAttribute("src");
    $(id).load();
  }
  $("answer").hidden = true;
  $("waiting").hidden = false;
  tour(-1);
  mark();
  window.scrollTo(0, 0);
}

$("controls").addEventListener("submit", ask);
$("controls").addEventListener("input", mark);
$("tour-start").addEventListener("click", () => tour(0));
$("tour-next").addEventListener("click", () => tour(step === TOUR.length - 1 ? -1 : step + 1));
$("reset").addEventListener("click", reset);
$("retry").addEventListener("click", () => (start ? $("controls").requestSubmit() : load()));
load();
