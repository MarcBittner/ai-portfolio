const $ = (id) => document.getElementById(id);
let data, state, checked, seq = 0;

function el(tag, props = {}, ...kids) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids);
  return node;
}

function fresh() {
  state = { removed: new Set(), attached: new Set(data.attached) };
  checked = false;
  $("reset").hidden = true;
}

function box(on, text, onChange, name) {
  const input = el("input", { type: "checkbox", checked: on, name });
  input.addEventListener("change", () => onChange(input.checked));
  return el("label", {}, input, el("span", {}, ...text));
}

function toggle(set, id, add, name) {
  add ? set.add(id) : set.delete(id);
  $("reset").hidden = false;
  draw(name);
}

function ruleBlock(key, open) {
  if (!key) return el("p", { className: "small", textContent: "Touches no rule among the six checked here. Nothing has to be attached." });
  const r = data.rules[key];
  const d = el("details", { open }, el("summary", { textContent: `${r.cite}: ${r.title}. Read the rule's words` }));
  d.dataset.rule = key;
  for (const q of r.quotes) d.append(el("blockquote", { textContent: q }));
  d.append(el("p", { className: "small" },
    el("a", { href: r.link, target: "_blank", rel: "noopener", textContent: `${r.cite} at eCFR` }), `, read ${data.readOn}.`));
  if (r.method) d.append(el("p", { className: "small" },
    el("a", { href: r.method[1], target: "_blank", rel: "noopener", textContent: r.method[0] })));
  if (r.also) d.append(el("p", { className: "small", textContent: r.also }));
  return d;
}

async function draw(focus) {
  const mine = ++seq;
  const res = await fetch("/api/check", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ removed: [...state.removed], attached: [...state.attached] }),
  }).catch(() => null);
  if (mine !== seq) return;
  const v = $("verdict");
  if (!res || !res.ok) {
    v.hidden = false; v.className = ""; v.textContent = "The check did not answer. Press the button again.";
    return;
  }
  const got = await res.json();
  const open = new Set([...document.querySelectorAll("details[open]")].map((d) => d.closest("li").id));
  v.hidden = !checked;
  v.className = got.verdict;
  v.replaceChildren(el("strong", { textContent: { ship: "SHIP", stop: "STOP", empty: "NOTHING TO SHIP" }[got.verdict] }), got.why);
  $("hint").textContent = checked ? "Untick a box, or tick the missing one, and the answer changes." : "Press Check this update for the answer. Untick a box to see the answer change.";
  $("changes").replaceChildren(...got.changes.map((c) => {
    const inside = c.state !== "removed";
    const li = el("li", { id: `c-${c.id}`, className: `change ${checked ? c.state : ""}` });
    li.append(el("p", { className: "what", textContent: `${c.n}. ${c.text}` }));
    if (checked) li.append(el("span", { className: "tag", textContent: {
      ok: "MAY SHIP", hold: "HOLDS THE UPDATE", none: "NO RULE TOUCHED", removed: "TAKEN OUT OF THE UPDATE" }[c.state] }));
    li.append(box(inside, ["In this update"], (on) => toggle(state.removed, c.id, !on, `in-${c.id}`), `in-${c.id}`));
    if (inside && checked) {
      for (const p of c.proofs) {
        li.append(box(p.attached, [el("span", { className: "kind", textContent: `${p.kind}: ` }), p.text,
          el("b", { textContent: p.attached ? " (attached)" : " (missing)" })],
          (on) => toggle(state.attached, p.id, on, p.id), p.id));
      }
      li.append(ruleBlock(c.rule, open.has(`c-${c.id}`)));
    }
    return li;
  }));
  if (focus) document.getElementsByName(focus)[0]?.focus({ preventScroll: true });
}

async function run() {
  checked = true;
  $("reset").hidden = false;
  await draw();
  $("verdict").scrollIntoView({ block: "nearest" });
}

const STEPS = [
  ["go", "One made-up update, eight changes. This button asks of each: which rule does it touch, and is what the rule needs there?"],
  ["verdict", "The answer is STOP: the new way of signing controlled-drug prescriptions has no audit yet."],
  ["c-signin", "Open the rule to read its own words. Then tick the missing audit, or untick “In this update”, and watch the answer."],
  ["c-colour", "A change that touches no rule says so. Which change touches which rule is our reading, not legal advice."],
];
let step = -1;

async function showStep(n) {
  document.querySelector(".lit")?.classList.remove("lit");
  if (n >= STEPS.length || n < 0) { step = -1; $("tour").hidden = true; return; }
  step = n;
  if (n > 0 && !checked) await run();
  const [id, text] = STEPS[n];
  $("tour").hidden = false;
  $("tourText").textContent = `${n + 1} of ${STEPS.length}. ${text}`;
  $("tourNext").textContent = n === STEPS.length - 1 ? "Finish" : "Next";
  $(id).classList.add("lit");
  $(id).scrollIntoView({ block: "start" });
}

$("go").addEventListener("click", run);
$("tourBtn").addEventListener("click", () => showStep(0));
$("tourNext").addEventListener("click", () => showStep(step + 1));
$("tourSkip").addEventListener("click", () => showStep(-1));
$("reset").addEventListener("click", () => { showStep(-1); fresh(); $("changes").replaceChildren(); draw(); window.scrollTo(0, 0); });

fetch("/api/release").then((r) => r.json()).then((d) => {
  data = d;
  $("asOf").textContent = `Rule texts read at eCFR on ${d.readOn}, as in force from ${d.textAsOf}.`;
  fresh();
  draw();
});
