const KEY = "server-move-check";
const FILES = {
  sheet: ["Move sheet", "What no file on the server knows: addresses, company DNS, the window and the steps (YAML). Times are in minutes."],
  connections: ["Open connections", "On the old server, for a week or longer:", "while(1){ \"# $(Get-Date -Format s)\"; netstat -ano; sleep 300 } *>> connections.txt"],
  webconfig: ["web.config", "From the folder of the site. One application at a time."],
  hosts: ["Hosts file", "On the old server:", "type C:\\Windows\\System32\\drivers\\etc\\hosts"],
  tasks: ["Scheduled tasks", "On the old server, in English:", "schtasks /query /fo CSV /v"],
  scripts: ["Task scripts", "The scripts those tasks run, one after the other. Put a line with === and the full path above each."],
  plan: ["Terraform plan", "From the code of the new network:", "terraform plan -out tfplan; terraform show -json tfplan"],
};
const $ = (id) => document.getElementById(id);
const state = { files: null, result: null, changes: [], tab: "sheet", step: null, error: null, edited: false };
// While an answer is on its way, nobody can change the files it is about.
const LOCKED = "button.act, #check, #reset, #clear, #upload, #file-text";
let request = 0;

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((c) => c !== null && c !== undefined));
  return node;
}

function save() {
  try {
    sessionStorage.setItem(KEY, JSON.stringify({ files: state.files, changes: state.changes }));
  } catch {
    sessionStorage.removeItem(KEY);
  }
}

const say = (count, one, many = one + "s") => `${count} ${count === 1 ? one : many}`;

function clockTime(minute) {
  const date = new Date(state.result.start + "Z");
  date.setUTCMinutes(date.getUTCMinutes() + minute);
  return date.toISOString().slice(11, 16);
}

function day(minute) {
  const date = new Date(state.result.start + "Z");
  date.setUTCMinutes(date.getUTCMinutes() + minute);
  return date.toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" });
}

async function call(path, body) {
  const mine = ++request;
  document.body.setAttribute("aria-busy", "true");
  document.querySelectorAll(LOCKED).forEach((b) => (b.disabled = true));
  try {
    const answer = await fetch(path, {
      method: body ? "POST" : "GET",
      headers: body ? { "Content-Type": "application/json" } : {},
      body: body ? JSON.stringify(body) : undefined,
      signal: AbortSignal.timeout(40000),
    });
    const data = await answer.json();
    if (mine !== request) return null;
    return answer.ok ? { data } : { error: { ...data, retry: answer.status === 409 } };
  } catch {
    if (mine !== request) return null;
    return { error: { message: "The server did not answer. Your files are still here. Try again in a moment.", retry: true } };
  } finally {
    if (mine === request) {
      document.body.removeAttribute("aria-busy");
      document.querySelectorAll(LOCKED).forEach((b) => (b.disabled = false));
    }
  }
}

function accept(result) {
  Object.assign(state, { result, error: null, edited: false });
  const decision = result.clock.steps.findIndex((s) => s.decision);
  state.step = decision < 0 ? result.clock.steps.length - 1 : decision;
  save();
  draw();
}

function refuse(error) {
  state.error = error;
  if (error.file) state.tab = error.file;
  draw();
}

async function check() {
  const got = await call("/api/check", { files: state.files });
  if (!got) return false;
  if (got.error) refuse(got.error);
  else accept(got.data);
  return !got.error;
}

async function reset() {
  const got = await call("/api/sample");
  if (!got) return;
  if (got.error) return refuse(got.error);
  Object.assign(state, { files: got.data.files, changes: [], tab: "sheet" });
  accept(got.data.result);
}

async function fix(finding) {
  const got = await call("/api/fix", { files: state.files, finding: finding.id });
  if (!got) return;
  if (got.error) return refuse(got.error);
  state.files = got.data.files;
  state.changes.unshift({ title: finding.title, where: got.data.change.where, text: got.data.change.text });
  accept(got.data.result);
  $("verdict").scrollIntoView({ block: "nearest" });
}

async function copy(text, button) {
  const before = button.textContent;
  try {
    await navigator.clipboard.writeText(text);
    button.textContent = "Copied";
  } catch {
    button.textContent = "Select the text and copy it by hand";
  }
  setTimeout(() => (button.textContent = before), 2000);
}

function openFile(name, line) {
  state.tab = name;
  drawFiles();
  const box = $("file-text");
  $("files").scrollIntoView();
  box.focus({ preventScroll: true });
  if (!line) return;
  const lines = box.value.split("\n");
  const start = lines.slice(0, line - 1).join("\n").length + (line > 1 ? 1 : 0);
  box.setSelectionRange(start, start + (lines[line - 1] || "").length);
  box.scrollTop = Math.max(0, (line - 4) * parseFloat(getComputedStyle(box).lineHeight));
}

function evidence(items) {
  return el("ul", { className: "evidence" }, ...items.map((e) =>
    el("li", {}, el("b", {}, `${FILES[e.file][0]}, line ${e.line}: `), e.text)));
}

function drawVerdict() {
  const box = $("verdict");
  if (state.error) {
    const { message, file, line, retry } = state.error;
    box.className = "verdict ask";
    const button = file || retry ? el("button", { type: "button", onclick: () => (file ? openFile(file, line) : state.files ? check() : reset()) },
      file ? `Open ${FILES[file][0]}` : state.files ? "Check again" : "Try again") : null;
    box.replaceChildren(
      el("p", { className: "word" }, file ? `Cannot read: ${FILES[file][0]}${line ? `, line ${line}` : ""}` : "No answer yet"),
      el("p", { className: "say" }, message), ...(button ? [button] : []));
    return;
  }
  const r = state.result;
  const stops = r.findings.filter((f) => f.level === "stop").length;
  const hand = r.findings.length - stops;
  const spare = r.clock.spare;
  let word, text, look;
  if (stops) {
    look = "stop";
    word = `NO GO: ${say(stops, "thing stops", "things stop")} this move`;
    text = r.late ? `${r.late === stops ? (stops === 1 ? "It shows" : "They show") : `${r.late} of them ${r.late === 1 ? "shows" : "show"}`} only after you have decided to stay on the new server.`
      : `${stops === 1 ? "It shows" : "They show"} before you decide to stay on the new server.`;
  } else {
    look = hand ? "ask" : "ok";
    word = hand ? `GO, once you have checked ${say(hand, "thing")} by hand` : "GO";
    const all = r.connections.every((c) => c.status === "ok");
    text = `${all ? "The plan allows every connection that was found." : "Nothing that was found is blocked, but not all of it could be judged."} If the smoke test fails, ${r.old_name} is back with ${say(spare, "minute")} to spare.`;
  }
  box.className = `verdict ${look}`;
  box.replaceChildren(
    el("p", { className: "what" }, `${r.application}, ${day(0)} ${clockTime(0)} to ${day(r.clock.window)} ${clockTime(r.clock.window)}`),
    el("p", { className: "word" }, word), el("p", { className: "say" }, text),
    ...(state.edited ? [el("p", { className: "what" }, "You have changed a file since. Press Check these files.")] : []));
}

function drawFindings() {
  $("findings").replaceChildren(...state.result.findings.map((f, index) => {
    const stop = f.level === "stop";
    const body = el("div", { className: "body" }, el("p", {}, f.why));
    if (f.found_out) body.append(el("p", { className: `found${f.late ? " late" : ""}` }, el("b", {}, "You find out: "), f.found_out));
    if (f.evidence.length) body.append(evidence(f.evidence));
    if (f.advice) body.append(el("p", {}, el("b", {}, "What to do: "), f.advice));
    if (f.fix) body.append(el("button", { type: "button", className: "act", onclick: () => fix(f) }, f.fix.label));
    return el("details", { className: "card", open: index === 0 },
      el("summary", {}, el("span", { className: `tag ${stop ? "stop" : "ask"}` }, stop ? "Stops it" : "By hand"), el("h3", {}, f.title)), body);
  }));
  if (!state.result.findings.length) $("findings").append(el("p", {}, "Nothing is left. Run the smoke test below on the night."));
  $("changes").hidden = !state.changes.length;
  $("change-list").replaceChildren(...state.changes.map((c, index) => {
    const button = el("button", { type: "button", className: "plain" }, "Copy");
    button.onclick = () => copy(c.text, button);
    return el("details", { className: "card", open: index === 0 },
      el("summary", {}, el("span", { className: "tag ok" }, "Done here"), el("h3", {}, c.where, el("small", {}, `For: ${c.title}`))),
      el("div", { className: "body" }, el("pre", { tabIndex: 0 }, c.text), button));
  }));
}

function bar(kind, start, end, scale) {
  const node = el("span", { className: `bar ${kind}` });
  node.style.left = `${(start / scale) * 100}%`;
  node.style.width = `${((end - start) / scale) * 100}%`;
  return node;
}

function drawNight() {
  const c = state.result.clock;
  const scale = Math.max(c.window, ...c.steps.map((s) => Math.max(s.end, s.back_at || 0)), 1);
  const pressed = c.steps[state.step];
  const legend = el("p", { className: "legend" });
  for (const [kind, text] of [["bar go", "Step"], ["bar undo", "Undo"], ["bar wait", "Waiting for DNS caches"], ["end", `Window ends ${clockTime(c.window)}`]])
    legend.append(el("span", {}, el("i", { className: kind }), text));
  const rows = c.steps.map((s, index) => {
    const late = s.back_at !== null && s.back_at > c.window;
    const back = s.back_at === null ? ["none", "no way back"] : late ? ["stop", `back ${clockTime(s.back_at)}, ${s.back_at - c.window} min late`] : ["ok", `back ${clockTime(s.back_at)}`];
    const track = el("span", { className: "track", ariaHidden: "true" });
    track.style.display = "block";
    track.append(bar("go", s.start, s.end, scale));
    if (index === state.step) for (const u of s.undo) track.append(bar(u.wait ? "wait" : "undo", u.start, u.end, scale));
    const end = el("span", { className: "end" });
    end.style.left = `calc(${(c.window / scale) * 100}% - 1px)`;
    track.append(end);
    const button = el("button", { type: "button", className: "step", onclick: () => { state.step = index; drawNight(); $("night").querySelectorAll(".step")[index].focus(); } },
      el("span", { className: "line" }, el("span", { className: "name" }, `${clockTime(s.start)} ${s.name}`), el("span", { className: `back ${back[0]}` }, back[1])), track);
    button.setAttribute("aria-pressed", index === state.step);
    return button;
  });
  const list = el("div", { className: "undo-list" }, el("h3", {}, `If it fails at ${clockTime(pressed.end)}, after "${pressed.name}"`));
  if (pressed.back_at === null) {
    const blocker = c.steps.find((s) => s.one_way);
    list.append(el("p", {}, `There is no way back. "${blocker.name}" has no undo.`));
  } else {
    const late = pressed.back_at - c.window;
    list.append(el("ol", {}, ...[...pressed.undo].sort((a, b) => a.start - b.start || a.end - b.end).map((u) =>
      el("li", {}, el("time", {}, `${clockTime(u.start)} to ${clockTime(u.end)}`), u.wait ? "Caches still send users to the new server" : u.name))),
    el("p", {}, el("b", {}, `${state.result.old_name} serves users again at ${clockTime(pressed.back_at)}, `,
      late > 0 ? `${say(late, "minute")} after the window.` : late === 0 ? "just as the window ends." : `${say(-late, "minute")} before the window ends.`)));
  }
  $("night").replaceChildren(legend, ...rows, list);
}

const HEADS = ["Connection", "Port", "From the new server", "On the wiki page", "Where it was found"];

function drawTalks() {
  const all = state.result.connections;
  $("talks-hint").textContent = `${say(all.length, "connection")} found, TCP only. The wiki page names ${all.filter((c) => c.documented).length} of them.`;
  const head = el("tr", {}, ...HEADS.map((t) => el("th", { scope: "col" }, t)));
  $("talks").replaceChildren(el("thead", {}, head), el("tbody", {}, ...all.map((c) => {
    const words = { stop: "Breaks", ask: "Check by hand", ok: "Allowed" };
    const more = c.evidence_count - 1;
    const first = c.evidence[0];
    const row = el("tr", {},
      el("td", {}, c.direction === "in" ? `${c.name} to this server` : c.name, c.name === c.address ? null : el("small", {}, c.direction === "in" ? `such as ${c.address}` : c.address)),
      el("td", {}, String(c.port ?? "not known")),
      el("td", {}, el("span", { className: `tag ${c.status}` }, words[c.status]), el("small", {}, c.note)),
      el("td", {}, c.documented ? "yes" : "no"),
      el("td", {}, `${FILES[first.file][0]}, line ${first.line}`, more ? el("small", {}, `and ${say(more, "other line")}`) : null));
    [...row.cells].forEach((cell, index) => (cell.dataset.label = HEADS[index]));
    return row;
  })));
  $("smoke").textContent = state.result.smoke_script;
}

function drawFiles() {
  $("file-tabs").replaceChildren(...Object.entries(FILES).map(([name, [title]]) => {
    const tab = el("button", { type: "button", role: "tab", className: state.error?.file === name ? "bad" : "", onclick: () => { state.tab = name; drawFiles(); } }, title);
    tab.setAttribute("aria-selected", name === state.tab);
    return tab;
  }));
  const [title, help, command] = FILES[state.tab];
  $("file-help").replaceChildren(help, ...(command ? [" ", el("code", {}, command)] : []));
  $("file-label").textContent = `${title}, as text`;
  const box = $("file-text");
  if (box.value !== state.files?.[state.tab]) box.value = state.files?.[state.tab] ?? "";
  box.disabled = !state.files;
  $("file-message").textContent = state.error?.file ? `${FILES[state.error.file][0]}${state.error.line ? `, line ${state.error.line}` : ""}: ${state.error.message}` : "";
}

function draw() {
  drawVerdict();
  $("result").hidden = !!state.error || !state.result;
  if (state.result && !state.error) {
    drawFindings();
    drawNight();
    drawTalks();
  }
  drawFiles();
}

function edit(text) {
  state.files[state.tab] = text;
  state.edited = true;
  save();
  if (state.result && !state.error) drawVerdict();
}

$("reset").onclick = async () => { await reset(); scrollTo(0, 0); };
$("check").onclick = async () => {
  if (!state.files) return reset();
  await check();
  $("verdict").scrollIntoView({ block: "center" });
};
$("copy-smoke").onclick = (event) => copy(state.result.smoke_script, event.target);
$("file-text").oninput = (event) => edit(event.target.value);
$("clear").onclick = () => {
  if (!state.files) return;
  for (const name of Object.keys(FILES)) if (name !== "sheet") state.files[name] = "";
  state.changes = [];
  state.edited = true;
  state.tab = "connections";
  save();
  draw();
  $("file-message").textContent = "Empty. Paste your files, change the move sheet, then press Check these files.";
};
$("upload").onchange = async (event) => {
  const [file] = event.target.files;
  event.target.value = "";
  if (!file || !state.files) return;
  if (file.size > 2_900_000) return void ($("file-message").textContent = "This file is larger than 2.9 MB. Keep each connection line once, or take fewer days.");
  const bytes = new Uint8Array(await file.arrayBuffer());
  // PowerShell 5 writes redirected output as UTF-16.
  const wide = bytes[0] === 0xff && bytes[1] === 0xfe;
  const text = new TextDecoder(wide ? "utf-16le" : "utf-8").decode(bytes);
  $("file-text").value = text;
  edit($("file-text").value);
  $("file-message").textContent = `${file.name} is in the box ${FILES[state.tab][0]}. Press Check these files.`;
};

let kept = null;
try {
  kept = JSON.parse(sessionStorage.getItem(KEY));
} catch { /* a broken entry is the same as none */ }
if (kept?.files && Object.keys(FILES).every((name) => typeof kept.files[name] === "string")) {
  Object.assign(state, { files: kept.files, changes: kept.changes || [] });
  check();
} else {
  reset();
}
