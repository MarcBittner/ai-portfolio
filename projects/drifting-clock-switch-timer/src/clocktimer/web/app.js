"use strict";
const $ = (id) => document.getElementById(id);
let first = null;   // what is known at 8:12
let result = null;  // the last press
let player = 0;

const clockOf = (t) => {
  const m = Math.floor(t / 60);
  return `8:${String(m).padStart(2, "0")}`;
};
const count = (n) => `${n.toLocaleString("en")} ${n === 1 ? "frame" : "frames"}`;
const chosen = () => document.querySelector("input[name=when]:checked").value;
const choiceOf = (id) => first.choices.find((c) => c.id === id);
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};

function drawChart() {
  const svg = $("chart");
  const W = svg.clientWidth || 600, H = 230, L = 24, R = 8, T = 30, B = 22;
  const t0 = first.loss, t1 = first.end, top = 26;
  const x = (t) => L + (Math.max(t, t0) - t0) / (t1 - t0) * (W - L - R);
  const y = (v) => H - B - Math.min(Math.abs(v), top) / top * (H - T - B);
  const path = (points) => points.map(([t, v], i) => `${i ? "L" : "M"}${x(t).toFixed(1)},${y(v).toFixed(1)}`).join("");
  const shown = result && result.switched ? result : null;
  const measured = shown ? shown.measured : first.readings;
  const band = path(first.band.map(([t, , hi]) => [t, hi])) +
    path(first.band.map(([t, lo]) => [t, lo]).reverse()).replace("M", "L") + "Z";
  let out = "";
  for (const v of [0, 10, 20]) {
    out += `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="#e3e7eb"/><text x="${L - 4}" y="${y(v) + 4}" text-anchor="end">${v}</text>`;
  }
  out += `<path d="${band}" fill="#f2c46d" opacity=".75"/>`;
  out += `<line x1="${L}" x2="${W - R}" y1="${y(first.limit_ms)}" y2="${y(first.limit_ms)}" stroke="#b3261e" stroke-width="2"/>`;
  out += `<text x="${L + 4}" y="${y(first.limit_ms) - 4}">limit ${first.limit_ms} ms</text>`;
  out += `<path d="${path(measured.filter(([t]) => t >= t0))}" fill="none" stroke="#17202a" stroke-width="2.5"/>`;
  const pick = chosen();
  first.choices.forEach((c) => {
    const on = c.id === pick;
    const anchor = c.id === "halftime" ? "end" : "middle";
    out += `<line x1="${x(c.t)}" x2="${x(c.t)}" y1="${T - 6}" y2="${H - B}" stroke="${on ? "#0a5bd3" : "#8a95a1"}" stroke-width="${on ? 3 : 1}" stroke-dasharray="${shown && shown.when === c.id ? "none" : "4 3"}"/>`;
    out += `<text x="${x(c.t)}" y="${T - 12}" text-anchor="${anchor}" class="${on ? "strong" : ""}">${c.id === "break" ? "break" : c.label.toLowerCase()}</text>`;
  });
  const safe = x(first.last_safe_s);
  out += `<path d="M${safe},${H - B} l-6,-10 h12 z" fill="#b3261e"/><text x="${safe - 9}" y="${H - B - 4}" text-anchor="end" class="strong">last safe minute ${first.last_safe.replace(" PM", "")}</text>`;
  for (const t of [first.loss, first.now, first.choices[1].t, first.end]) {
    const anchor = t === first.loss ? "start" : t === first.end ? "end" : "middle";
    out += `<text x="${x(t)}" y="${H - 6}" text-anchor="${anchor}">${clockOf(t)}</text>`;
  }
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.innerHTML = out;
}

function paint(base64) {
  const bytes = atob(base64), canvas = $("picture"), context = canvas.getContext("2d");
  const image = context.createImageData(canvas.width, canvas.height);
  for (let i = 0; i < bytes.length; i++) {
    const v = bytes.charCodeAt(i);
    image.data.set([v, v, v, 255], i * 4);
  }
  context.putImageData(image, 0, 0);
}

// The screen holds each picture; slowest around the switch so that the numbers can be read.
function play(clip) {
  clearTimeout(player);
  let i = 0;
  const step = () => {
    paint(clip.frames[i]);
    const at = i - clip.switch;
    const from = at < 0 ? "main" : "backup";
    const frozen = clip.held && at < 0;
    $("caption").textContent = frozen
      ? `Main, standing still since ${result.seen_from}: frame ${clip.numbers[i]}`
      : `Frame ${clip.numbers[i]} from ${from}${at === 0 ? ", the first after the switch" : ""}, shown slowed down`;
    i += 1;
    if (i < clip.frames.length) {
      let wait = Math.abs(at) < 6 ? 600 : 110;
      if (frozen) wait = i === clip.switch ? 2500 : 30;
      player = setTimeout(step, wait);
    }
  };
  step();
}

function showStill() {
  clearTimeout(player);
  paint(first.picture.frame);
  $("caption").textContent = `Main feed at 8:12 PM, frame ${first.picture.number}. Each frame has its number burned in.`;
}

function showResult() {
  const r = result, s = $("sentence");
  s.textContent = r.sentence;
  s.className = "sentence " + (r.switched && !r.missing && !r.twice ? "good" : "bad");
  const clean = r.switched && !r.missing && !r.twice;
  $("aside").textContent = clean && r.when !== "halftime"
    ? "Switching now and at the break both come out clean. A break is still kinder: if the switch surprises you, no play is hurt."
    : `The last safe minute was ${first.last_safe}.`;
  $("after").hidden = !r.switched;
  $("how").hidden = !r.switched;
  $("checks").replaceChildren(...r.checks.map((c) => el("li", `${c.ok ? "✓" : "✗"} ${c.name}`)));
  if (!r.switched) return;
  const gap = r.longest_gap_ms > 1000
    ? `${Math.floor(r.longest_gap_ms / 60000)} min ${Math.round(r.longest_gap_ms / 1000) % 60} s`
    : `${r.longest_gap_ms.toFixed(1)} ms (a normal gap is 16.7 ms)`;
  const facts = [
    `Frames in: ${r.went_in.toLocaleString("en")}. Out: ${r.came_out.toLocaleString("en")}. Missing: ${r.missing.toLocaleString("en")}. Twice: ${r.twice}.`,
    `Longest gap between two frames: ${gap}.`,
    `Clock error at the switch: ${r.error_ms} ms of ${first.limit_ms} ms allowed.`,
  ];
  if (clean) facts.push(`Going over at once, without easing the delay back, would have held one frame ${r.gap_at_once_ms.toFixed(1)} ms.`);
  $("facts").replaceChildren(...facts.map((f) => el("li", f)));
  $("report").textContent = r.report.join("\n");
  $("copied").textContent = "";
  $("stamps").textContent = clean
    ? `Joined by the stamps instead of the time code, this switch would have shown ${count(r.by_stamps.twice)} twice and lost ${count(r.by_stamps.missing)}.`
    : "";
  const q = r.order.request;
  $("order").textContent = `${q.method} ${q.path}\n${JSON.stringify(q.body, null, 1)}\nanswer: ${r.order.response.status}\nactive afterwards: sender ${r.order.active.sender_id === q.body.sender_id ? "is the backup" : "is not the backup"}`;
  $("replay").hidden = false;
  play(r.clip);
}

function showWaiting() {
  const c = choiceOf(chosen()), s = $("sentence");
  s.className = "sentence stale";
  s.textContent = `Press the button to switch at ${c.clock}.`;
  $("aside").textContent = `Forecast from readings up to 8:12: viewers see it between ${first.early_clock.replace(" PM", "")} and ${first.late_clock}. Last safe minute: ${first.last_safe}.`;
}

function choiceChanged() {
  result = null;
  $("after").hidden = true;
  $("how").hidden = true;
  $("replay").hidden = true;
  showWaiting();
  showStill();
  drawChart();
}

function showCount() {
  const c = first.count, m = c.mistakes, worst = c.fools_it_most;
  $("count").textContent = `On ${c.scored_on} made-up evenings the rules had not seen (they were chosen on ${c.rules_set_on} others): viewers lost frames although a clean switch was possible ${m.lost_although_possible} times; a switch was called without need ${m.switch_without_need} times. ` +
    (worst.kind ? `What still fools them most: ${worst.kind}. ` : "Nothing fooled them in this set. ") +
    `The rules: when three readings in a row are off by more than ${c.rules.alarm_ms} ms, wait at least ${c.rules.wait_min} minutes for the clock to come back, then switch at the last break before the forecast limit; with no break in time, switch ${c.rules.lead_min} ${c.rules.lead_min === 1 ? "minute" : "minutes"} before it. Counted on ${c.built}. Made-up evenings say nothing about a real plant.`;
  const head = el("tr");
  head.append(el("th", "Kind of evening (20 scored)"), el("th", "Lost, though avoidable"), el("th", "Switched without need"));
  $("kinds").replaceChildren(head, ...Object.entries(c.by_kind).map(([kind, v]) => {
    const row = el("tr");
    row.append(el("td", kind), el("td", String(v.lost_although_possible)), el("td", String(v.switch_without_need)));
    return row;
  }));
}

async function press() {
  const go = $("go");
  go.disabled = true;
  go.textContent = "Switching and counting";
  try {
    const answer = await fetch("/api/switch", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ when: chosen() }),
    });
    if (!answer.ok) throw new Error(String(answer.status));
    result = await answer.json();
    showResult();
    drawChart();
    if (matchMedia("(max-width: 899px)").matches) $("sentence").scrollIntoView({ behavior: "smooth" });
  } catch (error) {
    $("sentence").className = "sentence bad";
    $("sentence").textContent = "The run did not come back. Press the button again.";
  } finally {
    go.disabled = false;
    go.textContent = "Switch and count the frames";
  }
}

const STEPS = [
  ["#timeline", "The black line is how far main's clock was off up to 8:12. The orange range is where it is heading. At the red limit viewers see it."],
  ["#choices", "Pick when to switch. The next break is picked for you. Half time comes after the last safe minute: try it."],
  ["#go", "Press this button. Both feeds are built as packets, switched, and the frames that come out are counted."],
  ["#sentence", "Read the result here. After a run, Copy the report gives you the short version to send on."],
];
let step = -1;
function tour(n) {
  document.querySelector(".pointed")?.classList.remove("pointed");
  step = n;
  $("card").hidden = n < 0;
  if (n < 0) return;
  const target = document.querySelector(STEPS[n][0]);
  target.classList.add("pointed");
  target.scrollIntoView({ block: "center" });
  $("card-text").textContent = `${n + 1} of ${STEPS.length}. ${STEPS[n][1]}`;
  $("next").textContent = n === STEPS.length - 1 ? "Done" : "Next";
  $("close").hidden = n === STEPS.length - 1;
}

function reset() {
  document.querySelector(`input[value=${first.default}]`).checked = true;
  document.querySelectorAll("details").forEach((d) => { d.open = false; });
  tour(-1);
  choiceChanged();
  window.scrollTo(0, 0);
}

async function start() {
  try {
    first = await (await fetch("/api/evening")).json();
  } catch (error) {
    $("sentence").textContent = "The evening did not load. Reload the page.";
    return;
  }
  for (const c of first.choices) {
    const label = el("label", undefined, "choice");
    const input = el("input");
    Object.assign(input, { type: "radio", name: "when", value: c.id, checked: c.id === first.default });
    input.addEventListener("change", choiceChanged);
    const name = el("b");
    name.append(input, c.label);
    label.append(name, el("small", `${c.clock.replace(" PM", "")}, ${c.detail}`));
    $("choices").append(label);
  }
  showCount();
  showWaiting();
  showStill();
  drawChart();
  $("go").addEventListener("click", press);
  $("replay").addEventListener("click", () => play(result.clip));
  $("reset").addEventListener("click", reset);
  $("tour").addEventListener("click", () => tour(0));
  $("next").addEventListener("click", () => tour(step + 1 < STEPS.length ? step + 1 : -1));
  $("close").addEventListener("click", () => tour(-1));
  $("copy").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText($("report").textContent);
      $("copied").textContent = "Copied. Nothing was sent.";
    } catch (error) {
      const range = document.createRange();
      range.selectNodeContents($("report"));
      window.getSelection().removeAllRanges();
      window.getSelection().addRange(range);
      $("copied").textContent = "The text is marked: copy it with your keyboard or menu.";
    }
  });
  window.addEventListener("resize", drawChart);
}
start();
