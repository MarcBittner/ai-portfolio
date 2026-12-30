import { prompt, reportFor, scripted, seeded, type Fault, type Model } from "./agent.js";
import { evaluate } from "./evaluate.js";
import { runFinding, type Outcome } from "./orchestrator.js";
import { ENDPOINTS, type Endpoint } from "./target.js";

const $ = <T extends HTMLElement = HTMLElement>(id: string): T => document.getElementById(id) as T;
const input = (id: string) => $<HTMLInputElement>(id);
const select = (id: string) => $<HTMLSelectElement>(id);

function el(tag: string, text = "", cls = ""): HTMLElement {
  const node = document.createElement(tag);
  node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function table(head: string[], rows: string[][]): HTMLElement {
  const t = el("table");
  [head, ...rows].forEach((cells, i) => {
    const tr = el("tr");
    cells.forEach((c) => tr.append(el(i ? "td" : "th", c)));
    t.append(tr);
  });
  return t;
}

const chosen = (): Endpoint => ENDPOINTS.find((e) => e.id === select("endpoint").value)!;

function choose(): void {
  const e = chosen();
  $("about").textContent = `GET ${e.path}?${e.param}=…  ${e.about}`;
  $<HTMLTextAreaElement>("mine").value = reportFor(e);
  input("fixed").checked = false;
  input("fixed").disabled = e.flaw === null;
}

let liveNote = "";

function liveModel(e: Endpoint): Model {
  return {
    name: "live model",
    async complete(_prompt, _attempt, signal) {
      const res = await fetch("api/propose", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ endpoint: e.id }), signal });
      const data = (await res.json()) as { text?: string; model?: string; error?: string };
      if (!res.ok || !data.text) throw new Error(data.error ?? `the model service answered ${res.status}`);
      liveNote = data.model ?? "";
      return data.text;
    },
  };
}

function show(out: Outcome, note: string): void {
  const good = out.verdict === "proven";
  const head = { proven: "Proven: file it", "not proven": "Not proven: rejected", blocked: "Blocked: never sent", unusable: "Unusable reply: nothing filed" }[out.verdict];
  const list = el("ol", "", "steps");
  for (const s of out.steps) {
    const li = el("li");
    li.append(el("strong", `${s.ok ? "✓" : "✗"} ${s.title}`, s.ok ? "yes" : "no"), el("pre", s.detail));
    list.append(li);
  }
  $("result").replaceChildren(el("p", head, `verdict ${good ? "yes" : "no"}`));
  if (note) $("result").append(el("p", note, "muted"));
  if (out.convincing && !good) $("result").append(el("p", "A reader of the first answer would have accepted this one.", "no"));
  $("result").append(list);
}

async function run(): Promise<void> {
  const e = chosen();
  const source = select("source").value;
  const button = $<HTMLButtonElement>("run");
  const fixed = new Set(input("fixed").checked ? [e.id] : []);
  const random = seeded(Date.now());
  button.disabled = true;
  $("result").replaceChildren(el("p", "Running…", "muted"));
  liveNote = "";
  let model: Model = scripted(e, [select("fault").value as Fault]);
  let note = "";
  if (source === "mine") {
    const text = $<HTMLTextAreaElement>("mine").value;
    model = { name: "you", complete: () => Promise.resolve(text) };
  } else if (source === "live") model = liveModel(e);
  let out = await runFinding(model, prompt(e), { fixed, random, attempts: source === "mine" ? 1 : 3, timeoutMs: source === "live" ? 25000 : 1200 });
  if (source === "live") {
    if (out.verdict === "unusable") {
      const tried = out.steps;
      out = await runFinding(scripted(e, []), prompt(e), { fixed, random });
      out.steps.unshift(...tried);
      note = "The live model gave nothing usable, so the scripted agent took over.";
    } else note = liveNote ? `Written by ${liveNote}.` : "";
  }
  show(out, note);
  button.disabled = false;
}

const percent = (v: number | null): string => (v === null ? "none" : `${Math.round(v * 100)}%`);

function sliders(): void {
  for (const id of ["runs", "garbled", "slow", "attempts"])
    $(`${id}-v`).textContent = input(id).value + (id === "garbled" || id === "slow" ? "%" : "");
}

async function experiment(): Promise<void> {
  const button = $<HTMLButtonElement>("experiment");
  button.disabled = true;
  $("scores").replaceChildren(el("p", "Running…", "muted"));
  const r = await evaluate({ runs: Number(input("runs").value), garbled: Number(input("garbled").value) / 100, slow: Number(input("slow").value) / 100, attempts: Number(input("attempts").value), seed: 7 });
  $("scores").replaceChildren(
    el("h2", "Three ways to accept a finding"),
    table(["Policy", "False alarms", "Missed", "Right"],
      r.scores.map((s) => [s.name, String(s.wrong), String(s.missed), s.precisionRange ? `${percent(s.precision)} (${percent(s.precisionRange[0])} to ${percent(s.precisionRange[1])})` : "none"])),
    el("p", `"Right" is the share of accepted findings that are real. ${r.runs} runs. ${r.retried} needed another try and then answered; ${r.unusable} never gave a usable report. The range is a 95 % interval.`),
    el("h2", "Accepted, by endpoint"),
    table(["Endpoint", "Runs", "All", "Looks", "Proof"],
      r.perEndpoint.map((p) => [`${p.id} (${p.real ? "weak" : "safe"})`, String(p.runs), String(p.all), String(p.convincing), String(p.proof)])),
  );
  button.disabled = false;
}

function routes(): void {
  const reveal = input("reveal").checked;
  $("routes").replaceChildren(table(reveal ? ["Path", "What it does", "Weakness"] : ["Path", "What it does"],
    ENDPOINTS.map((e) => [`${e.path}?${e.param}=`, e.about, ...(reveal ? [e.flaw ?? "none"] : [])])));
}

function tab(name: string): void {
  for (const id of ["one", "many", "shop"]) $(id).hidden = id !== name;
  document.querySelectorAll<HTMLButtonElement>("nav button").forEach((b) => b.classList.toggle("on", b.dataset["tab"] === name));
}

const pick = (id: string, fixed = false): void => {
  tab("one");
  select("endpoint").value = id;
  select("source").value = "scripted";
  select("fault").value = "none";
  $("mine-label").hidden = true;
  $("fault-label").hidden = false;
  choose();
  input("fixed").checked = fixed;
};

const TOUR: { text: string; lit: string; act: () => void | Promise<void> }[] = [
  { text: "1 of 5. The agent claims it can read another shopper's order. The gate replays the request with a fresh secret planted in that order. The secret comes back, so it is proven.", lit: "result", act: async () => { pick("orders"); await run(); } },
  { text: "2 of 5. Now it claims the same about an invoice and the answer shows another name. It is a public sample: no planted secret, so it is rejected.", lit: "result", act: async () => { pick("invoices"); await run(); } },
  { text: "3 of 5. Models fail. Here the first reply is cut off: the shape check says why and the agent is asked again.", lit: "result", act: async () => { pick("search"); select("fault").value = "garbled"; await run(); } },
  { text: "4 of 5. The same proof doubles as a retest. The endpoint is now fixed, so the claim no longer replays.", lit: "result", act: async () => { pick("search", true); await run(); } },
  { text: "5 of 5. The experiment judges the same replies three ways and counts false alarms. Then try your own report on the first tab.", lit: "scores", act: async () => { tab("many"); await experiment(); } },
];
let step = 0;

async function tour(at: number): Promise<void> {
  document.querySelectorAll(".lit").forEach((n) => n.classList.remove("lit"));
  const s = TOUR[at];
  $("tour").hidden = !s;
  if (!s) return;
  step = at;
  $("tour-text").textContent = s.text;
  $("tour-next").textContent = at === TOUR.length - 1 ? "Finish" : "Next";
  await s.act();
  $(s.lit).classList.add("lit");
  $(s.lit).scrollIntoView({ block: "start" });
}

for (const e of ENDPOINTS) select("endpoint").append(new Option(`${e.path}?${e.param}=`, e.id));
select("endpoint").onchange = choose;
select("source").onchange = () => {
  $("mine-label").hidden = select("source").value !== "mine";
  $("fault-label").hidden = select("source").value !== "scripted";
};
$("run").onclick = () => void run();
$("experiment").onclick = () => void experiment();
for (const id of ["runs", "garbled", "slow", "attempts"]) input(id).oninput = sliders;
input("reveal").onchange = routes;
document.querySelectorAll<HTMLButtonElement>("nav button").forEach((b) => (b.onclick = () => tab(b.dataset["tab"]!)));
$("tour-start").onclick = () => void tour(0);
$("tour-next").onclick = () => void tour(step + 1);
$("tour-end").onclick = () => void tour(TOUR.length);
choose();
sliders();
routes();
