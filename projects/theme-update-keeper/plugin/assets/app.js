const KEY = "theme-update-keeper-1";
const API = "/wp-json/keeper/v1/";
const $ = (id) => document.getElementById(id);
const PLACE = { css: "Child stylesheet", functions: "Child functions.php", pluggable: "Child functions.php", rehook: "Unhook, hook ours", hook: "Hook", override: "Own copy of the file", copy: "Copied file" };

let choices = load();
let wantBuild = localStorage.getItem(KEY + "-built") === "yes";
let plan = null;
let sites = null;
let child = null;
let busy = false;
const own = { file: "", shipped: "", live: "", new: "", choices: {}, result: null };
const openRows = new Set();

function load() {
  try {
    const c = JSON.parse(localStorage.getItem(KEY));
    if (c && typeof c === "object" && !Array.isArray(c)) return c;
  } catch { /* unreadable storage is the same as none */ }
  return {};
}
function save() {
  try {
    localStorage.setItem(KEY, JSON.stringify(choices));
    localStorage.setItem(KEY + "-built", child ? "yes" : "no");
  } catch { /* private mode: works until reload */ }
}
function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (v === true) el.setAttribute(k, "");
    else if (v !== false && v != null) el.setAttribute(k, v);
  }
  el.append(...kids.flat().filter((k) => k != null && k !== false));
  return el;
}
const sleep = (ms) => new Promise((r) => { setTimeout(r, ms); });

async function call(path, body) {
  for (let turn = 0; ; turn++) {
    let res;
    try {
      res = await fetch(API + path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
    } catch {
      throw Object.assign(new Error("The server did not answer. Your choices are safe in this browser."), { retry: true });
    }
    const type = res.headers.get("content-type") || "";
    if (type.includes("zip") && res.ok) return res.blob();
    if (!type.includes("json")) throw Object.assign(new Error("The server is starting. Your choices are safe in this browser."), { retry: true });
    const out = await res.json();
    if (res.ok) return out;
    // Checks run one at a time. Wait for the other visitor's instead of bothering this one.
    if (out.code === "keeper_busy" && turn < 6) { await sleep(1200 + 600 * turn); continue; }
    throw Object.assign(new Error(out.message || "That did not work."), { code: out.code, retry: out.code === "keeper_busy" || out.code === "keeper_site" });
  }
}
function problem(e, again) {
  const box = $("problem");
  box.hidden = !e;
  if (!e) return;
  box.replaceChildren(...[h("p", {}, e.message), again && h("button", { onclick: again }, "Try again")].filter(Boolean));
  box.scrollIntoView({ block: "nearest" });
}
async function work(job, again) {
  if (busy) return;
  busy = true;
  draw();
  try { await job(); problem(null); } catch (e) { problem(e, e.retry && again); } finally { busy = false; draw(); }
}

/* ---------- this shop ---------- */
const chosen = (e) => choices[e.id] ?? e.chosen;
const openEdits = () => plan.edits.filter((e) => chosen(e) == null);

function start() {
  return work(async () => {
    plan ||= await call("plan");
    const known = new Map(plan.edits.map((e) => [e.id, e.options.map((o) => o.id)]));
    choices = Object.fromEntries(Object.entries(choices).filter(([k, v]) => known.get(k)?.includes(v)));
    draw();
    if (wantBuild && !openEdits().length) await buildNow(); else sites ||= (await call("check", {})).sites;
  }, start);
}
async function buildNow() {
  const out = await call("check", { build: true, choices });
  sites = out.sites;
  child = out;
  save();
}
const build = () => work(async () => { await buildNow(); }, build).then(() => { if (child) $("tabs").scrollIntoView({ behavior: "smooth" }); });
function choose(id, option) {
  const next = plan.edits.filter((e) => chosen(e) == null && e.id !== id)[0];
  choices[id] = option;
  child = null;
  save();
  openRows.delete(id);
  if (next) openRows.add(next.id);
  problem(null);
  draw();
  if (next) goTo(next.id); else $("build")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
}
function goTo(id) {
  const row = document.querySelector(`[data-id="${CSS.escape(id)}"]`);
  row?.scrollIntoView({ behavior: "smooth", block: "start" });
  row?.querySelector("summary").focus({ preventScroll: true });
}
function revisit(id) {
  openRows.add(id);
  draw();
  goTo(id);
}
function toOpen() {
  const e = openEdits()[0];
  if (!e) return;
  revisit(e.id);
}
async function download() {
  try {
    const url = URL.createObjectURL(await call("package", { choices }));
    h("a", { href: url, download: "harbor-child.zip" }).click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  } catch (e) { problem(e, e.retry && download); }
}

const there = (ok) => h("span", { class: `tag ${ok ? "ok" : "bad"}` }, ok ? "There" : "Lost");
const hole = (open) => h("span", { class: `tag ${open ? "bad" : "ok"}` }, open ? "Open" : "Closed");
const wait = () => h("span", { class: "tag none" }, busy ? "Checking…" : "Not checked");
const nameOf = (e) => plan.names[e.id] || e.title;
const cell = (label, what) => h("span", {}, h("span", { class: "lab" }, label), what);

function verdict() {
  const n = plan.edits.length, open = openEdits().length;
  const lost = sites ? plan.edits.filter((e) => !sites.update.edits[e.id]).length : null;
  let cls = "", title, text, act;
  if (child) {
    const c = child.sites.child;
    const dropped = plan.edits.filter((e) => ["drop", "theirs"].includes(child.chosen[e.id]));
    const kept = plan.edits.filter((e) => c.edits[e.id]).length;
    const missing = plan.edits.filter((e) => !c.edits[e.id] && !dropped.includes(e));
    cls = c.hole || missing.length ? "warn" : "ready";
    title = c.hole ? `The security hole is still open. ${kept} of ${n} edits are on the shop` : missing.length ? "Some edits did not arrive" : `Ready to update: ${kept} of ${n} edits are on the shop with Harbor 2.0`;
    text = [c.hole ? "“Keep our lines” put the old search box back, with its hole. Choose “Combine both changes” for the search form." : "The security hole in the search box is closed.",
      dropped.length ? ` You dropped ${dropped.length}.` : "", missing.length ? ` Not found: ${missing.map((e) => nameOf(e)).join(", ")}.` : "",
      ` Checked on the running shop at ${c.at} UTC.`].join("");
    act = [c.hole && h("button", { class: "main", onclick: () => revisit("searchform.php#0") }, "Change the search box decision"), h("button", { class: c.hole ? "" : "main", onclick: download }, "Download the child theme"), h("button", { onclick: build }, "Check the shop again")];
  } else {
    title = sites ? `Theme update Harbor 2.0 is waiting. Installed as it is, it deletes ${lost} of ${n} edits` : "Theme update Harbor 2.0 is waiting";
    text = sites ? (sites.today.hole ? "Staying on 1.4 is not safe: its search box prints what a visitor types as code (cross-site scripting). Version 2.0 fixes that." : "The search box of today's shop is closed.") : "Asking the shop what visitors see today and after a plain update…";
    act = open ? [h("button", { class: "main", onclick: toOpen }, open === 1 ? "Go to the last open decision" : `Go to the ${open} open decisions`), h("p", { class: "small soft" }, "The other edits already have a safe place.")]
      : [h("button", { class: "main", onclick: build }, "Build the child theme and check the shop")];
  }
  return h("section", { class: `verdict ${cls}`, "aria-live": "polite" }, h("div", { class: "say" }, h("h2", {}, title), h("p", {}, text)), h("div", { class: "act" }, act));
}

function editRow(e) {
  const pick = chosen(e);
  const place = pick == null ? h("span", { class: "tag ask" }, "Your decision")
    : pick === "drop" ? h("span", { class: "tag none" }, e.place === "already" ? "Already in 2.0" : "Dropped")
      : pick === "theirs" ? h("span", { class: "tag none" }, "Author's lines") : h("span", { class: "tag" }, placeName(e, pick));
  const gone = pick === "drop" || pick === "theirs";
  const after = child ? (child.sites.child.edits[e.id] ? there(true) : gone ? h("span", { class: "tag none" }, "Dropped") : there(false)) : h("span", { class: "tag none" }, busy && pick != null ? "Checking…" : "Not built");
  return detailsRow(e, [cell("Today", sites ? there(sites.today.edits[e.id]) : wait()), cell("After a plain update", sites ? there(sites.update.edits[e.id]) : wait()), cell("New place", place), cell("With the child theme", after)],
    pick, (id) => choose(e.id, id), plan.looks_for[e.id], plan.names[e.id]);
}
function placeName(e, pick) {
  if (pick === "hook") return `Hook ${e.hook}`;
  if (pick.startsWith("to:")) return `Child stylesheet, ${pick.slice(3)}`;
  if (pick === "both") return "Own copy, combined";
  if (pick === "mine") return "Own copy, our lines";
  return PLACE[pick] || pick;
}
function detailsRow(e, cells, pick, onpick, looks, name) {
  const tall = e.options.some((o) => o.preview);
  const el = h("details", { class: "edit", "data-id": e.id, open: openRows.has(e.id) },
    h("summary", {}, h("span", { class: "name" }, name || e.title, h("span", { class: "soft small" }, [name && e.title, e.line ? `${e.file}, line ${e.line}` : e.file].filter(Boolean).join(" · "))), cells),
    h("div", { class: "body" },
      h("p", {}, e.note),
      h("div", { class: "two" }, e.before && h("div", {}, h("span", { class: "small soft" }, "As shipped"), h("pre", { class: "del" }, e.before)), e.after && h("div", {}, h("span", { class: "small soft" }, "As edited"), h("pre", { class: "add" }, e.after)),
        e.theirs && h("div", {}, h("span", { class: "small soft" }, "In the new version"), h("pre", {}, e.theirs))),
      looks && h("p", { class: "small soft" }, `The check looks for ${looks}.`),
      e.place !== "already" && h("div", { class: `opts ${tall ? "tall" : ""}` }, e.options.map((o, i) => {
        const b = h("button", { "aria-pressed": pick === o.id ? "true" : "false", class: pick == null && i === 0 && o.id !== "drop" ? "main" : "", onclick: () => onpick(o.id) }, o.label);
        return tall ? h("div", {}, b, o.preview != null && h("pre", { style: "margin-top:8px" }, o.preview)) : o.why ? h("div", {}, b, h("p", { class: "small soft", style: "margin:4px 0 0" }, o.why)) : b;
      }))));
  el.addEventListener("toggle", () => { if (el.open) openRows.add(e.id); else openRows.delete(e.id); });
  return el;
}
function shopFrame(title, sub, src, empty, first) {
  return h("div", { class: `shop ${first ? "first" : ""}` }, h("h3", {}, title, h("span", { class: "soft small" }, sub)),
    src ? h("iframe", { src, title, sandbox: "" }) : h("p", { class: "empty" }, empty));
}
let frames = null;
function shopFrames() {
  // Rebuilt only when the child theme changes, so that a click elsewhere does not reload three pages.
  const id = child?.id || "";
  const key = id || openEdits().length > 0;
  if (frames !== key) {
    frames = key;
    $("shops").replaceChildren(
      shopFrame("Today", "Harbor 1.4 with edits in the theme", "/?keeper_site=today"),
      shopFrame("After a plain update", "Harbor 2.0, edits gone", "/?keeper_site=update"),
      shopFrame("With the child theme", "Harbor 2.0 and the edits you kept", id && `/?keeper_site=child-${id}`, openEdits().length ? "Decide the open edits, then build the child theme to see the shop here." : "Build the child theme to see the shop here.", Boolean(id)));
  }
}
function fileList(files) {
  return Object.entries(files).map(([f, t]) => h("details", { class: "file" }, h("summary", {}, `${f}, ${t.trimEnd().split("\n").length} lines`), h("pre", {}, t)));
}
function viewShop() {
  if (!plan) return [h("p", { class: "wait" }, "Reading the theme…")];
  const open = openEdits().length;
  return [
    h("h2", {}, `${plan.edits.length} edits found in the live theme`),
    h("p", { class: "soft" }, "Found by comparing the live theme with Harbor 1.4 as its author shipped it. Press an edit to see why it goes where it goes, or to choose another place."),
    h("div", { class: "edits" },
      h("div", { class: "cols", "aria-hidden": "true" }, ["Edit", "Today", "After a plain update", "New place", "With the child theme"].map((x) => h("span", {}, x))),
      plan.edits.map(editRow),
      h("div", { class: "edit" }, h("details", { class: "edit" }, h("summary", {}, h("span", { class: "name" }, "Search box prints typed text as code", h("span", { class: "soft small" }, "searchform.php, fixed by the author in 2.0")),
        cell("Today", sites ? hole(sites.today.hole) : wait()), cell("After a plain update", sites ? hole(sites.update.hole) : wait()), cell("New place", h("span", { class: "tag none" }, "Follows the search form")), cell("With the child theme", child ? hole(child.sites.child.hole) : h("span", { class: "tag none" }, busy ? "Checking…" : "Not built"))),
      h("div", { class: "body" }, h("p", {}, "The check searches the shop for this harmless text and looks whether it comes back as an element:"), h("pre", {}, plan.probe), h("p", { style: "margin-top:10px" }, "Copying the edited file into a child theme is the usual shortcut. It would carry this hole along."))))),
    !open && !child && h("div", { id: "build", style: "margin-top:14px" }, h("button", { class: "main", onclick: build }, "Build the child theme and check the shop")),
    child && h("h2", {}, "The child theme"),
    child && h("p", { class: "soft" }, "Each PHP file was read by PHP's own parser before it was installed."),
    child && fileList(child.files),
  ];
}

/* ---------- own file ---------- */
const EXAMPLES = {
  "Shopify section": { file: "sections/product-card.liquid",
    shipped: "<div class=\"card\">\n  <h3>{{ product.title }}</h3>\n  <p class=\"price\">{{ product.price | money }}</p>\n  {% if product.available %}\n    <button type=\"submit\">Add to cart</button>\n  {% endif %}\n</div>\n{% schema %}\n{ \"name\": \"Product card\", \"settings\": [] }\n{% endschema %}\n",
    live: "<div class=\"card\">\n  <h3>{{ product.title }}</h3>\n  <p class=\"maker\">By {{ product.vendor }}</p>\n  <p class=\"price\">{{ product.price | money }}</p>\n  {% if product.available %}\n    <button type=\"submit\">Add to basket</button>\n  {% endif %}\n</div>\n{% schema %}\n{ \"name\": \"Product card\", \"settings\": [] }\n{% endschema %}\n",
    new: "<div class=\"card\">\n  <h3>{{ product.title | escape }}</h3>\n  <p class=\"price\">{{ product.price | money_with_currency }}</p>\n  {% if product.available %}\n    <button type=\"submit\" name=\"add\">Add to cart</button>\n  {% endif %}\n</div>\n{% schema %}\n{ \"name\": \"Product card\", \"settings\": [ { \"type\": \"checkbox\", \"id\": \"show_price\", \"label\": \"Show price\" } ] }\n{% endschema %}\n" },
  "functions.php": { file: "functions.php",
    shipped: "<?php\nfunction acme_read_more() {\n\techo 'Read more';\n}\nadd_action( 'acme_after_post', 'acme_read_more', 20 );\n",
    live: "<?php\nfunction acme_read_more() {\n\techo 'Read the whole story';\n}\nadd_action( 'acme_after_post', 'acme_read_more', 20 );\n",
    new: "<?php\nfunction acme_read_more() {\n\techo 'Read more';\n}\nadd_action( 'acme_after_post', 'acme_read_more', 20 );\nadd_theme_support( 'editor-styles' );\n" },
};
function useExample(name) {
  Object.assign(own, structuredClone(EXAMPLES[name]), { choices: {}, result: null });
  openRows.clear();
  problem(null);
  draw();
}
const compare = () => work(async () => {
  own.result = null;
  own.result = await call("compare", { file: own.file.trim(), shipped: own.shipped, live: own.live, new: own.new, choices: own.choices });
  if (own.result.open[0]) openRows.add(own.result.open[0]);
}, compare);
// A result belongs to the texts it was made from. Taken away without a redraw, so that the cursor stays.
function outdated() {
  own.result = null;
  own.choices = {};
  $("own-out")?.replaceChildren();
}
function viewOwn() {
  const area = (k, label) => { const t = h("textarea", { id: `own-${k}`, spellcheck: "false", wrap: "off", oninput: (e) => { own[k] = e.target.value; outdated(); } }); t.value = own[k]; return h("div", { class: "field" }, h("label", { for: `own-${k}` }, label), t); };
  const r = own.result;
  const name = h("input", { id: "own-file", value: own.file, placeholder: "header.php", maxlength: 120, style: "width:300px", oninput: (e) => { own.file = e.target.value; outdated(); } });
  return [
    h("h2", {}, "Compare one file of your own"),
    h("p", { class: "soft" }, "Paste the same file three times: as its author shipped it, as it runs on the site, and from the new version. It reads PHP files and style.css of WordPress themes, and Liquid files of Shopify themes."),
    h("div", { class: "row" }, h("div", { class: "field" }, h("label", { for: "own-file" }, "Path inside the theme"), name),
      Object.keys(EXAMPLES).map((x) => h("button", { onclick: () => useExample(x) }, `Example: ${x}`))),
    h("div", { class: "two", style: "margin-top:12px" }, area("shipped", "As shipped"), area("live", "As edited"), area("new", "New version")),
    h("button", { class: "main", onclick: () => { own.choices = {}; compare().then(() => $("own-result")?.scrollIntoView({ behavior: "smooth", block: "start" })); } }, "Find the edits"),
    h("div", { id: "own-out" }, [

    r && h("h2", { id: "own-result" }, r.edits.length ? `${r.edits.length} edit${r.edits.length === 1 ? "" : "s"} found` : "No edits: the file is as its author shipped it"),
    r && r.edits.length > 0 && h("div", { class: "edits plain" }, r.edits.map((e) => {
      const pick = r.chosen[e.id];
      return detailsRow(e, [cell("New place", h("span", { class: `tag ${pick == null ? "ask" : pick === "drop" ? "none" : ""}` }, pick == null ? "Your decision" : pick === "drop" ? (e.place === "already" ? "Already in the new version" : "Dropped") : own.file.endsWith(".liquid") ? "Merged file" : placeName(e, pick)))],
        pick, (id) => { own.choices[e.id] = id; openRows.delete(e.id); compare(); });
    })),
    r && r.open.length > 0 && h("p", { class: "small soft", style: "margin-top:8px" }, `${r.open.length} still open. The result appears when each edit has a place.`),
    r && r.files && r.edits.length > 0 && h("h2", {}, own.file.endsWith(".liquid") ? "The merged file" : "What goes into the child theme"),
    r && r.files && r.edits.length > 0 && (Object.keys(r.errors).length
      ? h("p", {}, h("span", { class: "tag bad" }, "Does not parse"), " ", Object.entries(r.errors).map(([f, e]) => `${f}: ${e}`).join("; "))
      : h("p", {}, h("span", { class: "tag ok" }, "Parses"), own.file.endsWith(".liquid") ? " Tags are closed and the settings in the schema block are valid JSON. Shopify itself was not asked." : " Replace parent-theme-folder in style.css with the folder name of the parent theme.")),
    r && r.files && r.edits.length > 0 && fileList(r.files),
    ].flat().filter(Boolean)),
  ];
}

/* ---------- shell ---------- */
const TABS = [["shop", "This shop"], ["own", "Your own file"]];
const tab = () => (location.hash === "#own" ? "own" : "shop");
function draw() {
  $("tabs").replaceChildren(...TABS.map(([id, name]) => h("a", { href: `#${id}`, "aria-current": id === tab() && "page" }, name)));
  const shop = tab() === "shop" && plan;
  $("top").replaceChildren(...(shop ? [verdict()] : []));
  $("seen").hidden = !shop;
  if (shop) shopFrames();
  $("view").replaceChildren(...(tab() === "own" ? viewOwn() : viewShop()).flat().filter(Boolean));
  if (busy) document.querySelectorAll("button").forEach((b) => { b.disabled = true; });
  $("reset").disabled = busy;
}
window.addEventListener("hashchange", () => { problem(null); draw(); });
$("reset").addEventListener("click", () => {
  choices = {}; child = null; wantBuild = false; openRows.clear();
  Object.assign(own, { file: "", shipped: "", live: "", new: "", choices: {}, result: null });
  save(); problem(null); draw();
  if (!sites) start();
});
start();
