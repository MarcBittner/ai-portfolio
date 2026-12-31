const $ = id => document.getElementById(id);
let prs = [], policy = "", agent = {}, state = null, baseDiffs = {};

const el = (tag, text, cls) => {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
};

function drawDiff(box, rows, hits) {
  box.replaceChildren(...rows.map(r => {
    if (r.kind === "skip") return el("span", "    ⋯", "skip");
    const no = r.kind === "del" ? r.old : r.new;
    const mark = r.kind === "add" ? "+" : r.kind === "del" ? "-" : " ";
    const hit = hits.some(h => h.removed ? r.kind === "del" && r.old === h.line : r.kind !== "del" && r.new === h.line);
    return el("span", String(no).padStart(3) + " " + mark + " " + r.text, r.kind + (hit ? " hit" : ""));
  }));
}

async function call(path, body) {
  const res = await fetch(path, body && { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) throw new Error("the server answered " + res.status);
  return res.json();
}

const meta = () => prs.find(p => p.id === $("pr").value);

async function check(fixed, approved) {
  const buttons = [$("go"), $("apply"), $("yes")];
  buttons.forEach(b => b.disabled = true);
  $("go").textContent = "Checking…";
  try {
    state = await call("/api/check", { pr: $("pr").value, fixed, approved });
    draw();
  } catch (e) {
    $("result").hidden = false;
    verdict("blocked", "The check did not run", e.message + ". Nothing was decided; press the button again.");
    $("apply").disabled = false;
  }
  $("go").disabled = false;
  $("go").textContent = "Check this change";
}

function verdict(cls, head, detail) {
  $("verdict").className = cls;
  $("verdict").replaceChildren(head, el("span", detail));
}

function draw() {
  const s = state, n = s.findings.length, m = meta();
  $("result").hidden = false;
  if (s.merge_open) verdict("open", "Merge open", "The rule checks pass and you, as the reviewer, said yes. This page changes no real cloud.");
  else if (s.checks_pass) verdict("wait", "Checks pass: waiting for a person", (s.fixed ? "With the fix, opa found no broken rule." : "opa found no broken rule.") + " Nothing merges until a person says yes.");
  else verdict("blocked", "Merge blocked", n + (n === 1 ? " line breaks a rule." : " lines break a rule."));

  $("findings").replaceChildren(...s.findings.map(f => {
    const box = el("div", undefined, "finding");
    const where = f.removed ? "Removed line " + f.line + " of main.tf" : "Line " + f.line + " of main.tf";
    const why = el("p", f.why + " ");
    const a = el("a", "Source");
    a.href = f.source;
    a.rel = "noopener";
    why.append(a);
    box.append(el("h2", f.title), el("p", where, "small"), el("code", f.text), why);
    return box;
  }));

  $("fixbox").hidden = s.checks_pass;
  if (!s.checks_pass) {
    $("fixnote").textContent = m.fix_note;
    drawDiff($("fixdiff"), s.fix_diff, []);
    $("apply").disabled = false;
  }
  $("yes").disabled = !s.checks_pass || s.approved;
  $("yeswhy").textContent = s.approved ? "You said yes. Press Start over to try another change."
    : s.checks_pass ? "Only a person can say yes. The AI agent cannot."
    : "Cannot be pressed: the rule checks fail, and a yes does not override them.";

  $("comment").textContent = s.comment;
  $("agentmeta").textContent = "Recorded answer of the model " + agent.model + ", made once on " + agent.made +
    " from the change " + (s.fixed ? "as first proposed, before the fix" : "as proposed") +
    ". It is not running now. It can comment; it cannot merge or approve.";

  $("changetitle").textContent = s.fixed ? "The change, with the fix applied" : "The proposed change";
  drawDiff($("diff"), s.diff, s.findings);
}

function preview() {
  state = null;
  $("result").hidden = true;
  $("asks").textContent = meta().label;
  $("changetitle").textContent = "The proposed change";
  const id = $("pr").value;
  call("/api/check", { pr: id }).then(r => {
    if (!state && id === $("pr").value) drawDiff($("diff"), r.diff, []);
  }).catch(e => { $("diff").textContent = "Could not load the change: " + e.message; });
}

const steps = [
  ["pr", "1 of 4. Pick a proposed change. Each is a small edit to a made-up company's cloud."],
  ["go", "2 of 4. Press Check this change. The real opa program reads the plan and names any line that breaks a rule."],
  ["change", "3 of 4. The lines of the change are here. If it is blocked, apply the fix and the checks run again."],
  ["go", "4 of 4. When the checks pass, a person still has to say yes. The AI agent can only comment."],
];
let step = -1;
function tour(i) {
  document.querySelectorAll(".lit").forEach(n => n.classList.remove("lit"));
  step = i;
  $("tip").hidden = i < 0 || i >= steps.length;
  if ($("tip").hidden) return window.scrollTo(0, 0);
  const [id, text] = steps[i];
  $("tiptext").textContent = text;
  $("tipnext").textContent = i === steps.length - 1 ? "Done" : "Next";
  $("tipclose").hidden = i === steps.length - 1;
  $(id).classList.add("lit");
  $(id).scrollIntoView({ block: "center" });
}

$("go").onclick = async () => { await check(false, false); $("verdict").scrollIntoView({ behavior: "smooth" }); };
$("apply").onclick = async () => { await check(true, false); $("verdict").scrollIntoView({ behavior: "smooth" }); };
$("yes").onclick = async () => { await check(state.fixed, true); $("verdict").scrollIntoView({ behavior: "smooth" }); };
$("reset").onclick = () => { $("pr").selectedIndex = 0; preview(); tour(-1); window.scrollTo(0, 0); };
$("pr").onchange = preview;
$("tour").onclick = () => tour(0);
$("tipnext").onclick = () => tour(step + 1);
$("tipclose").onclick = () => tour(-1);

call("/api/start").then(d => {
  prs = d.prs;
  agent = d.agent;
  $("policy").textContent = d.policy;
  $("pr").replaceChildren(...prs.map(p => {
    const o = el("option", p.short);
    o.value = p.id;
    return o;
  }));
  $("go").disabled = false;
  preview();
}).catch(e => { $("diff").textContent = "Could not load the page data: " + e.message + ". Reload the page."; });
