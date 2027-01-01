import de from "./markets/de.json";
import us from "./markets/us.json";
import tokens from "./tokens.json";
import { jsonLd } from "./jsonld";
import { still } from "./page";
import { keepSpot, scenePosition, scrollFor, shapeOf, spoken, turn } from "./story";
import type { Stage } from "./scene/stage";

type Market = Record<string, string>;
const MARKETS: Record<string, Market> = { us, de };
const root = document.documentElement;
const $ = <T extends Element = HTMLElement>(s: string) => document.querySelector(s) as unknown as T;
const $$ = <T extends Element = HTMLElement>(s: string) => [...document.querySelectorAll(s)] as unknown as T[];

const calm = matchMedia("(prefers-reduced-motion: reduce)");
const state = {
  market: location.pathname.startsWith("/de") ? "de" : "us",
  motion: !calm.matches,
  screen: "" as "" | "desktop" | "phone",
  angle: 0,
  bag: false,
};
let stage: Stage | undefined;
let noWebgl = false;

const view = $("#view");
const slider = $<HTMLInputElement>("#angle");
const m = () => MARKETS[state.market]!;
const tops = () => $$(".scene").map((s) => Math.round((s as HTMLElement).getBoundingClientRect().top + scrollY));
const position = () => scenePosition(scrollY, tops(), state.motion);

function update() {
  const s = position();
  stage?.show(s, state.angle);
  if (!stage) showSideStill();
}

function setStill(scene: string, name: string) {
  const pic = $(`[data-still="${scene}"]`);
  for (const source of pic.querySelectorAll("source")) source.srcset = still(name, source.dataset.shape as "tall" | "mid", m());
  pic.querySelector("img")!.src = still(name, "wide", m());
}

// Without WebGL the turn buttons step through pictures of the four sides.
function showSideStill() {
  if (!noWebgl) return;
  const suffix = state.angle ? `-${state.angle}` : "";
  setStill("whole", `whole${suffix}`);
}

function setAngle(angle: number) {
  state.angle = angle;
  slider.value = String(angle);
  const words = spoken(angle, m());
  slider.setAttribute("aria-valuetext", words);
  $("#said").textContent = words;
  update();
}

let spin = 0;
function stopSpin() {
  if (spin) stage?.moving(false);
  cancelAnimationFrame(spin);
  spin = 0;
}

async function turnAround() {
  $("#turn").hidden = true;
  $("#controls").hidden = false;
  slider.focus({ preventScroll: true });
  if (!stage && !noWebgl) await load3d();
  if (noWebgl || !state.motion) return setAngle(180);
  const began = performance.now();
  stage?.moving(true);
  $("#said").textContent = "";
  const frame = (now: number) => {
    const t = Math.min(1, (now - began) / tokens.motion.turn);
    const a = 360 * t * t * (3 - 2 * t);
    if (t < 1) {
      state.angle = a;
      slider.value = String(Math.round(a / 15) * 15 % 360);
      update();
      spin = requestAnimationFrame(frame);
    } else {
      spin = 0;
      stage?.moving(false);
      setAngle(0);
    }
  };
  spin = requestAnimationFrame(frame);
}

function renderBag() {
  const bag = $("#bag");
  bag.replaceChildren();
  $("#add").textContent = m()[state.bag ? "bag.added" : "bag.add"]!;
  if (!state.bag) return;
  const note = document.createElement("p");
  note.textContent = m()["bag.note"]!;
  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "quiet";
  remove.textContent = m()["bag.remove"]!;
  remove.onclick = () => {
    state.bag = false;
    renderBag();
    $("#add").focus({ preventScroll: true });
  };
  bag.append(note, remove);
}

/** Runs a change that moves the layout and puts the reader back at the same spot of the story. */
function inPlace(change: () => void) {
  const spot = keepSpot(scrollY, tops());
  change();
  scrollTo({ top: scrollFor(spot, tops()), behavior: "instant" });
  layout();
}

function setMarket(code: string) {
  inPlace(() => {
    state.market = code;
    const t = m();
    root.lang = t.lang!;
    document.title = t.title!;
    $('meta[name="description"]').setAttribute("content", t.description!);
    $("#ld").textContent = JSON.stringify(jsonLd(t));
    for (const el of $$("[data-k]")) el.textContent = t[(el as HTMLElement).dataset.k!]!;
    for (const el of $$("[data-alt]")) el.setAttribute("alt", t[(el as HTMLElement).dataset.alt!]!);
    for (const [i, s] of $$(".scene").entries()) if (i) s.setAttribute("aria-label", t[`${s.id}.title`]!);
    setStill("home", "home");
    for (const a of $$("[data-market]")) a.toggleAttribute("aria-current", false);
    $(`[data-market="${code}"]`).setAttribute("aria-current", "true");
    $("#why").textContent = "";
    setAngle(state.angle);
    renderBag();
    showLoaded();
    history.replaceState(null, "", `/${t.path}`);
    stage?.market(code);
  });
}

const narrow = () => innerWidth < 760;
const screenNow = () => (narrow() ? "phone" : state.screen || "desktop");

function layout() {
  root.classList.toggle("phone", !narrow() && state.screen === "phone");
  const tall = view.clientWidth < view.clientHeight;
  root.dataset.layout = tall ? "tall" : "wide";
  // Stills are picked by window orientation; the phone column needs the tall one in a wide window.
  const shape = shapeOf(view.clientWidth / view.clientHeight);
  for (const s of $$<HTMLSourceElement>(".still source")) s.media = s.dataset.shape === shape ? "all" : "not all";
  for (const b of $$<HTMLButtonElement>("[data-screen]")) {
    b.disabled = false;
    b.setAttribute("aria-pressed", String(b.dataset.screen === screenNow()));
    if (b.dataset.screen === "desktop" && narrow()) {
      b.setAttribute("aria-disabled", "true");
      b.title = m()["bar.narrow"]!;
    } else {
      b.removeAttribute("aria-disabled");
      b.removeAttribute("title");
    }
  }
  stage?.resize();
  update();
}

function setMotion(on: boolean) {
  stopSpin();
  state.motion = on;
  $("#motion").setAttribute("aria-pressed", String(!on));
  setAngle(Math.round(state.angle / 15) * 15 % 360);
}

function reset() {
  stopSpin();
  state.bag = false;
  state.screen = "";
  setMotion(!calm.matches);
  $("#turn").hidden = false;
  $("#controls").hidden = true;
  setAngle(0);
  setMarket("us");
  scrollTo({ top: 0, behavior: "instant" });
  layout();
}

let firstPaint = 0;
function showLoaded() {
  if (!firstPaint) return;
  const s = new Intl.NumberFormat(m().lang, { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(firstPaint / 1000);
  $("#loaded").textContent = m()["end.loaded"]!.replace("{s}", s);
}

function watchLoad() {
  const note = (entries: PerformanceEntryList) => {
    for (const e of entries) {
      if (e.entryType === "paint" && e.name !== "first-contentful-paint") continue;
      firstPaint = Math.max(firstPaint, e.startTime);
    }
    showLoaded();
  };
  const types = PerformanceObserver.supportedEntryTypes;
  const type = types.includes("largest-contentful-paint") ? "largest-contentful-paint" : "paint";
  new PerformanceObserver((list) => note(list.getEntries())).observe({ type, buffered: true });
}

function drag() {
  const main = $("main");
  let from: { x: number; angle: number; id: number } | undefined;
  main.addEventListener("pointerdown", (e) => {
    const target = e.target as Element;
    if (!stage || position() >= 0.5 || e.button !== 0 || target.closest("button, input, label, .copy > *")) return;
    stopSpin();
    from = { x: e.clientX, angle: state.angle, id: e.pointerId };
    main.setPointerCapture(e.pointerId);
    e.preventDefault();
  });
  main.addEventListener("pointermove", (e) => {
    if (!from || e.pointerId !== from.id) return;
    setAngle(turn(Math.round((from.angle + (e.clientX - from.x) * 0.6) / 3) * 3, 0));
  });
  const end = () => (from = undefined);
  main.addEventListener("pointerup", end);
  main.addEventListener("pointercancel", end);
}

let loading: Promise<void> | undefined;
const load3d = () => (loading ??= build3d());

async function build3d() {
  try {
    const { createStage } = await import("./scene/stage");
    stage = await createStage({
      canvas: $<HTMLCanvasElement>("#canvas"),
      leaders: $<SVGSVGElement>("#leaders"),
      labels: $("#labels"),
      market: state.market,
      names: (key) => m()[key]!,
    });
    stage.show(position(), state.angle);
    root.classList.add("live");
    stage.resize();
    root.dataset.ready = "3d";
    $<HTMLCanvasElement>("#canvas").addEventListener("webglcontextlost", () => fallBack());
  } catch (err) {
    console.warn(err);
    fallBack();
  }
}

function fallBack() {
  stage = undefined;
  noWebgl = true;
  root.classList.remove("live");
  root.dataset.ready = "stills";
  update();
}

for (const a of $$<HTMLAnchorElement>("[data-market]")) {
  a.addEventListener("click", (e) => {
    e.preventDefault();
    setMarket(a.dataset.market!);
  });
}
for (const b of $$<HTMLButtonElement>("[data-screen]")) {
  b.addEventListener("click", () => {
    if (b.getAttribute("aria-disabled")) {
      $("#why").textContent = m()["bar.narrow"]!;
      return;
    }
    inPlace(() => {
      state.screen = b.dataset.screen as "desktop" | "phone";
      root.classList.toggle("phone", state.screen === "phone");
    });
  });
}
for (const id of ["#motion", "#reset", "#turn", "#add"]) $<HTMLButtonElement>(id).disabled = false;
$("#motion").addEventListener("click", () => setMotion(!state.motion));
$("#reset").addEventListener("click", reset);
$("#turn").addEventListener("click", turnAround);
const step = () => (noWebgl ? 90 : 45);
const press = (dir: number) => () => {
  stopSpin();
  const by = step();
  setAngle(turn(Math.round(state.angle / by) * by, dir * by));
};
$("#left").addEventListener("click", press(-1));
$("#right").addEventListener("click", press(1));
slider.addEventListener("input", () => {
  stopSpin();
  setAngle(noWebgl ? turn(Math.round(Number(slider.value) / 90) * 90, 0) : Number(slider.value));
});
$("#add").addEventListener("click", () => {
  state.bag = true;
  renderBag();
});
addEventListener("scroll", () => {
  if (spin && position() > 0.5) {
    stopSpin();
    setAngle(0);
  }
  update();
}, { passive: true });
addEventListener("resize", layout);
calm.addEventListener("change", () => setMotion(!calm.matches));
new ResizeObserver(() => stage?.resize()).observe(view);

drag();
watchLoad();
setMotion(state.motion);
layout();
const later = () => ("requestIdleCallback" in window ? requestIdleCallback(() => load3d(), { timeout: 800 }) : setTimeout(load3d, 200));
if (document.readyState === "complete") later();
else addEventListener("load", later, { once: true });
