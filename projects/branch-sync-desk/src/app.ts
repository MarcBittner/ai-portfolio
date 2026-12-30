import { repo } from "./repo.js";
import { plan, script, type Pick, type Resolutions } from "./plan.js";

const start = () => ({ prs: new Set([47, 52]), targets: new Set(["release/2.x", "release/1.x"]) });
let { prs, targets } = start();
let resolutions: Resolutions = {};

const $ = (id: string) => document.getElementById(id)!;

function el(tag: string, text = "", cls = ""): HTMLElement {
  const e = document.createElement(tag);
  e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

function check(box: HTMLElement, label: string, on: boolean, toggle: (on: boolean) => void) {
  const wrap = el("label", "", "choice");
  const input = el("input") as HTMLInputElement;
  input.type = "checkbox";
  input.checked = on;
  input.onchange = () => {
    toggle(input.checked);
    render();
  };
  wrap.append(input, el("span", label));
  box.append(wrap);
}

const words = { clean: "Merges and builds", present: "Already there", conflict: "Conflict", broken: "Merges, but will not build", resolved: "Settled by you" };

function card(p: Pick): HTMLElement {
  const c = el("div", "", `pick ${p.state}`);
  c.append(el("h3", `#${p.change.pr} ${p.change.title}`), el("p", words[p.state], "state"));
  for (const m of p.missing) c.append(el("p", m));
  if (p.needs.length) {
    const b = el("button", `Add #${p.needs.join(" and #")} and plan again`);
    b.onclick = () => {
      for (const n of p.needs) prs.add(n);
      render();
    };
    c.append(b);
  }
  for (const [path, text] of Object.entries(p.conflicted)) {
    const key = `${p.target}|${p.change.pr}|${path}`;
    c.append(el("p", `${path}: edit, remove the marker lines, then settle`));
    const area = el("textarea") as HTMLTextAreaElement;
    area.value = resolutions[key] ?? text;
    area.rows = Math.min(14, text.split("\n").length + 1);
    area.spellcheck = false;
    area.setAttribute("aria-label", `${path} on ${p.target}`);
    const b = el("button", "Settle this file");
    const error = el("p", "", "error");
    b.onclick = () => {
      if (/^(<<<<<<<|=======|>>>>>>>)/m.test(area.value)) {
        error.textContent = `${path}: marker lines are still in the file`;
        return;
      }
      resolutions[key] = area.value;
      render();
    };
    c.append(area, b, error);
  }
  for (const note of p.review) c.append(el("p", note, "review"));
  return c;
}

function render() {
  const source = $("changes");
  source.replaceChildren();
  for (const ch of repo.changes)
    check(source, `#${ch.pr} ${ch.title} (${ch.branch})`, prs.has(ch.pr), (on) => (on ? prs.add(ch.pr) : prs.delete(ch.pr)));
  const to = $("targets");
  to.replaceChildren();
  for (const name of Object.keys(repo.branches))
    check(to, name, targets.has(name), (on) => (on ? targets.add(name) : targets.delete(name)));

  const branches = plan(repo, [...prs], Object.keys(repo.branches).filter((b) => targets.has(b)), resolutions);
  const picks = branches.flatMap((b) => b.picks);
  const stopped = picks.filter((p) => p.state === "conflict" || p.state === "broken").length;
  $("summary").textContent = !picks.length
    ? "Nothing to port: choose a change and a different branch."
    : `${picks.length} ports planned, ${stopped} stopped.`;
  const results = $("results");
  results.replaceChildren();
  for (const b of branches) {
    const box = el("section", "", "branch");
    box.append(el("h2", b.target));
    if (!b.picks.length) box.append(el("p", "No chosen change comes from another branch."));
    for (const p of b.picks) box.append(card(p));
    if (b.picks.length) box.append(el("h3", "Script"), el("pre", script(b)));
    results.append(box);
  }
}

const tour: [string, string][] = [
  ["pickers", "Choose merged changes and the branches that should get them. A fix made on an old release can go forward to main too."],
  ["results", "Each change is merged three ways into each branch, in order. Red means stop. Amber means the text merges but an import has nothing behind it."],
  ["results", "Press “Add #… and plan again” to pull in the earlier change it depends on. Where nothing helps, edit the file and settle it."],
  ["results", "Workflow changes are held for a person. The script under each branch stops before anything unsafe."],
];
let step = -1;

function show(n: number) {
  document.querySelector(".lit")?.classList.remove("lit");
  step = n;
  const open = n >= 0 && n < tour.length;
  $("tour").hidden = !open;
  if (!open) return;
  const target = $(tour[n][0]);
  target.classList.add("lit");
  target.scrollIntoView({ block: "start", behavior: "smooth" });
  $("tour-text").textContent = `${n + 1} of ${tour.length}. ${tour[n][1]}`;
  $("next").textContent = n === tour.length - 1 ? "Done" : "Next";
}

$("start-tour").onclick = () => show(0);
$("next").onclick = () => show(step + 1);
$("close").onclick = () => show(-1);
$("reset").onclick = () => {
  ({ prs, targets } = start());
  resolutions = {};
  show(-1);
  render();
};
render();
