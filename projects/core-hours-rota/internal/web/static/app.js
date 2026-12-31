const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
};
const clock = (h) => `${h % 12 || 12} ${h % 24 < 12 ? "AM" : "PM"}`;
const when = (q) => (q === 0 ? "Today" : `After quarter ${q}`);

let places, sample, req, result, seq = 0;

function options(id, from, to, label) {
  $(id).replaceChildren(...Array.from({ length: to - from + 1 }, (_, i) => new Option(label(from + i), from + i)));
}

function fill() {
  $("team").replaceChildren(...places.map((p) => {
    const tr = el("tr");
    tr.append(el("th", p.name));
    for (const when of ["today", "later"]) {
      const input = el("input");
      Object.assign(input, { type: "number", min: 0, max: 500, value: req[when][p.id], inputMode: "numeric" });
      input.setAttribute("aria-label", `${p.name}, ${when === "today" ? "today" : "in a year"}`);
      input.addEventListener("change", () => {
        req[when][p.id] = Math.trunc(Number(input.value) || 0);
        update();
      });
      const td = el("td");
      td.append(input);
      tr.append(td);
    }
    return tr;
  }));
  for (const k of ["coreStart", "coreEnd", "dayStart", "dayEnd", "minPool", "quarter"]) $(k).value = req[k];
}

function drawMeetings() {
  $("meetings").replaceChildren(...result.meetings.map((m, i) => {
    const li = el("li");
    const label = el("label", `${m.name}, ${m.day} `);
    const sel = el("select");
    sel.replaceChildren(...Array.from({ length: 16 }, (_, h) => new Option(`${clock(h + 7)} Eastern`, h + 7)));
    sel.value = m.hour;
    sel.addEventListener("change", () => {
      req.meetings[i].hour = Number(sel.value);
      update();
    });
    label.append(sel);
    li.append(label, el("div", m.outside ? `${m.outside} of ${m.total} left out: ${m.who.join(", ")}` : `All ${m.total} are inside their working day.`, m.outside ? "bad" : ""));
    return li;
  }));
}

function drawCalls() {
  $("quarters").replaceChildren(...result.quarters.map((q) => {
    const tr = el("tr");
    tr.append(el("th", `${when(q.quarter)} (${q.people})`));
    for (const d of q.designs) {
      const td = el("td", d.possible ? `${d.worst} h` : "not possible", d.shifts === q.best ? "best" : "");
      if (!d.possible) td.title = d.why;
      tr.append(td);
    }
    return tr;
  }));
  const now = result.quarters[result.quarter];
  const later = result.quarters.find((q) => q.quarter > result.quarter && q.best > now.best);
  const last = result.quarters[4];
  const parts = [];
  if (!now.best) parts.push(`${when(now.quarter)} there are too few people for a rota of ${req.minPool}.`);
  else parts.push(`${when(now.quarter)}: ${now.best === 1 ? "one rota" : now.best + " shifts"}, at most ${now.designs[now.best - 1].worst} night hours per person per quarter.`);
  if (later) parts.push(`From "${when(later.quarter)}" the hires allow ${later.best} shifts.`);
  if (last.best && result.quarter < 4) parts.push(`In a year: ${last.designs[last.best - 1].worst} h.`);
  $("unlock").textContent = parts.join(" ");
  const box = $("shifts");
  box.replaceChildren();
  if (now.best) {
    const list = el("ul");
    for (const s of now.designs[now.best - 1].plan) {
      const hours = now.best === 1 ? "Around the clock" : `${clock(s.from)} to ${clock(s.to)} Eastern`;
      list.append(el("li", `${hours}: ${s.places.join(", ")}. ${s.people} people, ${s.weeks} weeks each per quarter, up to ${s.nightHours} night hours.`));
    }
    box.append(list);
  }
  const why = now.designs.filter((d) => !d.possible).map((d) => `${d.shifts === 1 ? "One rota" : d.shifts + " shifts"}: ${d.why}.`);
  if (why.length) box.append(el("p", why.join(" "), "note"));
}

function draw() {
  const { chosen, best } = result;
  $("sumToday").textContent = Object.values(req.today).reduce((a, b) => a + b, 0);
  $("sumLater").textContent = Object.values(req.later).reduce((a, b) => a + b, 0);
  $("coreSummary").textContent = `${chosen.inside} of ${chosen.total} engineers have all of ${clock(req.coreStart)} to ${clock(req.coreEnd)} Eastern inside their day, winter and summer.`;
  $("useBest").hidden = best.inside <= chosen.inside;
  $("useBest").textContent = `Use ${clock(best.start)} to ${clock(best.end)} Eastern: ${best.inside} of ${best.total} inside`;
  $("core").replaceChildren(...result.core.map((c) => {
    const tr = el("tr", undefined, c.people ? "" : "empty");
    tr.append(el("td", `${c.place} (${c.people})`), el("td", c.winter), el("td", c.summer), el("td", c.missing ? `${c.missing} h` : "none", c.missing && c.people ? "bad" : ""));
    return tr;
  }));
  drawMeetings();
  drawCalls();
  $("agreement").value = result.agreement;
}

async function update() {
  const mine = ++seq;
  $("copied").textContent = "";
  $("busy").hidden = false;
  try {
    const res = await fetch("api/plan", { method: "POST", body: JSON.stringify(req) });
    const body = await res.json();
    if (mine !== seq) return;
    $("error").hidden = res.ok;
    if (!res.ok) {
      $("error").textContent = `Not updated. ${body.field}: ${body.error}. The results below are from before.`;
      $("error").scrollIntoView({ block: "nearest" });
      return;
    }
    result = body;
    draw();
  } catch {
    $("error").hidden = false;
    $("error").textContent = "The server did not answer. Change a value to try again.";
  } finally {
    if (mine === seq) $("busy").hidden = true;
  }
}

const steps = [
  ["s-team", "24 engineers today, 72 in a year, spread from Puerto Rico to Guam. Edit any box to fit another team."],
  ["s-core", "Core hours of 11 AM to 3 PM Eastern look safe from the East Coast. Look at Hawaii and Guam in this table. Places that keep their clock all year move by an hour in July."],
  ["s-meet", "Each standing meeting says who it leaves out. Try another hour for All hands and watch the line under it."],
  ["s-call", "One rota today wakes everyone sometimes. As hires land, shifts that hand over between places become possible and night hours fall. Green marks the best choice each quarter."],
  ["s-text", "Everything above as a written agreement the team can read at any hour. Press Copy."],
];
let step = -1;

function show(n) {
  step = n;
  document.querySelectorAll(".lit").forEach((e) => e.classList.remove("lit"));
  const on = n >= 0 && n < steps.length;
  $("card").hidden = !on;
  document.body.classList.toggle("touring", on);
  if (!on) return;
  const [id, text] = steps[n];
  $(id).classList.add("lit");
  $("cardText").textContent = `${n + 1} of ${steps.length}. ${text}`;
  $("next").textContent = n === steps.length - 1 ? "Finish" : "Next";
  $(id).scrollIntoView({ block: "start" });
}

async function start() {
  for (const id of ["coreStart", "dayStart"]) options(id, 0, 23, clock);
  for (const id of ["coreEnd", "dayEnd"]) options(id, 1, 24, (h) => (h === 24 ? "midnight" : clock(h)));
  options("minPool", 3, 10, String);
  options("quarter", 0, 4, when);
  const data = await (await fetch("api/sample")).json();
  places = data.places;
  sample = data.request;
  req = structuredClone(sample);
  fill();
  for (const k of ["coreStart", "coreEnd", "dayStart", "dayEnd", "minPool", "quarter"]) {
    $(k).addEventListener("change", () => {
      req[k] = Number($(k).value);
      update();
    });
  }
  $("useBest").addEventListener("click", () => {
    req.coreStart = result.best.start;
    req.coreEnd = result.best.end;
    fill();
    update();
  });
  $("reset").addEventListener("click", () => {
    req = structuredClone(sample);
    fill();
    update();
  });
  $("copy").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText($("agreement").value);
      $("copied").textContent = "Copied.";
    } catch {
      $("agreement").select();
      $("copied").textContent = "Selected: press copy on your keyboard.";
    }
  });
  $("download").addEventListener("click", () => {
    const a = el("a");
    a.href = URL.createObjectURL(new Blob([$("agreement").value], { type: "text/plain" }));
    a.download = "how-we-work.txt";
    a.click();
    URL.revokeObjectURL(a.href);
  });
  $("tour").addEventListener("click", () => show(0));
  $("next").addEventListener("click", () => show(step + 1));
  $("close").addEventListener("click", () => show(-1));
  await update();
}
start();
