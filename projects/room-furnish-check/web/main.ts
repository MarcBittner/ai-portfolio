import { ROOMS, type Room } from "./data";
import { changes, check, itemOf, money, type Piece } from "./check";
import { makeScene, type Scene } from "./scene";
import recorded from "./recorded.json";

type Run = { room: string; n: number; tries: Piece[][] };
const runs = recorded.runs as Run[];
const roomOf = (id: string) => ROOMS.find((r) => r.id === id)!;
const results = (run: Run) => run.tries.map((t) => check(roomOf(run.room), t));
// The run shown for a room is the one that needed the most tries and still passed.
const shownRun = (room: Room) => {
  const mine = runs.filter((r) => r.room === room.id);
  const passed = mine.filter((r) => results(r).at(-1)!.ok);
  return (passed.length ? passed : mine).reduce((a, b) => (b.tries.length > a.tries.length ? b : a));
};

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
const el = (tag: string, text = "", cls = "") => Object.assign(document.createElement(tag), { textContent: text, className: cls });
const slider = $<HTMLInputElement>("budget");

let room = ROOMS[0], run: Run | null = null, tryNo = 0, pieces: Piece[] = [], budget = room.budget, selected = -1;

let scene: Scene | null = null;
try {
  scene = makeScene($("stage"), $("labels"), {
    move(i, x, z) { pieces[i] = { ...pieces[i], x, z }; render(); },
    pick(i) { selected = i; render(); },
  });
} catch {
  $("stage").append(el("p", "This browser cannot draw 3D (WebGL is off). The list and the checks still work."));
}

const feet = (inches: number) => `${Math.floor(inches / 12)} ft${inches % 12 ? ` ${inches % 12} in` : ""}`;

function setRoom(next: Room) {
  room = next; run = null; pieces = []; selected = -1; budget = room.budget;
  for (const b of $("rooms").children) b.setAttribute("aria-pressed", String((b as HTMLElement).dataset.id === room.id));
  $("brief").textContent = `Made-up room, ${feet(room.w)} by ${feet(room.d)}, budget ${money(room.budget)}. Wish: “${room.wish}”`;
  $("result").hidden = true;
  $("hint").textContent = "The empty room. Drag to turn it.";
  $("above").textContent = "Look from above";
  scene?.setRoom(room);
  turnState();
}

function showTry(n: number) {
  tryNo = n;
  pieces = run!.tries[n].map((p) => ({ ...p }));
  selected = -1;
  budget = room.budget;
  render();
}

function furnish() {
  run = shownRun(room);
  $("result").hidden = false;
  $("hint").textContent = "Drag a piece to move it, or drag the floor to turn the room. Green: the walkway.";
  slider.max = String(room.budget);
  slider.min = String(Math.floor(room.budget / 2 / 50) * 50);
  showTry(run.tries.length - 1);
}

function turnState() {
  const b = $<HTMLButtonElement>("turn");
  b.disabled = selected < 0;
  b.textContent = selected < 0 ? "Turn piece (tap one first)" : `Turn piece ${selected + 1}`;
}

function render() {
  if (!run) return;
  const report = check(room, pieces, budget);
  scene?.show(pieces, report, selected);
  turnState();
  const failed = report.checks.filter((c) => !c.ok).length;
  $("total").textContent = `${money(report.total)} in total. ${failed ? `${failed} of ${report.checks.length} checks fail` : `All ${report.checks.length} checks pass`}`;
  $("checks").replaceChildren(...report.checks.map((c) => {
    const li = el("li", c.label, c.ok ? "" : "bad");
    li.append(el("small", c.detail));
    return li;
  }));
  slider.value = String(budget);
  $("budgetval").textContent = money(budget);
  $("pieces").replaceChildren(...pieces.map((p, i) => {
    const li = el("li");
    const b = el("button", `${itemOf(p).name}, ${itemOf(p).w} × ${itemOf(p).d} × ${itemOf(p).h} in, ${money(itemOf(p).price)}`, "link");
    b.setAttribute("aria-pressed", String(i === selected));
    b.onclick = () => { selected = i; render(); };
    li.append(b);
    return li;
  }));

  const all = results(run);
  $("tries").replaceChildren(...all.map((r, n) => {
    const b = el("button", `Try ${n + 1} ${r.ok ? "✓ passed" : "✕ failed"}`);
    b.setAttribute("aria-pressed", String(n === tryNo));
    b.onclick = () => showTry(n);
    return b;
  }));
  const mine = runs.filter((r) => r.room === room.id);
  const firstFail = all[0].checks.find((c) => !c.ok);
  $("runnote").textContent = all.length > 1
    ? (tryNo === 0 ? "This is the model's first answer." : tryNo === all.length - 1 ? `First try: ${firstFail!.detail} Press Try 1 to see it.` : `Changed from try ${tryNo} to try ${tryNo + 1}:`) +
      ` Recorded run ${run.n} of ${mine.length} for this room, shown because it needed the most tries.`
    : `Shown: recorded run ${run.n} of ${mine.length} for this room. It passed at the first try; the living room has failed tries.`;
  $("diff").replaceChildren(...(tryNo > 0 ? changes(run.tries[tryNo - 1], run.tries[tryNo]) : []).map((t) => el("li", t)));
}

for (const r of ROOMS) {
  const b = el("button", r.name);
  b.dataset.id = r.id;
  b.onclick = () => setRoom(r);
  $("rooms").append(b);
}

const counts = (mine: Run[]) => {
  const at = [0, 0, 0, 0];
  for (const r of mine) {
    const i = results(r).findIndex((x) => x.ok);
    at[i < 0 ? 3 : i]++;
  }
  return [mine.length, ...at];
};
for (const [name, mine] of [...ROOMS.map((r) => [r.name, runs.filter((x) => x.room === r.id)] as const), ["All", runs] as const]) {
  const tr = el("tr");
  tr.append(el("td", name), ...counts(mine).map((n) => el("td", String(n))));
  $("table").append(tr);
}

$("furnish").onclick = () => {
  furnish();
  if (window.innerWidth < 900) $("view").scrollIntoView({ behavior: "smooth" });
};
$("above").onclick = () => { $("above").textContent = scene?.toggleAbove() ? "Look at an angle" : "Look from above"; };
if (!scene) for (const id of ["above"]) Object.assign($<HTMLButtonElement>(id), { disabled: true, textContent: "3D view is off" });
$("turn").onclick = () => {
  pieces[selected] = { ...pieces[selected], rot: (pieces[selected].rot + 90) % 360 };
  render();
};
slider.oninput = () => { budget = Number(slider.value); render(); };
$("reset").onclick = () => { closeTour(); setRoom(ROOMS[0]); window.scrollTo({ top: 0 }); };

const living = ROOMS[0];
const firstTotal = () => check(living, shownRun(living).tries.at(-1)!).total;
const tour: { text: () => string; button: string; go?: () => void }[] = [
  { text: () => "1 of 4. A room's measurements, a budget and one wish go in. Press Next to furnish the living room.", button: "Next", go: () => setRoom(living) },
  { text: () => "2 of 4. The pieces stand in the room, green shows the walkway, and each check is listed with its result.", button: "Next", go: () => { setRoom(living); furnish(); $("view").scrollIntoView(); } },
  { text: () => "3 of 4. This is the model's first try. The piece that fails is marked red. Its later tries are under The model's tries.", button: "Next", go: () => { showTry(0); $("view").scrollIntoView(); } },
  { text: () => `4 of 4. The budget is now below the ${money(firstTotal())} total, so the dearest piece is marked. Drag pieces yourself; Reset starts over.`, button: "Close tour", go: () => { showTry(run!.tries.length - 1); budget = Math.floor((firstTotal() - 100) / 50) * 50; render(); $("view").scrollIntoView(); } },
];
let step = -1;
function showStep(n: number) {
  step = n;
  document.body.classList.add("touring");
  tour[n].go?.();
  $("tour").hidden = false;
  $("tourtext").textContent = tour[n].text();
  $("tournext").textContent = tour[n].button;
  $("tourclose").hidden = n === tour.length - 1;
}
function closeTour() {
  step = -1;
  $("tour").hidden = true;
  document.body.classList.remove("touring");
}
$("tourbtn").onclick = () => showStep(0);
$("tournext").onclick = () => (step === tour.length - 1 ? closeTour() : showStep(step + 1));
$("tourclose").onclick = closeTour;

setRoom(ROOMS[0]);
