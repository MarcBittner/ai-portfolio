const $ = (id) => document.getElementById(id);
let approved = 0;
let shown = null;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function ask(path, body) {
  $("error").hidden = true;
  try {
    const answer = await fetch(path, body && { method: "POST", body: JSON.stringify(body) });
    const data = await answer.json();
    if (!answer.ok) throw new Error(data.error);
    return data;
  } catch (failure) {
    $("error").textContent = `That did not work: ${failure.message} Press the button again.`;
    $("error").hidden = false;
    throw failure;
  }
}

const deliveries = (n) => `${n} ${n === 1 ? "delivery" : "deliveries"}`;

function night(d) {
  const item = el("li");
  item.append(el("span", d.word, `state ${d.state === "Arrives" ? "arrives" : d.state === "Not known" ? "unknown" : "fails"}`),
    ` ${d.when}, ${d.report} to Partner ${d.partner}. ${d.why}${d.tried_twice ? " Tried twice, counted once." : ""}`);
  return item;
}

function jobCard(job) {
  const card = el("article", undefined, "card");
  card.dataset.key = job.key;
  const title = el("div", undefined, "title");
  title.append(el("b", `${job.report} to Partner ${job.partner}`), el("span", job.word, `state ${job.state}`));
  const count = [];
  if (job.lost) count.push(`${deliveries(job.lost)} will not arrive`);
  if (job.unknown) count.push(`${job.unknown} not known`);
  card.append(title, el("p", `First: ${job.first}. In 30 nights: ${count.join(", ")}.`));
  job.why.forEach((why) => card.append(el("p", why)));
  job.todo.forEach((todo) => card.append(el("p", todo, "todo")));
  const more = el("details");
  more.append(el("summary", "Each night, and the same day"));
  if (job.same_day.length) {
    const others = el("ul", undefined, "nights");
    job.same_day.forEach((d) => others.append(night(d)));
    more.append(el("p", `The same day, other files to Partner ${job.partner}:`), others);
  }
  const nights = el("ul", undefined, "nights");
  job.nights.forEach((d) => nights.append(night(d)));
  more.append(el("p", "Each night that does not arrive, or that we cannot tell:"), nights);
  card.append(more);
  return card;
}

function changeSection(data) {
  const box = $("change");
  box.replaceChildren(el("h2", "The change to approve, and the way back"));
  if (!data.steps.length) {
    box.append(el("p", "You chose to change nothing, so there is nothing to approve. Pick a date in the menu above."));
    return;
  }
  box.append(el("p", "The change is written in Terraform, a tool that keeps cloud settings as text, so every change is reviewed first. A connector is the AWS setting that sends files to one partner. One word says which of our certificates it uses: old or new."),
    el("p", "Files travel by AS2, the signed and encrypted way firms send each other files. A profile is the AWS entry holding a name and its certificates; we keep one for the old and one for the new.", "note"));
  if (data.after_approval) {
    const after = data.after_approval;
    const note = el("div", undefined, "after");
    note.append(el("p", `Approved ${after.steps} of ${after.of}. Nothing is applied. The next 30 nights with only the approved steps:`),
      el("p", after.headline));
    box.append(note);
  }
  data.steps.forEach((step, number) => {
    const card = el("article", undefined, "card step");
    const title = el("div", undefined, "title");
    title.append(el("b", `${step.day}, ${step.hour}`), el("span", `Partner ${step.partners.join(", ")}`));
    card.append(title, el("pre", step.lines.join("\n")),
      el("p", `Plan: ${step.plan}. Planned with a stand-in for AWS.`, "note"));
    if (step.problems.length) step.problems.forEach((p) => card.append(el("p", p, "error")));
    else card.append(el("p", "Checked in the plan: only these connectors change, nothing is destroyed, and the old certificate's profile stays.", "note"));
    step.ways_back.forEach((line) => card.append(el("p", line, "todo")));
    const button = el("button", step.approved ? "Approved" : "Approve");
    button.type = "button";
    button.disabled = !step.can_approve;
    button.addEventListener("click", () => approve(number));
    card.append(button);
    if (!step.approved && !step.can_approve && !step.problems.length) card.append(el("span", " Approve the earlier step first.", "note"));
    box.append(card);
  });
  const copy = el("button", "Copy the plan");
  copy.type = "button";
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(data.plan_text);
      copy.textContent = "Copied";
    } catch {
      const area = el("textarea");
      area.value = data.plan_text;
      area.readOnly = true;
      copy.after(area);
      area.select();
      copy.disabled = true;
    }
  });
  box.append(copy);
}

function render(data) {
  shown = data;
  $("headline").textContent = data.headline;
  $("always").textContent = data.choice === "none" ? "" :
    `${data.always} of these are lost on every one of the three dates: a date for our certificate cannot fix them alone.`;
  const open = [...document.querySelectorAll("#jobs details[open]")].map((d) => d.parentElement.dataset.key);
  $("jobs").replaceChildren(...data.jobs.map(jobCard));
  open.forEach((key) => { const d = document.querySelector(`#jobs [data-key="${key}"] details`); if (d) d.open = true; });
  changeSection(data);
  const proof = data.proof;
  $("proof").textContent = `${proof.checked.toLocaleString("en-US")} deliveries worked out over the four choices, each checked with OpenSSL at its own second: ${proof.agree.toLocaleString("en-US")} agree. ${proof.skipped} more are the run the clock change skips, which has no second to check.`;
  $("disagree").replaceChildren(...proof.disagree.map((d) => el("li", `Disagreement: ${d.job} ${d.local}, page says ${d.page}, OpenSSL says ${d.openssl}.`)));
  $("result").hidden = false;
}

async function check() {
  $("go").disabled = true;
  try {
    approved = 0;
    render(await ask("api/check", { choice: $("choice").value, approved }));
  } finally {
    $("go").disabled = false;
  }
}

async function approve(number) {
  const data = await ask("api/approve", { choice: shown.choice, approved: number });
  approved = data.approved;
  render(data);
}

$("ask").addEventListener("submit", (event) => {
  event.preventDefault();
  check().then(() => $("headline").scrollIntoView({ behavior: "smooth" }));
});
$("choice").addEventListener("change", () => { $("result").hidden = true; });

function reset() {
  approved = 0;
  shown = null;
  $("choice").value = "none";
  $("result").hidden = true;
  $("error").hidden = true;
  endTour();
  window.scrollTo(0, 0);
}
$("reset").addEventListener("click", reset);

async function choose(value) {
  $("choice").value = value;
  await check();
}

const into = (node) => node.scrollIntoView({ behavior: "smooth", block: "start" });
const TOUR = [
  {
    text: "Step 1 of 4. First see what happens if nobody changes anything.",
    button: "Check without a change",
    run: async () => { await choose("none"); into($("headline")); },
  },
  {
    text: "Step 2 of 4. Open the Friday 8:15 PM line. The 6:00 PM file that day still arrives: our certificate ends at 7:59 PM.",
    button: "Open the Friday line",
    run: async () => {
      if (!shown || shown.choice !== "none") await choose("none");
      const card = document.querySelector('#jobs [data-key="inventory-count"]');
      card.classList.add("marked");
      card.querySelector("details").open = true;
      into(card);
    },
  },
  {
    text: "Step 3 of 4. Switch everybody tonight. Fewer files are lost in the month, but they stop this very evening.",
    button: "Switch all tonight",
    run: async () => { await choose("tonight"); into($("headline")); },
  },
  {
    text: "Step 4 of 4. Partner by partner: read the one-word change, and until when the way back works.",
    button: "Show it and finish",
    run: async () => { await choose("partner"); into($("change")); },
  },
];
let stop = 0;

function showStop() {
  $("tour-text").textContent = TOUR[stop].text;
  $("tour-next").textContent = TOUR[stop].button;
  $("tour").hidden = false;
}
function endTour() {
  $("tour").hidden = true;
  stop = 0;
}
$("tour-start").addEventListener("click", () => { stop = 0; showStop(); });
$("tour-close").addEventListener("click", endTour);
$("tour-next").addEventListener("click", async () => {
  $("tour-next").disabled = true;
  try {
    await TOUR[stop].run();
    stop += 1;
    if (stop === TOUR.length) endTour();
    else showStop();
  } finally {
    $("tour-next").disabled = false;
  }
});

ask("api/start").then((start) => {
  $("compare").textContent = start.compare;
  $("alarm").replaceChildren(...start.alarm.map((a) => el("li", `${a.whose} certificate: ${a.days} days left`)));
  $("harmless").replaceChildren(...start.harmless.map((line) => el("li", line)));
});
