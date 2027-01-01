type Step = {
  step: string; attempt: number; given: string; left_out: string; output: string; ok: number; reason: string;
  input_tokens: number; output_tokens: number; cost_usd: number;
};
type Req = {
  number: number; message: string; done: boolean; misses: string[]; paid_cents: number; cost_usd: number;
  outcome: { decision: string; reply: string; failed: boolean } | null;
  expected: { decision: string; amount_cents: number }; steps: Step[]; failure_reason: string;
};
type Run = {
  run: number; context: string; criteria: string[]; status: string; stops: number; done: number; total: number;
  right: number; cost_usd: number; cost_per_request_usd: number; input_tokens: number; output_tokens: number;
  calls: number; failed_checks: number; payments: number; paid_cents: number; requests: Req[];
};
type State = { run: Run | null; history: (Run & { run: number })[] };
type Setup = { rules: string[]; cli_tokens: number; requests: { number: number; message: string }[] };

const SETTING: Record<string, string> = {
  needed: "Only what the step needs", everything: "Everything", no_rules: "Facts only, no written rules",
};
const STEP: Record<string, string> = {
  read: "read the request", find: "find the order", decide: "decide", draft: "draft the refund and the reply",
};
const DECISION: Record<string, string> = {
  refund: "refund", refuse: "refuse", ask: "ask which order", person: "a person decides",
};
const CRITERIA = ["amount", "limit", "reason"];
const CRITERION: Record<string, string> = { amount: "exact amount", limit: "limit kept", reason: "says why" };

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const context = $<HTMLSelectElement>("context");
const runButton = $<HTMLButtonElement>("run");
const box = (name: string) => $<HTMLInputElement>(`c-${name}`);

let state: State = { run: null, history: [] };
let cliTokens = 0;
let opened: number | null = null;
let timer: number | undefined;

const esc = (text: string) =>
  text.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]!);
const FIELD: Record<string, string> = {
  order_no: "order number written", items: "items named", problem: "problem", order_id: "order", lines: "order lines",
  decision: "decision", amount: "refund amount", reply: "reply",
};

// The model answers in JSON. Shown as one line for each field, in words.
function answer(raw: string): string {
  try {
    const value = JSON.parse(raw.match(/\{[\s\S]*\}/)![0]) as Record<string, unknown>;
    return Object.entries(value).map(([key, v]) => {
      const empty = v === null || (Array.isArray(v) && !v.length);
      const text = empty ? "none" : Array.isArray(v) ? v.join(", ") : String(v);
      return `${FIELD[key] ?? key}: ${key === "reply" ? text : text.replaceAll("_", " ")}`;
    }).join("\n");
  } catch {
    return raw.replace(/\bnull\b/g, "none");
  }
}
const dollars = (cents: number) => `$${(cents / 100).toFixed(2)}`;
const cost = (usd: number) => `$${usd.toFixed(4)}`;
const definition = (criteria: string[]) =>
  ["right decision", ...criteria.map((c) => CRITERION[c])].join(", ");

async function call(path: string, body?: unknown): Promise<void> {
  $("message").textContent = "";
  const init = path === "state" ? undefined : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body ?? {}),
  };
  try {
    const answer = await fetch(`/api/${path}`, init);
    const data = await answer.json();
    if (!answer.ok) {
      $("message").textContent = typeof data.detail === "string" ? data.detail : "The app refused that.";
      return;
    }
    state = data as State;
    render();
  } catch {
    $("message").textContent = "The app did not answer. Try again.";
  }
  window.clearTimeout(timer);
  if (state.run?.status === "running") timer = window.setTimeout(() => call("state"), 400);
}

function sideBySide(run: Run): string {
  // Prefer a second try that passed: it shows the whole round trip.
  const pairs = run.requests.flatMap((req) => req.steps.filter((s) => s.attempt === 2).map((second) =>
    ({ req, second, first: req.steps.find((s) => s.step === second.step && s.attempt === 1)! })));
  // Then the earliest step that can go wrong: a wrong order spoils all that follows.
  const rank = (p: (typeof pairs)[number]) => (p.second.ok ? 0 : 10) + Object.keys(STEP).indexOf(p.second.step);
  const found = pairs.sort((a, b) => rank(a) - rank(b))[0];
  if (!found) {
    if (run.status !== "finished") return "";
    const hint = run.context === "no_rules" ? "" :
      ` To see a check catch a mistake, choose <b>${SETTING.no_rules}</b> and run again.`;
    return `<h2>Checks</h2><p id="tries">No check failed in this run: every first try passed.${hint}</p>`;
  }
  const { req, first, second } = found;
  const card = (title: string, s: Step, extra: string) => `
    <div class="try ${s.ok ? "" : "failed"}">
      <h3>${title}: ${s.ok ? '<span class="ok">passed</span>' : '<span class="no">failed</span>'}</h3>
      ${extra}<pre>${esc(answer(s.output))}</pre>
      ${s.ok ? "" : `<p><b>Check:</b> ${esc(s.reason)}</p>`}
      <p class="muted">${s.output_tokens} tokens written, ${cost(s.cost_usd)}</p>
    </div>`;
  return `<h2>A check failed, and the reason went back</h2>
    <p>Request ${req.number}, step "${STEP[first.step]}": ${esc(req.message)}</p>
    <div class="tries" id="tries">${card("First try", first, "")}
    ${card("Second try", second, '<p class="muted">Given the same, plus the first answer and the reason.</p>')}</div>
    ${second.ok ? "" : "<p>Two tries is the most. This request goes to a person, with the reason.</p>"}`;
}

function detail(req: Req): string {
  const steps = req.steps.map((s) => `
    <div class="step">
      <b>${STEP[s.step]}${s.attempt === 2 ? ", second try" : ""}</b>
      <span class="${s.ok ? "ok" : "no"}">${s.ok ? "check passed" : "check failed"}</span>
      <div class="muted">Given: ${esc(s.given)}.<br>Left out: ${esc(s.left_out)}.</div>
      <pre>${esc(answer(s.output))}</pre>
      ${s.ok ? "" : `<div>${esc(s.reason)}</div>`}
      <div class="muted">${s.input_tokens} tokens read, ${s.output_tokens} written, ${cost(s.cost_usd)}</div>
    </div>`).join("");
  const expected = `${DECISION[req.expected.decision]}, ${dollars(req.expected.amount_cents)}`;
  return `<p><b>Message:</b> ${esc(req.message)}</p><p><b>Answer sheet:</b> ${expected}</p>${steps}`;
}

function rows(run: Run): string {
  return run.requests.map((r) => {
    const verdict = !r.done ? '<span class="muted">not done yet</span>'
      : r.misses.length ? `<span class="no">miss: ${esc(r.misses.join("; "))}</span>`
        : '<span class="ok">win</span>';
    const decided = r.outcome ? DECISION[r.outcome.decision] : "";
    const open = opened === r.number;
    return `<tr class="${r.misses.length ? "miss" : ""}">
      <td><button class="link open" data-open="${r.number}" aria-expanded="${open}">${open ? "Hide" : "Show"} ${r.number}</button></td>
      <td>${verdict}</td><td>${decided}</td><td class="num">${r.done ? dollars(r.paid_cents) : ""}</td>
      <td class="num">${cost(r.cost_usd)}</td></tr>
      ${open ? `<tr><td colspan="5">${detail(r)}</td></tr>` : ""}`;
  }).join("");
}

function render(): void {
  const run = state.run;
  const running = run?.status === "running";
  runButton.disabled = running;
  runButton.textContent = running ? "A run is going" : "Run the 12 requests";
  for (const el of [context, ...CRITERIA.map(box)]) el.disabled = running;
  const result = $("result");
  result.hidden = !run;
  if (!run) { result.innerHTML = ""; return; }

  const changed = !running && (run.context !== context.value ||
    CRITERIA.some((c) => run.criteria.includes(c) !== box(c).checked));
  const progress = run.status === "finished" ? "" : `
    <div class="bar"><i style="width:${(100 * run.done) / run.total}%"></i></div>
    <p>${running ? "Running" : "<b>Stopped.</b> The process was killed"}: ${run.done} of ${run.total} requests recorded,
      ${run.calls} model answers saved.
      ${running ? '<button id="stop">Stop the run in the middle</button>'
      : '<button id="resume">Resume</button>'}</p>`;
  const stopped = run.stops && run.status === "finished" ?
    `<p id="resumed">This run was stopped ${run.stops === 1 ? "once" : `${run.stops} times`} and resumed from the last
      saved step. ${run.payments} refunds are on record, one at most for each request.</p>` : "";
  const history = state.history.length < 2 ? "" : `<h2>Your finished runs</h2><div class="scroll"><table>
    <tr><th>Run</th><th>Each step got</th><th>A win meant</th><th>Score</th><th>Cost</th><th>Failed checks</th></tr>
    ${state.history.map((h) => `<tr><td>${h.run}</td><td>${SETTING[h.context]}</td><td>${definition(h.criteria)}</td>
      <td class="num">${h.right} of ${h.total}</td><td class="num">${cost(h.cost_usd)}</td>
      <td class="num">${h.failed_checks}</td></tr>`).join("")}</table></div>`;

  result.innerHTML = `
    ${changed ? '<p><b>You changed a setting.</b> These figures are from the last run: press Run again.</p>' : ""}
    ${progress}
    <div class="scores" id="scores">
      <div class="stat"><b>${run.right} of ${run.status === "finished" ? run.total : run.done}</b>
        <span>right under your definition: ${definition(run.criteria)}</span></div>
      <div class="stat"><b>${cost(run.cost_usd)}</b><span>cost of this run, ${run.calls} model calls</span></div>
      <div class="stat"><b>${cost(run.cost_per_request_usd)}</b><span>cost for each request</span></div>
      <div class="stat"><b>${run.failed_checks}</b><span>answers a check sent back</span></div>
    </div>
    ${stopped}
    ${sideBySide(run)}
    <h2>Every request</h2>
    <div class="scroll"><table><tr><th>Request</th><th>Result</th><th>Decision</th><th>Refunded</th><th>Cost</th></tr>
      ${rows(run)}</table></div>
    <p class="muted">Cost is what Claude Code reported for each recorded call, at list price, with prompt caching off.
      Tokens written include the model's thinking. This run read ${run.input_tokens.toLocaleString("en-US")} tokens and wrote
      ${run.output_tokens.toLocaleString("en-US")}. About ${cliTokens.toLocaleString("en-US")} of the tokens read in
      each call are added by the command line tool itself.</p>
    ${history}`;
}

const TOUR: [string, string][] = [
  ["controls", "Say what counts as a win, then press Run the 12 requests. While it runs you can stop it, then Resume."],
  ["result", "Read the score and the cost. Press Show beside a request to see what each step was given."],
  ["context", "Now choose Facts only, no written rules, and run again. Compare the score, the cost and the two tries."],
  ["reset", "That is all. Reset sample data brings back the first visit."],
];
let tourAt = -1;

function tour(at: number): void {
  document.querySelectorAll(".lit").forEach((el) => el.classList.remove("lit"));
  tourAt = at;
  $("tourbox").hidden = at < 0 || at >= TOUR.length;
  if ($("tourbox").hidden) return;
  const [target, text] = TOUR[at];
  $(target).classList.add("lit");
  $("tourtext").textContent = `${at + 1} of ${TOUR.length}. ${text}`;
  $("tournext").textContent = at === TOUR.length - 1 ? "Close" : "Next";
}

runButton.addEventListener("click", () => {
  opened = null;
  call("run", { context: context.value, criteria: CRITERIA.filter((c) => box(c).checked) });
});
$("reset").addEventListener("click", () => {
  opened = null;
  context.value = "needed";
  CRITERIA.forEach((c) => (box(c).checked = true));
  tour(-1);
  ($("inputs") as HTMLDetailsElement).open = false;
  call("reset");
});
$("tour").addEventListener("click", () => tour(0));
$("tournext").addEventListener("click", () => tour(tourAt + 1));
$("controls").addEventListener("change", render);
$("result").addEventListener("click", (event) => {
  const target = event.target as HTMLElement;
  if (target.id === "stop") call("stop");
  else if (target.id === "resume") call("resume");
  else if (target.dataset.open) {
    const number = Number(target.dataset.open);
    opened = opened === number ? null : number;
    render();
  }
});

async function start(): Promise<void> {
  const setup = (await (await fetch("/api/setup")).json()) as Setup;
  cliTokens = setup.cli_tokens;
  $("inputs-body").innerHTML = `<h2>The written rules</h2>
    ${setup.rules.map((r) => `<p>${esc(r)}</p>`).join("")}
    <h2>The requests</h2>${setup.requests.map((r) => `<p><b>${r.number}.</b> ${esc(r.message)}</p>`).join("")}`;
  await call("state");
  if (state.run) {
    context.value = state.run.context;
    CRITERIA.forEach((c) => (box(c).checked = state.run!.criteria.includes(c)));
    render();
  }
}
start();
