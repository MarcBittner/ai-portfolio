const $ = (id) => document.getElementById(id);
const el = (tag, cls, ...kids) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  e.append(...kids.filter((k) => k !== null && k !== undefined));
  return e;
};
const button = (text, onclick, cls) => { const b = el("button", cls, text); b.onclick = onclick; return b; };
const plural = (n, one, many = one + "s") => `${n} ${n === 1 ? one : many}`;

const KEY = "reuse-gate-2";
const OWN = { id: "own", title: "Your own workflow", text: "", next: {}, sheet: "client:\nterms: ask\n" };
const TERMS = { free: "Reuse allowed", ask: "Reuse with approval", never: "Reuse forbidden" };
let setup, now, work = {}, scanned = null, turn = 0, timer, filledFrom = null;

const fresh = (w) => ({ text: w.text, sheet: w.sheet, hints: [], keep: {}, approval: "", approved: null, look: null, values: { ...w.next }, past: [] });
const mine = () => work[now];
const all = () => [...setup.workflows, OWN];

function save() {
  try { sessionStorage.setItem(KEY, JSON.stringify({ now, work })); } catch { /* private mode: the page works, a reload starts over */ }
}

async function ask(path, body) {
  let r;
  try {
    r = await fetch(`/api/${path}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(40000) });
  } catch { throw new Error("The server did not answer. Try again in a moment."); }
  const got = await r.json().catch(() => ({ error: "The server gave no answer that could be read. Try again in a moment." }));
  if (!r.ok) throw Object.assign(new Error(got.error), { where: got.where });
  return got;
}

function fail(e) {
  $("error").textContent = e ? e.message : "";
  $("error").hidden = !e;
}

const base = () => ({ text: mine().text, sheet: mine().sheet, hints: mine().hints });

/* Python counts characters, JavaScript counts UTF-16 units; an emoji is one there and two here. */
function markup(text, findings) {
  const chars = [...text], out = [];
  let at = 0;
  for (const f of findings) {
    if (f.start < at) continue;
    const m = el("mark", f.sure || f.kind === "hint" ? f.kind : "unsure", chars.slice(f.start, f.end).join(""));
    out.push(chars.slice(at, f.start).join(""), m);
    at = f.end;
  }
  out.push(chars.slice(at).join("") + "\n");
  return out;
}

function size() {
  const t = $("text");
  t.style.height = "auto";
  t.style.height = `${t.scrollHeight}px`;
}

async function scan() {
  const id = ++turn, w = mine();
  if (w.text !== filledFrom) { $("filled").hidden = true; $("filled-says").textContent = ""; }
  if (!w.text.trim()) {
    scanned = null;
    fail();
    $("groups").replaceChildren();
    $("verdict").replaceChildren(el("div", "verdict hold", el("h3", "", "Nothing to check yet"),
      el("p", "", "Paste your text under The workflow. Then write in the engagement sheet what belongs to the client.")));
    if (w === work.own) $("sheetbox").open = true;
    values();
    return;
  }
  try {
    const got = await ask("scan", { ...base(), keep: w.keep, approval: w.approved === w.text ? w.approval : "", read: !!w.look && w.look.at === w.text });
    if (id !== turn) return;
    fail();
    scanned = got;
    $("marks").replaceChildren(...markup(w.text, got.findings));
    draw();
  } catch (e) {
    if (id !== turn) return;
    scanned = null;
    fail();
    if (e.where === "sheet") $("sheetbox").open = true;
    $("marks").replaceChildren();
    $("verdict").replaceChildren(el("div", "verdict hold", el("h3", "", "No verdict yet"), el("p", "", e.message)),
      e.where === "sheet" ? "" : button("Try again", scan));
    $("groups").replaceChildren();
  }
}

function change(text, cutting = false) {
  const w = mine();
  if (text === w.text) return;
  w.past = [...w.past, w.text].slice(-30);
  // These steps only take words out or widen them, so the second look still counts,
  // unless a step changed a phrase that was marked: then that mark would be lost without an answer.
  if (cutting) w.hints = w.hints.filter(([p]) => text.includes(p) || !w.text.includes(p));
  if (w.look && w.look.at === w.text && w.hints.every(([p]) => text.includes(p))) w.look.at = text;
  w.text = text;
  show();
}

function show() {
  $("text").value = mine().text;
  $("undo").disabled = !mine().past.length;
  $("marks").replaceChildren();
  size();
  save();
  scan();
}

const act = (path, body = {}) => async (event) => {
  const b = event.target, before = mine();
  b.disabled = true;
  try {
    const got = await ask(path, { ...base(), ...body });
    if (before === mine()) change(got.text);
  } catch (e) { fail(e); }
  b.disabled = false;
};

const TONE = { blocked: "stop", never: "stop", broken: "hold", look: "hold", ask: "hold", empty: "hold", ready: "go" };

function item(f) {
  const li = el("li", "", el("mark", f.sure || f.kind === "hint" ? f.kind : "unsure", f.text), " ", el("small", "", f.why));
  if (!f.sure) li.append(keepBox(f));
  return li;
}

function keepBox(f) {
  const input = el("input"), w = mine();
  input.placeholder = "Reason to keep it";
  input.setAttribute("aria-label", `Reason to keep ${f.text}`);
  input.value = w.keep[f.keep_key] || "";
  input.maxLength = 120;
  const box = el("div", "keep", input, button("Keep", () => {
    if (!input.value.trim()) return needs(box, input, "Write a reason first.");
    w.keep = { ...w.keep, [f.keep_key]: input.value.trim() }; save(); scan(); }));
  if (f.kind === "hint") box.append(button("Cut the sentence", () => cut(f)));
  else box.append(button("Replace", act("fix", { keys: [f.key] })));
  if (w.keep[f.keep_key]) box.append(el("small", "", "Kept."));
  return box;
}

/* Say beside the field what it still needs. */
function needs(box, input, says) {
  box.querySelector(".error")?.remove();
  box.append(el("p", "error", says));
  input.focus();
}

function cut(f) {
  const c = [...mine().text];
  let a = f.start, b = f.end;
  while (a > 0 && c[a - 1] !== "\n" && !(c[a - 1] === " " && /[.!?]/.test(c[a - 2] || ""))) a--;
  while (b < c.length && c[b] !== "\n" && !(/[.!?]/.test(c[b]) && /\s/.test(c[b + 1] || " "))) b++;
  if (/[.!?]/.test(c[b] || "")) b++;
  const line = (a === 0 || c[a - 1] === "\n") && (b >= c.length || c[b] === "\n");
  change(c.slice(0, a).join("") + c.slice(line || c[b] === " " ? b + 1 : b).join(""), true);
}

function group(title, action, ...body) {
  // Cleaning does not help when the contract forbids reuse, so no button offers it.
  return el("div", "group", el("div", "head", el("h3", "", title), scanned.verdict.code === "never" ? null : action), ...body);
}

function draw() {
  const r = scanned, w = mine(), v = r.verdict;
  $("verdict").replaceChildren(el("div", `verdict ${TONE[v.code]}`, el("h3", "", v.title), el("p", "", v.reason), el("p", "", `Next: ${v.next}`)));
  const by = (...kinds) => r.findings.filter((f) => kinds.includes(f.kind));
  const list = (fs) => el("ul", "", ...fs.map(item));
  const out = [], figures = by("name", "number", "derived"), sources = by("source"), profile = by("profile"), inputs = by("undeclared", "unused");

  if (figures.length) {
    out.push(group(plural(figures.length, "name or figure", "names and figures"),
      figures.some((f) => f.sure) ? button("Replace with inputs", act("fix"), "main") : null, list(figures)));
  }
  if (sources.length) {
    out.push(group("Copied from a restricted source", button("Replace the quote", act("fix", { keys: sources.map((f) => f.key) }), "main"), list(sources)));
  }
  if (profile.length) {
    const rows = r.clues.map((c) => el("tr", "", el("td", "", c.what), el("td", "", c.says), el("td", "", String(c.without))));
    out.push(group(`The description fits ${r.fits} of ${setup.market.length} companies`, button("Widen the description", act("widen"), "main"),
      el("p", "", r.names.length ? `It fits ${r.names.join(", ")}. ` : "", `Giving up the ${r.change.join(" and the ")} makes it fit ${r.after}.${r.clues.some((c) => c.what === "Number of sites") ? " A number of sites fits within 15%." : ""}`),
      el("div", "scroll", el("table", "", el("thead", "", el("tr", "", el("th", "", "Clue"), el("th", "", "The text says"), el("th", "", "Fits without this clue"))), el("tbody", "", ...rows))), companies()));
  } else if (r.fits) {
    out.push(group(`The description fits ${r.fits} of ${setup.market.length} companies`, null, el("p", "muted", `It fits ${r.names.join(", ")}${r.fits > r.names.length ? ` and ${r.fits - r.names.length} more` : ""}.`), companies()));
  }
  if (inputs.length) out.push(group("Inputs that do not match", button("Fix inputs", act("fix", { keys: inputs.map((f) => f.key) }), "main"), list(inputs)));
  if (v.code !== "never" && v.code !== "empty") out.push(lookGroup(by("hint"), v.code === "look"));
  if (r.terms === "ask") {
    const input = el("input");
    input.value = w.approval;
    input.placeholder = "Client partner, 3 March";
    input.setAttribute("aria-label", "Approved by and when");
    input.maxLength = 120;
    const old = w.approval && w.approved !== w.text ? el("p", "muted", "The text has changed since this approval. Record it again.") : null;
    const box = el("div", "keep", input, button("Record approval", () => {
      if (!/\p{L}/u.test(input.value) || !/\d/.test(input.value)) return needs(box, input, "Write who approved it and the date.");
      w.approval = input.value.trim(); w.approved = w.text; save(); scan();
    }, v.code === "ask" ? "main" : ""));
    out.push(group("Approval by the client partner", null, old, box));
  }
  $("groups").replaceChildren(...out);
  values();
}

function companies() {
  return el("details", "", el("summary", "", `See the ${setup.market.length} invented companies`), el("div", "scroll", el("table", "", el("tbody", "",
    ...setup.market.map((c) => el("tr", "", ...[c.name, c.sector, c.region, c.owner, String(c.size)].map((x) => el("td", "", x))))))));
}

function lookGroup(hints, isNext) {
  const w = mine(), l = w.look, body = [];
  if (l && l.at === w.text) {
    const who = l.source ? `Read by ${l.source}. Code checked that each phrase is in the text.` : `${l.reason} Read by a short list of rules instead.`;
    body.push(el("p", "muted", `${who} ${hints.length ? "" : "It found nothing more."}`));
  } else if (l) body.push(el("p", "muted", "The text has changed since the last look."));
  else body.push(el("p", "muted", "Some hints are on no list. A model reads the text after names, figures and quotes are taken out."));
  if (hints.length) body.push(el("ul", "", ...hints.map(item)));
  if (l) body.push(el("details", "", el("summary", "", "What was read"), el("pre", "filled", l.sent)));
  const b = button("Ask AI for a second look", async () => {
    b.disabled = true;
    b.textContent = "Reading";
    const read = w.text;
    try {
      const got = await ask("look", base());
      w.hints = got.phrases.map((p) => [p.text, p.why]);
      w.look = { source: got.source, reason: got.reason, sent: got.sent, at: read };
      save();
      if (w === mine()) scan();
    } catch (e) {
      fail(e);
      b.disabled = false;
      b.textContent = "Ask AI for a second look";
    }
  }, isNext ? "main" : "");
  return group("Second look", b, ...body);
}

function values() {
  const names = [...new Set([...mine().text.split(/^## Inputs[ \t]*$/m)[0].matchAll(/\{\{\s*([\w ]{1,60}?)\s*\}\}/g)].map((m) => m[1]))];
  if (names.join() === $("values").dataset.names && $("values").dataset.of === now) return;
  $("values").dataset.names = names.join();
  $("values").dataset.of = now;
  $("filled").hidden = true;
  $("filled-says").textContent = "";
  $("values").replaceChildren(...(names.length ? names.map((n) => {
    const input = el("input");
    input.value = mine().values[n] || "";
    input.maxLength = 300;
    input.oninput = () => { mine().values[n] = input.value; save(); };
    return el("label", "", n.replaceAll("_", " "), input);
  }) : [el("p", "muted", "The workflow has no inputs yet. Another team could only copy it as it is.")]));
}

async function fillIn() {
  const w = mine(), text = w.text;
  if (!text.trim()) { $("filled-says").className = "error"; $("filled-says").textContent = "There is no workflow to fill in yet."; return; }
  try {
    const got = await ask("fill", { ...base(), values: w.values });
    if (w !== mine() || text !== w.text) return;
    filledFrom = text;
    const pointed = got.few !== null ? `The description still fits only ${plural(got.few, "company", "companies")}.` : "";
    const says = [got.leaks.length ? `Still from the first client: ${[...new Set(got.leaks)].join(", ")}.` : pointed ? "" : "No clear match with the first client's sheet is in it.", pointed,
      got.missing.length ? `Still to fill in: ${got.missing.map((m) => m.replaceAll("_", " ")).join(", ")}.` : "Every input has a value."];
    $("filled-says").textContent = says.filter(Boolean).join(" ");
    $("filled-says").className = got.leaks.length || pointed ? "error" : "";
    $("filled").textContent = got.text;
    $("filled").hidden = false;
  } catch (e) { $("filled-says").className = "error"; $("filled-says").textContent = e.message; }
}

function open(id) {
  now = id;
  work[id] ||= fresh(all().find((w) => w.id === id));
  scanned = null;
  for (const b of $("pick").children) b.setAttribute("aria-pressed", b.dataset.id === id);
  $("sheet").value = mine().sheet;
  show();
}

async function start() {
  try {
    const r = await fetch("/api/setup");
    if (!r.ok) throw new Error();
    setup = await r.json();
  } catch {
    $("verdict").replaceChildren(el("p", "muted", "The server is waking up. Trying again."));
    setTimeout(start, 2000);
    return;
  }
  $("pick").replaceChildren(...all().map((w) => {
    const b = button("", () => open(w.id));
    b.dataset.id = w.id;
    b.append(el("b", "", w.title), el("small", "", ...(w.saves ? [`${w.rebuilt} teams`, el("span", "more", " built it this year"), `, ${w.hours} hours each: ${w.saves} hours. ${TERMS[w.terms]}.`] : ["Paste a workflow and an engagement sheet."])));
    return b;
  }));
  $("text").oninput = () => {
    const w = mine();
    if (!timer) w.past = [...w.past, w.text].slice(-30);
    w.text = $("text").value;
    $("undo").disabled = false;
    $("marks").replaceChildren();
    size();
    clearTimeout(timer);
    timer = setTimeout(() => { timer = 0; save(); scan(); }, 350);
  };
  $("sheet").oninput = () => { mine().sheet = $("sheet").value; clearTimeout(timer); timer = setTimeout(() => { timer = 0; save(); scan(); }, 350); };
  $("undo").onclick = () => { const w = mine(); if (w.past.length) { w.text = w.past.pop(); show(); } };
  $("copy").onclick = async () => {
    try { await navigator.clipboard.writeText(mine().text); $("copy").textContent = "Copied"; } catch { $("text").focus(); $("text").select(); $("copy").textContent = "Selected, now copy"; }
    setTimeout(() => { $("copy").textContent = "Copy workflow"; }, 1800);
  };
  $("fill").onclick = fillIn;
  $("reset").onclick = () => { work = work.own ? { own: work.own } : {}; $("values").dataset.of = ""; open(setup.workflows[0].id); };
  addEventListener("resize", size);
  let first = setup.workflows[0].id;
  try {
    const kept = JSON.parse(sessionStorage.getItem(KEY) || "null");
    if (kept && all().some((w) => w.id === kept.now) && Object.values(kept.work).every((w) => typeof w.text === "string" && Array.isArray(w.past))) {
      work = kept.work;
      first = kept.now;
    }
  } catch { /* start from the sample */ }
  open(first);
}
start();
