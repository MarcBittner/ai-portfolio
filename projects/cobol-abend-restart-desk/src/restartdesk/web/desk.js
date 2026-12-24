const $ = (id) => document.getElementById(id);

/** Text is always set as text, so pasted input can never become markup. */
function el(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) if (value !== false && value != null) node.setAttribute(name, value === true ? "" : value);
  node.append(...children.flat().filter((c) => c != null && c !== false));
  return node;
}
const table = (heads, rows) => el("div", { class: "scroll" }, el("table", {},
  el("thead", {}, el("tr", {}, heads.map((h) => el("th", { class: h.n && "n", scope: "col" }, h.n ?? h)))), el("tbody", {}, rows)));
const note = (kind, title, ...lines) => el("div", { class: `note ${kind}` }, el("strong", {}, title), lines.filter(Boolean).map((l) => el("p", {}, l)));
const count = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
const and = (list) => (list.length < 2 ? list.join("") : `${list.slice(0, -1).join(", ")} and ${list.at(-1)}`);

let sample;
let night;      // { payments, every } as last run: the restarts below belong to this file
let tonight;
let tried = [];

async function ask(path, body, text = false) {
  let response;
  try {
    response = await fetch(`api/${path}`, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  } catch {
    throw new Error("The desk did not answer. Check the connection, then try again.");
  }
  if (response.ok) return text ? response.text() : response.json();
  const { message } = await response.json().catch(() => ({}));
  throw new Error(message ?? "The desk gave no readable answer. Press the button again.");
}

let running = false;
async function work(place, job) {
  if (running) return;
  running = true;
  document.querySelectorAll("button").forEach((b) => { b.disabled = true; });
  try {
    await job();
  } catch (error) {
    place.replaceChildren(note("bad", error.message));
    place.hidden = false;
  } finally {
    running = false;
    document.querySelectorAll("button").forEach((b) => { b.disabled = false; });
  }
}

const bytes = (cells) => el("div", { class: "bytes" }, cells.map((c) => el("div", { class: c.fault && "fault" }, el("b", {}, c.name), el("code", {}, c.hex))));

function drawTonight() {
  const t = tonight;
  $("work").hidden = !t.stopped;
  $("release").hidden = !t.stopped;
  $("jump").hidden = !t.stopped;
  if (!t.stopped) {
    $("title").textContent = `PAYPOST ran to the end: return code ${t.run.code}.`;
    $("lead").textContent = `${count(t.posted, "payment")} of ${t.payments} posted. The job says: ${t.run.says}. There is nothing to restart. Put a bad amount in the list below to see it stop.`;
    return;
  }
  $("title").textContent = `PAYPOST stopped at payment ${t.record} of ${t.payments}.`;
  $("lead").textContent = `For the COBOL developer on call. ${count(t.posted, "payment is", "payments are")} in the accounts already, and ${t.after_checkpoint.length || "none"} of them came after the last checkpoint. A wrong restart posts payments to the loans a second time. Choose a restart, run it on a copy, and see which accounts come out wrong.`;
  $("after-checkpoint").textContent = t.checkpoint ? `After the last checkpoint, record ${t.checkpoint}` : "At the checkpoint: none was written yet";
  const checkpoint = t.checkpoint ? `The last checkpoint is after record ${t.checkpoint}.` : "The job stopped before its first checkpoint.";
  const bad = t.cells.find((c) => c.fault && c.name === "PAY-AMOUNT") ?? t.cells.find((c) => c.fault);
  const indent = Math.min(...t.source.filter((l) => l.text.trim()).map((l) => l.text.search(/\S/)));
  $("why").replaceChildren(
    el("h2", { id: "why-title" }, "1. Why it stopped"),
    note("bad", `${bad.name} in record ${t.record} is not a valid amount`, bad.fault),
    el("p", {}, `Account ${t.account}. The field is ${bad.describe}, bytes ${bad.offset + 1} to ${bad.offset + bad.length} of the record.`),
    bytes(t.cells),
    t.also_bad.length > 0 ? el("p", {}, `${t.also_bad.length === 1 ? "Record" : "Records"} ${and(t.also_bad)} would stop the job as well.`) : "",
    el("h3", {}, "The statement"),
    el("pre", {}, t.source.map((l) => el("span", { class: l.here ? "line here" : "line" }, `${String(l.no).padStart(4)}  ${l.text.slice(indent)}`))),
    el("h3", {}, "What the job wrote"),
    el("pre", { class: "wrap" }, [...t.run.sysout, t.run.abend].join("\n")),
    el("p", {}, t.after_checkpoint.length
      ? `${checkpoint} ${t.after_checkpoint.length === 1 ? "Record" : "Records"} ${and(t.after_checkpoint)} changed the accounts, and no checkpoint covers that.`
      : `${checkpoint} No account changed after that.`));
}

const words = {
  program: { released: "As released", changed: "Changed" }, start: { top: "First record", checkpoint: "Checkpoint" },
  accounts: { as_left: "As left", backed_out: "Backed out", restored: "Restored" },
};

function outcome(p) {
  if (p.stopped) return "Stopped again";
  if (p.safe) return "Safe";
  const parts = [p.twice && `${p.twice} posted twice, ${p.twice_total}`, p.never && `${p.never} never posted, ${p.never_total}`].filter(Boolean);
  return parts.join("; ") || "Out of balance";
}

function drawResult(p) {
  const wrong = p.wrong.length;
  const box = p.stopped ? note("bad", "It stopped again at the same record.", "The bad amount is still in the file, and this program cannot get past it.")
    : p.safe ? note("good", "Safe to restart this way.", `All ${p.accounts} account balances are right: opening balance less each good payment once. This run handles ${count(p.read, "payment")}.`)
      : note("bad", wrong ? `Do not restart this way. ${count(wrong, "account")} would be wrong.`
        : p.twice || p.never ? "Do not restart this way. The balances agree only by chance." : "Do not restart this way. The job ends out of balance.",
        p.twice > 0 && `${count(p.twice, "payment is", "payments are")} posted twice, ${p.twice_total} in total.`,
        p.never > 0 && `${count(p.never, "payment is", "payments are")} never posted, ${p.never_total} in total.`,
        !wrong && !p.twice && !p.never && `The accounts are right, but the job says "${p.says}". Check the trailer with the sender first.`,
        wrong > 0 && p.code <= 4 && `The job cannot see this. It ends with return code ${p.code} and says "${p.says}".`);
  $("result").replaceChildren(box,
    p.suspense.length > 0 && !p.stopped ? el("p", {}, `In suspense: ${and(p.suspense.map((s) => `account ${s.account}`))}. ${p.missing_amount ? `The trailer total leaves ${p.missing_amount} for ${p.suspense.length === 1 ? "it" : "them together"}. Ask the sender to confirm.` : "The file has no trailer total to suggest the amount. Ask the sender."}`) : "",
    p.rejects.length > 0 && !p.stopped ? el("p", {}, `Rejected, not on the account file: ${and(p.rejects)}.${p.rejects_again ? ` REJECTS holds ${count(p.rejects_again, "payment")} twice: from before the stop and from the restart.` : ""}`) : "",
    wrong > 0 && !p.stopped ? table(["Account", { n: "Should be" }, { n: "Would be" }, { n: "Off by" }, "Payments"], p.wrong.map((w) => el("tr", {},
      el("td", {}, w.account), el("td", { class: "n" }, w.should), el("td", { class: "n" }, w.is), el("td", { class: "n no" }, w.off),
      el("td", {}, [w.twice.length && `${and(w.twice)} twice`, w.never.length && `${and(w.never)} missing`].filter(Boolean).join("; "))))) : "",
    el("details", {}, el("summary", {}, "Show what the programs wrote"), el("pre", {}, p.ran.flatMap((r) => [...r.sysout, r.abend || `return code ${r.code}`]).join("\n"))));
  $("tried").replaceChildren(el("h3", {}, "Restarts you tried"), table(["Program", "Start", "Account file", "Outcome"], tried.map((t) => el("tr", {},
    el("td", {}, words.program[t.program]), el("td", {}, words.start[t.start]), el("td", {}, words.accounts[t.accounts_file]),
    el("td", { class: t.safe ? "yes" : "no" }, outcome(t))))));
}

function clearWork() {
  tried = [];
  $("restart").reset();
  for (const id of ["result", "tried", "compared", "written"]) $(id).replaceChildren();
}

async function run(payments, every) {
  const answer = await ask("tonight", { payments, every });
  night = { payments, every };
  tonight = answer;
  $("trouble").hidden = true;
  $("own-trouble").replaceChildren();
  clearWork();
  drawTonight();
}

// A result and a change record belong to the restart they were made for.
$("restart").addEventListener("change", () => { $("result").replaceChildren(); $("written").replaceChildren(); });

const choice = () => Object.fromEntries(new FormData($("restart")));

$("restart").addEventListener("submit", (event) => {
  event.preventDefault();
  work($("result"), async () => {
    const plan = await ask("restart", { ...night, ...choice() });
    const same = (t) => t.program === plan.program && t.start === plan.start && t.accounts_file === plan.accounts_file;
    tried = [plan, ...tried.filter((t) => !same(t))];
    drawResult(plan);
  });
});

$("compare").addEventListener("click", () => work($("compared"), async () => {
  const c = await ask("compare", night);
  $("compared").replaceChildren(
    note(c.same ? "good" : "bad", c.same ? "The change alters nothing for good payments." : "The two programs give different results.",
      `${c.payments} good payments, ${c.edge_cases} of them edge cases: zero, a negative cent, the largest amount in and out, an unknown account and two equal payments.`,
      c.report_added.length > 0 && `New in the report: ${c.report_added.map((l) => l.replace("PAYPOST  ", "").replace(/\s+/g, " ")).join("; ")}.`),
    table(["Output", { n: "Bytes" }, "Both programs"], c.files.map((f) => el("tr", {}, el("td", {}, f.name), el("td", { class: "n" }, f.name === "Return code" ? "" : f.bytes), el("td", { class: f.same ? "yes" : "no" }, f.same ? "Identical" : "Different")))));
}));

$("record").addEventListener("click", () => work($("written"), async () => {
  const text = await ask("change-record", { ...night, ...choice() }, true);
  const copy = el("button", { class: "plain", type: "button" }, "Copy the change record");
  copy.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(text); copy.textContent = "Copied"; } catch { copy.textContent = "Select the text and copy it"; }
  });
  $("written").replaceChildren(el("pre", { class: "wrap" }, text), copy);
}));

$("own").addEventListener("submit", (event) => {
  event.preventDefault();
  work($("own-trouble"), async () => {
    await run($("payments").value, Number($("every").value));
    scrollTo({ top: 0, behavior: "smooth" });
  });
});

$("reset").addEventListener("click", () => work($("trouble"), start));

$("file").addEventListener("change", async () => {
  const file = $("file").files[0];
  if (!file) return;
  const data = new Uint8Array(await file.slice(0, 20000).arrayBuffer());
  $("hex").value = Array.from(data, (b) => b.toString(16).padStart(2, "0")).join("").toUpperCase();
});
$("copybook").addEventListener("input", () => { $("layout").replaceChildren(el("option", { value: "" }, "First record")); });

$("decode").addEventListener("submit", (event) => {
  event.preventDefault();
  work($("decoded"), async () => {
    const d = await ask("decode", { copybook: $("copybook").value, hex: $("hex").value, ebcdic: $("ebcdic").checked, record: Number($("number").value), layout: $("layout").value });
    $("layout").replaceChildren(...d.layouts.map((l) => el("option", { value: l, selected: l === d.layout }, l)));
    const faults = d.cells.filter((c) => c.fault).length;
    $("decoded").replaceChildren(
      note(faults ? "bad" : "good", faults ? `Record ${d.record} has ${count(faults, "field")} that cannot be read.` : `Record ${d.record} is valid.`,
        `${d.layout} is ${count(d.length, "byte")} long, so this is ${count(d.records, "record")}. ${d.faulty.length ? `Not valid: ${d.faulty.length === 1 ? "record" : "records"} ${and(d.faulty)}${d.faulty.length === 50 ? " and maybe more" : ""}.` : "All are valid."}`),
      table([{ n: "Offset" }, "Field", "Picture", "Bytes", "Value"], d.cells.map((c) => el("tr", { class: c.fault && "fault" },
        el("td", { class: "n" }, c.offset), el("td", { class: "code" }, c.name), el("td", { class: "code" }, c.describe),
        el("td", { class: "code" }, c.hex.length > 48 ? `${c.hex.slice(0, 48)}...` : c.hex), el("td", {}, c.fault || c.value)))));
  });
});

async function start() {
  sample ??= await ask("sample");
  $("payments").value = sample.payments;
  $("every").value = sample.every;
  $("copybook").value = sample.copybook;
  $("layout").replaceChildren(el("option", { value: "" }, "First record"));
  $("file").value = "";
  $("number").value = 1;
  $("ebcdic").checked = false;
  $("decoded").replaceChildren();
  $("difference").replaceChildren(...sample.difference.map((l) => el("span", { class: { "+": "plus", "-": "minus", "@": "at" }[l.mark] }, `${l.mark === "@" ? "" : l.mark} ${l.text}\n`)));
  $("accounts").replaceChildren(el("tbody", {}, sample.accounts.map((a) => el("tr", {}, el("td", {}, a.account), el("td", {}, a.name), el("td", { class: "n" }, a.balance)))));
  await run(sample.payments, sample.every);
  $("hex").value = tonight.cells.map((c) => c.hex).join("");
}

work($("trouble"), start).then(() => {
  if (!tonight) $("title").textContent = "The sample job has not run yet.";
});
