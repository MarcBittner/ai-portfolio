const $ = (id) => document.getElementById(id);
let files = [];
let shown = null;

async function api(path, body) {
  const options = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  const res = await fetch(path, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "The server could not do that.");
  return data;
}

function item(text, cls) {
  const li = document.createElement("li");
  li.textContent = text;
  if (cls) li.className = cls;
  return li;
}

function about() {
  const file = files.find((f) => f.name === $("file").value);
  $("about").textContent = file ? `The sender says: "${file.about}" Licence (its terms of use): ${file.licence}.` : "";
}

function record(lines) {
  $("audit").replaceChildren(...[...lines].reverse().map((line) => item(line)));
  $("empty").hidden = lines.length > 0;
}

async function load(selected) {
  const state = await api("/api/state");
  files = state.files;
  $("file").replaceChildren(...files.map((f) => new Option(f.name, f.name)));
  if (selected) $("file").value = selected;
  about();
  record(state.audit);
}

function show(r) {
  shown = r;
  $("result").hidden = false;
  $("result").className = `card ${r.verdict}`;
  $("checked").textContent = r.copy_of ? `${r.file}, the copy converted from ${r.copy_of}` : r.file;
  $("verdict").textContent = r.verdict.toUpperCase();
  $("reason").textContent = r.reason;
  $("found").hidden = r.instructions.length === 0;
  $("instructions").textContent = r.instructions.join("\n");
  $("checks").replaceChildren(...r.checks.map((c) => {
    const li = item("", c.ok ? "yes" : "no");
    const b = document.createElement("b");
    b.textContent = `${c.label}: ${c.ok ? "passed" : "failed"}`;
    li.append(b, c.detail);
    return li;
  }));
  $("convert").disabled = !r.can_convert;
  $("convert-why").textContent = r.can_convert
    ? "Makes a copy that holds only the numbers."
    : `Cannot convert: ${r.convert_blocked}.`;
  const licenceFailed = r.checks.some((c) => c.id === "licence" && !c.ok);
  $("allow").hidden = !licenceFailed;
  $("allow").textContent = `Allow ${r.licence} and check again`;
  record(r.audit);
}

async function act(work) {
  const buttons = [$("go"), $("convert"), $("allow")];
  const was = buttons.map((b) => b.disabled);
  buttons.forEach((b) => (b.disabled = true));
  $("error").hidden = true;
  try {
    await work();
  } catch (e) {
    $("error").textContent = e.message;
    $("error").hidden = false;
    buttons.forEach((b, i) => (b.disabled = was[i]));
    return false;
  }
  $("go").disabled = false;
  $("allow").disabled = false;
  $("convert").disabled = !(shown && shown.can_convert);
  return true;
}

function checkFile(name) {
  return act(async () => {
    $("file").value = name;
    about();
    show(await api("/api/check", { file: name }));
    $("result").scrollIntoView({ block: "start", behavior: "smooth" });
  });
}

function convertFile() {
  return act(async () => {
    const r = await api("/api/convert", { file: shown.file });
    await load(r.file);
    show(r);
  });
}

$("file").addEventListener("change", about);
$("ask").addEventListener("submit", (e) => { e.preventDefault(); checkFile($("file").value); });
$("convert").addEventListener("click", convertFile);
$("allow").addEventListener("click", () => act(async () => {
  await api("/api/allow", { licence: shown.licence });
  show(await api("/api/check", { file: shown.file }));
}));
$("reset").addEventListener("click", () => act(async () => {
  await api("/api/reset", {});
  shown = null;
  $("result").hidden = true;
  $("tour").hidden = true;
  await load();
  window.scrollTo(0, 0);
}));

const TOUR = [
  { text: "1 of 4. One download hides a program.", button: "Check it", run: () => checkFile("spam-filter.pkl") },
  { text: "2 of 4. It cannot be converted. Another old-format file hides nothing.", button: "Check that one", run: () => checkFile("doc-tagger.pkl") },
  { text: "3 of 4. Still refused for its format. Make a safe copy.", button: "Convert it", run: async () => (await checkFile("doc-tagger.pkl")) && convertFile() },
  { text: "4 of 4. Every answer left a line in the record at the bottom.", button: "Close the tour", run: async () => true },
];
let step = 0;
function tour(n) {
  step = n;
  $("tour").hidden = n >= TOUR.length;
  if (n < TOUR.length) {
    $("tour-text").textContent = TOUR[n].text;
    $("tour-next").textContent = TOUR[n].button;
  }
}
$("start-tour").addEventListener("click", () => { tour(0); window.scrollTo(0, 0); });
$("tour-next").addEventListener("click", async () => {
  $("tour-next").disabled = true;
  if (await TOUR[step].run()) tour(step + 1);
  $("tour-next").disabled = false;
});

load().catch(() => {
  $("error").textContent = "The page could not reach the server. Reload to try again.";
  $("error").hidden = false;
});
