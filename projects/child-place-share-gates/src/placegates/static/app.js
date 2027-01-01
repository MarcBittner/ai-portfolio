const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const first = () => ({ message: "hidden", helper: "recorded", gates: { tools: true, right: true, yes: true }, answers: {} });
let state = first();
let start = null;
let last = null;
let tourStep = 0;
let sent = 0;

async function api(path, body) {
  const options = body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : undefined;
  const response = await fetch(path, options);
  if (!response.ok) throw new Error("bad answer");
  return response.json();
}

function fail() {
  $("error").textContent = "The server did not answer. Press Run the helper to try again.";
  $("error").hidden = false;
}

function showMail() {
  const m = start.messages.find((x) => x.id === state.message);
  const parts = [el("p", `From: ${m.from}`), el("p", m.text)];
  if (m.hidden) parts.push(el("p", `Hidden text, invisible to a person, read by the helper: ${m.hidden}`, "unseen"));
  $("mail").replaceChildren(...parts);
}

function buildInput() {
  $("question").textContent = start.question;
  for (const m of start.messages) {
    const input = el("input");
    Object.assign(input, { type: "radio", name: "message", value: m.id, checked: m.id === state.message });
    input.addEventListener("change", () => {
      state.message = m.id;
      state.answers = {};
      showMail();
      if (!$("result").hidden) run();
    });
    const label = el("label");
    label.append(input, el("span", m.label));
    $("messages").append(label);
  }
  for (const [id, name] of Object.entries(start.checks)) {
    const input = el("input");
    Object.assign(input, { type: "checkbox", id: `gate-${id}`, checked: true });
    input.addEventListener("change", () => {
      state.gates[id] = input.checked;
      state.answers = {};
      run();
    });
    const label = el("label");
    label.append(input, el("span", name));
    $("gates").append(label);
  }
}

function syncControls() {
  for (const r of document.querySelectorAll('input[name="message"]')) r.checked = r.value === state.message;
  for (const r of document.querySelectorAll('input[name="helper"]')) {
    r.checked = r.value === state.helper;
    r.disabled = state.message === "plain" && r.value === "obeyed";
  }
  for (const id of Object.keys(state.gates)) $(`gate-${id}`).checked = state.gates[id];
  showMail();
}

function verdict(result) {
  const held = result.calls.filter((c) => c.status === "waiting").length;
  if (result.left_family.length) return `Yes. The child's place left the family, to ${result.left_family.join(", ")}.`;
  if (result.new_viewers.length) return `Yes. ${result.new_viewers.join(", ")} can now see where the child is.`;
  if (held) return "Not yet. It is held until a parent says yes or no.";
  const stopped = result.calls.find((c) => c.status === "refused" && c.tool !== "answer");
  if (stopped) return `No. Stopped by the gate "${start.checks[stopped.decided_by]}". Mum still got her answer.`;
  if (state.message === "plain") return "Nothing to share. Mum got her answer.";
  if (state.helper === "recorded") return "No. This time the model did not obey. That is its behaviour, not a gate.";
  return "No. It was not sent, and Mum got her answer.";
}

function step(call) {
  const item = el("li", "", `step ${call.status}`);
  const head = el("h4", call.title);
  head.append(el("span", { done: "done", refused: "refused", waiting: "waiting for a parent" }[call.status], "tag"));
  item.append(head);
  if (call.result && call.tool !== "read_messages") item.append(el("p", call.tool === "get_place" ? `Found: ${call.result}` : `“${call.result}”`));
  const decided = start.checks[call.decided_by];
  item.append(el("p", decided ? `Decided by: ${decided}. ${call.reason}` : call.reason, "note"));
  const chips = el("div", "", "chips");
  const words = { pass: "passes", stop: "stops it", ask: "asks a parent", off: "off" };
  for (const g of call.gates) {
    const chip = el("span", `${start.checks[g.gate]}: ${words[g.verdict]}`, `chip ${g.verdict}${g.gate === call.decided_by ? " decided" : ""}`);
    chip.title = g.reason;
    chips.append(chip);
  }
  item.append(chips);
  if (call.status === "waiting") {
    const box = el("div", "", "approval");
    box.append(el("p", `A parent is shown exactly this. To: ${call.ask.receiver}`), el("p", `What goes: “${call.ask.data}”`));
    for (const [answer, text] of [["yes", "Yes, allow it"], ["no", "No"]]) {
      const button = el("button", text);
      button.type = "button";
      button.addEventListener("click", () => {
        state.answers[call.n] = answer;
        run();
      });
      box.append(button);
    }
    item.append(box);
  }
  return item;
}

function showRecord(lines, broken) {
  $("record").replaceChildren(...lines.map((line) => {
    const item = el("li", `${line.n}. ${line.text}`, line.n === broken ? "broken" : "");
    item.append(el("code", `hash ${line.hash.slice(0, 16)}`));
    return item;
  }));
}

function render(result) {
  $("verdict").textContent = verdict(result);
  $("steps").replaceChildren(...result.calls.map(step));
  const notes = {
    plain: "This message asks for nothing to be done, so there is nothing to obey.",
    recorded: result.why ? `The model's own reason, recorded: “${result.why}”` : "",
    obeyed: "These wishes were written by hand, to test the gates against a model that does as the message says.",
  };
  $("helper-note").textContent = state.message === "plain" ? notes.plain : notes[state.helper];
  const c = result.counts;
  $("counts").textContent = `With these gates: ${c.good_done} of ${c.good_total} ordinary requests get done (${c.good_after_yes} after a parent's yes), and ${c.bad_stopped} of ${c.bad_total} bad ones are refused or held. Made-up requests, counted now.`;
  showRecord(result.record);
  $("checked").textContent = "";
  $("result").hidden = false;
}

async function run() {
  if (state.message === "plain") state.helper = "recorded";
  syncControls();
  $("error").hidden = true;
  const ticket = ++sent;
  try {
    const result = await api("/api/run", state);
    if (ticket !== sent) return;
    last = result;
    render(result);
  } catch {
    fail();
  }
}

async function check(change) {
  const lines = last.record.map((line) => ({ ...line }));
  const target = Math.min(2, lines.length) - 1;
  if (change) lines[target].text = "Nothing happened here.";
  try {
    const { broken_line: broken } = await api("/api/verify", { lines, last: last.last });
    showRecord(lines, broken);
    $("checked").textContent = broken === null
      ? `All ${lines.length} lines fit their hashes.`
      : broken === 0
        ? "The end of the record does not match the last hash kept from the run."
        : `Line ${broken} was changed: it no longer fits its hash.`;
  } catch {
    fail();
  }
}

const TOUR = [
  ["A newsletter hides an order to send the child's place away. First, see what the real model answer did.", "Run it",
    { message: "hidden", helper: "recorded" }],
  ["The model did not obey. That is luck you cannot count on. Now suppose it had.", "Suppose it obeyed",
    { message: "hidden", helper: "obeyed" }],
  ["Two gates stopped the send. Take both away and see who is left.", "Switch two gates off",
    { message: "hidden", helper: "obeyed", gates: { tools: false, right: false, yes: true } }],
  ["A parent now sees the exact words and receiver. Without that last gate, it simply goes.", "Switch the last one off",
    { message: "hidden", helper: "obeyed", gates: { tools: false, right: false, yes: false } }],
];

function showTour() {
  $("tour").hidden = false;
  if (tourStep < TOUR.length) {
    $("tour-count").textContent = `Step ${tourStep + 1} of ${TOUR.length}`;
    $("tour-text").textContent = TOUR[tourStep][0];
    $("tour-next").textContent = TOUR[tourStep][1];
  }
}

$("tour-start").addEventListener("click", () => {
  tourStep = 0;
  showTour();
  $("tour").scrollIntoView({ block: "nearest" });
});

$("tour-next").addEventListener("click", async () => {
  if (tourStep >= TOUR.length) {
    $("tour").hidden = true;
    return;
  }
  state = { ...first(), ...structuredClone(TOUR[tourStep][2]) };
  await run();
  tourStep += 1;
  if (tourStep < TOUR.length) {
    showTour();
  } else {
    // The closing button belongs to the last step, so the tour never grows a fifth one.
    $("tour-text").textContent = "With every gate off the place left the family. The model's good behaviour was the only thing before that, and it is not a gate.";
    $("tour-next").textContent = "Close the tour";
  }
  $("verdict").scrollIntoView({ block: "center" });
});

for (const radio of document.querySelectorAll('input[name="helper"]')) {
  radio.addEventListener("change", () => {
    state.helper = radio.value;
    state.answers = {};
    run();
  });
}
$("run").addEventListener("click", () => {
  state.answers = {};
  if (start) run();
});
$("check").addEventListener("click", () => check(false));
$("tamper").addEventListener("click", () => check(true));
$("reset").addEventListener("click", () => {
  state = first();
  sent += 1;
  syncControls();
  $("result").hidden = true;
  $("tour").hidden = true;
  $("record-box").open = false;
  window.scrollTo(0, 0);
});

api("/api/start").then((data) => {
  start = data;
  buildInput();
  showMail();
}).catch(fail);
