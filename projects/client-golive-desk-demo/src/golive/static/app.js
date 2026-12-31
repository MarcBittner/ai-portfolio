const $ = (id) => document.getElementById(id);
let setup, fields;

function el(tag, props = {}, ...kids) {
  const n = Object.assign(document.createElement(tag), props);
  n.append(...kids);
  return n;
}

async function post(path, body, asText) {
  const r = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) {
    const e = await r.json().catch(() => ({}));
    throw new Error(typeof e.detail === "string" ? e.detail : (e.detail || []).map((d) => d.loc.slice(1).join(".") + ": " + d.msg).join("; ") || "Request failed");
  }
  return asText ? r.text() : r.json();
}

function drawFields() {
  $("fields").replaceChildren(...fields.map((f, i) => {
    const input = el("input", { id: "f" + i, value: f.labels.join(", ") });
    input.addEventListener("input", () => {
      f.labels = input.value.split(",").map((s) => s.trim()).filter(Boolean);
      stale();
    });
    return el("div", {}, el("label", { htmlFor: "f" + i, textContent: `${f.name} (${f.type}${f.required ? ", required" : ""})` }), input);
  }));
}

function stale() {
  $("gate").textContent = "";
  $("reasons").replaceChildren();
  $("results").replaceChildren();
  $("ownResult").replaceChildren();
  $("checkResult").replaceChildren();
  $("promptBox").hidden = $("bookText").hidden = $("save").hidden = true;
}

function card(row, text) {
  const cells = row.cells.map((c) => el("div", { className: "cell" },
    el("span", {}, el("b", { textContent: c.field + ": " }), c.value || "(none)"),
    el("span", { className: "tag " + c.verdict, textContent: c.verdict }),
    el("small", { textContent: (c.line ? `line ${c.line}: ${c.quote}` : c.quote ? `quote not found: ${c.quote}` : "no source line") + (c.expected !== null && c.verdict !== "correct" ? ` · checked by hand: ${c.expected || "(none)"}` : "") })));
  const box = el("div", { className: "doc" }, el("b", { textContent: row.title }), ...cells);
  if (text) box.append(el("details", {}, el("summary", { textContent: "Document" }), el("pre", { textContent: text })));
  return box;
}

const body = () => ({ fields, docs: setup.docs });
const ownDoc = () => ({ id: "own", title: "Your document", text: $("own").value });

async function guard(target, fn) {
  try { await fn(); } catch (e) { $(target).replaceChildren(el("p", { className: "hold", textContent: e.message })); }
}

const run = () => guard("gate", async () => {
  const r = await post("/api/run", body());
  $("gate").className = r.go ? "go" : "hold";
  $("gate").textContent = `${r.go ? "GO: ready to go live" : "HOLD: not ready"} · required fields right ${r.right} of ${r.total} (${r.percent}%)`;
  $("reasons").replaceChildren(...r.reasons.map((t) => el("li", { textContent: t })));
  $("results").replaceChildren(...r.rows.map((row, i) => card(row, setup.docs[i].text)));
});

function needText() {
  if (!$("own").value.trim()) throw new Error("Document text is empty: type or paste a document first.");
}

const readOwn = () => guard("ownResult", async () => {
  needText();
  const r = await post("/api/run", { fields, docs: [ownDoc()] });
  $("ownResult").replaceChildren(card(r.rows[0]));
});

const makePrompt = () => guard("ownResult", async () => {
  needText();
  const r = await post("/api/prompt", { fields, doc: ownDoc(), answer: "" });
  $("prompt").value = r.prompt;
  $("promptBox").hidden = false;
});

const check = () => guard("checkResult", async () => {
  needText();
  const r = await post("/api/check", { fields, doc: ownDoc(), answer: $("answer").value });
  const n = r.rows[0].cells.filter((c) => c.verdict === "unsupported").length;
  $("checkResult").replaceChildren(el("p", { className: n ? "hold" : "go", textContent: n ? `${n} value(s) rejected: no support in the document.` : "Every stated value is backed by a line of the document." }), card(r.rows[0]));
});

function sample() {
  $("answer").value = JSON.stringify({
    claim_number: { value: "CL-30001", quote: "Claim Ref: CL-30001" },
    policy_number: { value: "HO-12345", quote: "Policy No: HO-12345" },
    claimant: { value: "Alex Morgan", quote: "Insured: Alex Morgan" },
    loss_date: { value: "2026-05-02", quote: "Loss Date: May 2, 2026" },
    amount: { value: "6400.00", quote: "Estimate: $640" },
  }, null, 2);
}

const book = () => guard("bookText", async () => {
  $("bookText").hidden = false;
  $("bookText").textContent = await post("/api/runbook", body(), true);
  $("save").hidden = false;
});

function addLabels() {
  for (const f of fields) f.labels = [...new Set([...f.labels, ...(setup.fix_labels[f.name] || [])])];
  drawFields();
  stale();
}

function reset() {
  fields = structuredClone(setup.fields);
  drawFields();
  stale();
}

const TOUR = [
  ["s-run", "A new client. The setup knows only the labels from their web form. Run the check.", run],
  ["s-run", "HOLD. Other senders use other words, so values are missed. Open a document to see them.", null],
  ["s-fields", "Configure for this client: add the labels their senders use.", addLabels],
  ["s-run", "Run again on the same documents. The pending estimate stays empty because the letter gives no amount.", run],
  ["s-model", "Now a model's answer. This one turns $640 into 6400. Load it and check it.", () => { sample(); return check(); }],
  ["s-hand", "Write the page the client keeps.", book],
];
let step = 0;

function show() {
  const [id, text, action] = TOUR[step];
  document.querySelectorAll("section").forEach((s) => s.classList.toggle("lit", s.id === id));
  $("tour").hidden = false;
  $("tourText").textContent = `${step + 1}/${TOUR.length}. ${text}`;
  $("tourDo").hidden = !action;
  $("tourNext").textContent = step === TOUR.length - 1 ? "Finish" : "Next";
  $(id).scrollIntoView({ block: "start", behavior: "smooth" });
}

function end() {
  $("tour").hidden = true;
  document.querySelectorAll("section").forEach((s) => s.classList.remove("lit"));
}

$("tourStart").onclick = () => { reset(); step = 0; show(); };
$("tourDo").onclick = async () => { const [id, , action] = TOUR[step]; await action(); $(id).scrollIntoView({ block: "start" }); };
$("tourNext").onclick = () => { if (++step >= TOUR.length) end(); else show(); };
$("tourEnd").onclick = end;
$("run").onclick = run;
$("readOwn").onclick = readOwn;
$("makePrompt").onclick = makePrompt;
$("check").onclick = check;
$("sample").onclick = sample;
$("book").onclick = book;
$("addLabels").onclick = addLabels;
$("reset").onclick = reset;
$("own").addEventListener("input", () => { $("ownResult").replaceChildren(); $("checkResult").replaceChildren(); $("promptBox").hidden = true; });
$("copy").onclick = async () => {
  $("prompt").select();
  try { await navigator.clipboard.writeText($("prompt").value); $("copy").textContent = "Copied"; } catch { $("copy").textContent = "Selected: copy it"; }
};
$("save").onclick = () => {
  const a = el("a", { href: URL.createObjectURL(new Blob([$("bookText").textContent], { type: "text/markdown" })), download: "handoff.md" });
  a.click();
  URL.revokeObjectURL(a.href);
};

fetch("/api/setup").then((r) => r.json()).then((s) => { setup = s; reset(); });
