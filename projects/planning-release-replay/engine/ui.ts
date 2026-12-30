import { attribute, generate, parseCase, replay, type Outcome, type Runner, type Suite } from "./harness.js";
import type { Case, Data, Rule } from "./reference.js";

const CUSTOMERS: Record<string, string> = { foods: "Packaged foods group", parts: "Parts maker", drinks: "Drinks bottler" };
const RULES: Record<Rule, string> = { revenue: "Consolidated revenue and cost", balance: "Balance sheet", allocation: "Shared cost allocation", plan: "Driver plan (units × price)" };
const CHANGES: Record<string, [string, string]> = {
  mapping: ["Faster account mapping join", "drops the filter on the current mapping version"],
  elimination: ["Simpler intercompany elimination", "lets cross-currency intercompany through"],
  rate: ["Shared rate lookup", "translates the balance sheet at the average rate"],
  rounding: ["Set-based allocation", "rounds each share by itself"],
  price: ["Indexed price join", "no longer carries a price forward"],
};

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;

function el(tag: string, text = "", cls = ""): HTMLElement {
  const node = document.createElement(tag);
  node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

const money = (cents: number | null) => (cents === null ? "missing" : (cents / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));

const runner: Runner = async (changes, cases) => {
  const res = await fetch("/api/run", { method: "POST", body: JSON.stringify({ changes, cases }) });
  const body = await res.json();
  if (!res.ok) throw new Error(body.error);
  return body;
};

let data: Data;
let own: Case[] = [];
let turn = 0;

const ticked = () => Object.keys(CHANGES).filter((k) => $<HTMLInputElement>("change-" + k).checked);

function failure(o: Outcome, sql: string): HTMLElement {
  const box = el("details", "", "failure");
  box.append(el("summary", `${CUSTOMERS[o.case.customer]} · ${RULES[o.case.rule]} · ${o.case.month}`));
  for (const d of o.differences) {
    const off = d.expected === null || d.got === null ? "" : ` (${d.got > d.expected ? "+" : ""}${money(d.got - d.expected)})`;
    box.append(el("p", `${d.line}: expected ${money(d.expected)}, release says ${money(d.got)}${off}`));
  }
  box.append(el("pre", sql));
  return box;
}

async function runSuite(): Promise<void> {
  const mine = ++turn;
  const out = $("result");
  const suite = document.querySelector<HTMLInputElement>('input[name="suite"]:checked')!.value as Suite;
  const changes = ticked();
  const cases = [...generate(data, suite), ...own];
  out.replaceChildren(el("p", "Running…"));
  try {
    const { outcomes, sql } = await replay(data, runner, changes, cases);
    const bad = outcomes.filter((o) => o.differences.length);
    const causes = await attribute(data, runner, changes, bad.map((o) => o.case));
    if (mine !== turn) return;
    const verdict = el("div", "", "verdict " + (bad.length ? "hold" : "ship"));
    verdict.append(el("strong", bad.length ? "HOLD the release" : "No difference found"));
    verdict.append(el("span", `${cases.length - bad.length} of ${cases.length} cases match to the cent`));
    out.replaceChildren(verdict);
    const missed = changes.filter((c) => !causes[c]);
    if (changes.length) {
      const list = el("ul", "", "causes");
      for (const c of changes) list.append(el("li", causes[c] ? `Caught: ${CHANGES[c]![0]} (${causes[c]} ${causes[c] === 1 ? "case" : "cases"})` : `Not caught: ${CHANGES[c]![0]}`, causes[c] ? "caught" : "missed"));
      out.append(el("h3", `${changes.length - missed.length} of ${changes.length} changes caught`), list);
      if (missed.length) out.append(el("p", "No case in this suite exercises what was missed. A green run says nothing about it.", "note"));
    }
    if (bad.length) out.append(el("h3", "Failing cases (open one for the SQL)"), ...bad.map((o) => failure(o, sql[o.case.rule])));
  } catch (e) {
    if (mine === turn) out.replaceChildren(el("p", "The run did not finish: " + (e as Error).message + ". Press Run again.", "error"));
  }
}

function showOwn(): void {
  $("own").replaceChildren(...own.map((c) => el("li", `${CUSTOMERS[c.customer]} · ${RULES[c.rule]} · ${c.month}`)));
}

function addCase(): void {
  const parsed = parseCase(data, $<HTMLTextAreaElement>("case").value);
  const note = $("case-note");
  if (typeof parsed === "string") {
    note.textContent = "Rejected: " + parsed;
    note.className = "error";
  } else if (own.length >= 20) {
    note.textContent = "Rejected: 20 added cases is the limit here";
    note.className = "error";
  } else {
    own.push(parsed);
    note.textContent = "Added. Its expected figures are computed here, not taken from you.";
    note.className = "note";
    showOwn();
  }
}

const TOUR: [string, string, () => void][] = [
  ["run", "A release is about to ship with five SQL changes. A quick smoke test, revenue for one month per customer, runs first. Press Run and see what it misses.", () => setSuite("smoke")],
  ["run", "Now the generated suite: every customer, rule and month. Press Run again.", () => setSuite("full")],
  ["changes", "Pull a change out of the release by unticking it, then run again. With all five out, every case matches.", () => {}],
  ["case", "A case proposed by a person or an assistant is checked for shape first. It names what to test, never the answer. Press Add case.", () => {}],
];
let step = 0;

function setSuite(v: Suite): void {
  document.querySelector<HTMLInputElement>(`input[value="${v}"]`)!.checked = true;
}

function showStep(): void {
  const [target, text, prepare] = TOUR[step]!;
  prepare();
  $("tour-text").textContent = `Step ${step + 1} of ${TOUR.length}. ${text}`;
  $("tour-next").textContent = step === TOUR.length - 1 ? "Finish" : "Next step";
  document.querySelectorAll(".lit").forEach((n) => n.classList.remove("lit"));
  $(target).classList.add("lit");
}

function endTour(): void {
  $("tour").hidden = true;
  document.querySelectorAll(".lit").forEach((n) => n.classList.remove("lit"));
}

async function start(): Promise<void> {
  data = await (await fetch("/api/data")).json();
  for (const [key, [name, effect]] of Object.entries(CHANGES)) {
    const label = el("label", "", "change");
    const box = document.createElement("input");
    box.type = "checkbox";
    box.id = "change-" + key;
    box.checked = true;
    const words = el("span");
    words.append(el("b", name), el("small", "Hidden fault: " + effect));
    label.append(box, words);
    $("change-list").append(label);
  }
  $<HTMLTextAreaElement>("case").value = '{"customer": "drinks", "rule": "plan", "month": "2026-09"}';
  $("run").onclick = () => void runSuite();
  $("add").onclick = addCase;
  $("clear").onclick = () => { own = []; $("case-note").textContent = ""; showOwn(); };
  $("tour-start").onclick = () => { step = 0; $("tour").hidden = false; showStep(); };
  $("tour-end").onclick = endTour;
  $("tour-next").onclick = () => { if (step === TOUR.length - 1) return endTour(); step++; showStep(); $(TOUR[step]![0]).scrollIntoView({ block: "center" }); };
  $<HTMLButtonElement>("run").disabled = false;
  $<HTMLButtonElement>("add").disabled = false;
}

void start().catch(() => $("result").replaceChildren(el("p", "The page could not load its data. Reload to try again.", "error")));
