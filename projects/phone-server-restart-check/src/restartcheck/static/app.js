const $ = (id) => document.getElementById(id);
const num = (n) => Math.round(n).toLocaleString("en-US");
const usd = (n) => "$" + n.toFixed(2);
const FIRST = { at_once: "8", start: "2", dc_failure: false, rent: false };
let fleet;
let asked = 0;
let shown = false;

const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const row = (cells, tag = "td") => {
  const tr = el("tr");
  tr.append(...cells.map((c) => (c instanceof Node ? c : el(tag, c))));
  return tr;
};
const serverName = (id) => {
  const [place, n] = id.split("-");
  return place[0].toUpperCase() + place.slice(1) + " " + n;
};

function setPlan(plan) {
  $("at_once").value = plan.at_once;
  $("start").value = plan.start;
  $("dc_failure").checked = plan.dc_failure;
  $("rent").checked = plan.rent;
}

function drawWeek(work) {
  const max = Math.max(...fleet.week);
  $("week-note").textContent = `Calls started in each hour, Monday to Sunday. The tallest bar is ${num(max)} calls.` +
    (work ? " The dark part is the planned work." : "");
  $("week").replaceChildren(...fleet.week.map((calls, h) => {
    const bar = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    const height = (calls / max) * 58;
    bar.setAttribute("x", h);
    bar.setAttribute("y", 60 - height);
    bar.setAttribute("width", 0.8);
    bar.setAttribute("height", height);
    if (work && h >= work[0] && h < work[1]) bar.setAttribute("class", "work");
    return bar;
  }));
}

function verdict(r, plan) {
  const box = $("verdict");
  box.className = r.safe ? "safe" : "refused";
  const out = [el("strong", r.safe ? "Safe" : "Refused")];
  if (r.safe) {
    const took = `${r.ends}, ${Math.floor(r.minutes / 60)} h ${r.minutes % 60} min after the start.`;
    out.push(el("p", plan.dc_failure
      ? `The restarts end by ${took} Callers still find a free line if any one data center fails during the work.`
      : `All 24 servers are restarted by ${took}`));
  } else {
    const s = r.first_short;
    const why = s.failed ? `If the ${s.failed} fails: in` : "In";
    out.push(el("p", `${why} the hour from ${s.hour}, about ${num(s.turned_away)} of ${num(s.calls)} new calls ` +
      `at the ${s.place} would find no free line.`));
  }
  if (plan.rent) {
    const cost = r.server_hours
      ? `Rented cloud servers: up to ${r.rented_peak} at a time, ${r.server_hours} server hours, ${usd(r.cost)} at the list price below.`
      : "No cloud server needs renting for this plan, so it costs $0.00.";
    out.push(el("p", cost));
    if (!r.safe) out.push(el("p", `The cloud account allows ${fleet.rent_limit} more servers. That is not enough here.`));
  } else if (!r.safe) {
    out.push(el("p", "Try fewer at once, another start hour, or renting cloud servers."));
  }
  box.replaceChildren(...out);
}

function tables(r) {
  $("table-note").textContent = "Each place shows the lines it needs / the lines it has. Red means too few." +
    (r.shown_failure ? ` Shown: the ${r.shown_failure} has failed.` : "") +
    (r.shown_failure && r.rented_peak ? " Rented: servers booked for that hour, enough for whichever building fails." : "");
  const names = fleet.places.map((p) => p.name.replace(" data center", "").replace(" region", ""));
  const body = r.hours.map((h) => {
    const cells = h.places.map((c) => {
      const failed = r.shown_failure && c.lines === 0 && c.calls === 0;
      const td = el("td", failed ? "failed" : undefined, c.ok ? "" : "bad");
      if (!failed) td.append(el("span", `${num(c.needed)} /`), " ", el("span", num(c.lines)));
      if (!c.ok) td.title = `About ${num(c.turned_away)} calls find no free line`;
      return td;
    });
    return row([h.label, ...cells, String(h.rented)]);
  });
  $("hours").replaceChildren(row(["Hour from", ...names, "Rented"], "th"), ...body);
  $("batches").replaceChildren(
    row(["From", "To", "Emptying", "Servers"], "th"),
    ...r.batches.map((b) => row([b.start, b.end, `${b.drain} min`, el("td", b.servers.map(serverName).join(", "), "wrap")])),
  );
}

async function check() {
  const plan = {
    at_once: Number($("at_once").value),
    start: Number($("start").value),
    dc_failure: $("dc_failure").checked,
    rent: $("rent").checked,
  };
  const mine = ++asked;
  $("error").hidden = true;
  try {
    const res = await fetch("/api/check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(plan),
    });
    if (!res.ok) throw new Error(res.status);
    const r = await res.json();
    if (mine !== asked) return;
    shown = true;
    verdict(r, plan);
    tables(r);
    const begin = fleet.first_start + plan.start;
    drawWeek([begin, begin + r.hours.length]);
    $("result").hidden = false;
  } catch {
    if (mine !== asked) return;
    $("result").hidden = true;
    $("error").textContent = "The plan could not be checked. Press Check this plan again.";
    $("error").hidden = false;
  }
}

const TOUR = [
  ["Restarting 8 servers at once from 8 pm on Thursday. People are still on the phone.", "Check 20:00", {}],
  ["Refused: too few lines. Calls fall off later in the evening, so start one hour later.", "Start at 21:00", { start: "3" }],
  ["Safe. But what if a whole data center goes down while servers are out?", "Fail a data center", { start: "3", dc_failure: true }],
  ["Refused again. Rented cloud servers can take the calls that do not fit.", "Rent and close the tour", { start: "3", dc_failure: true, rent: true }],
];
let step = 0;

function showStep() {
  $("tour").hidden = false;
  $("tour-text").textContent = `Step ${step + 1} of ${TOUR.length}. ${TOUR[step][0]}`;
  $("tour-next").textContent = TOUR[step][1];
}

async function tourNext() {
  setPlan({ ...FIRST, ...TOUR[step][2] });
  step += 1;
  if (step < TOUR.length) showStep();
  else $("tour").hidden = true;
  await check();
  if (step < TOUR.length) $("tour").scrollIntoView({ block: "start" });
  else $("result").scrollIntoView({ block: "start" });
}

function reset() {
  asked++;
  shown = false;
  step = 0;
  setPlan(FIRST);
  $("tour").hidden = true;
  $("result").hidden = true;
  $("error").hidden = true;
  drawWeek();
  window.scrollTo(0, 0);
}

async function start() {
  const res = await fetch("/api/fleet");
  fleet = await res.json();
  for (let i = 1; i <= 24; i++) $("at_once").append(new Option(i === 1 ? "1 server" : `${i} servers`, i));
  fleet.starts.forEach((label, i) => $("start").append(new Option(label, i)));
  setPlan(FIRST);
  drawWeek();
  $("places").replaceChildren(
    row(["Place", "Servers", "Share of calls", "Lines"], "th"),
    ...fleet.places.map((p) => row([p.name, String(p.servers), `${Math.round(p.share * 100)} %`, num(p.servers * fleet.lines_per_server)])),
  );
  $("rent-note").textContent = `Renting moves just enough calls to the cloud region and adds up to ${fleet.rent_limit} servers there. ` +
    "A server is paid for each clock hour in which it is needed. With the data center box ticked, " +
    "enough are booked to cover whichever building fails.";
  const link = el("a", "public price list");
  link.href = fleet.price.url;
  $("price-note").replaceChildren(
    `Price: $${fleet.price.per_hour} per server hour, ${fleet.price.name}, from the provider's `,
    link,
    `, read ${fleet.price.read}. Traffic and software licences are not counted. That one such server carries ` +
    `${fleet.lines_per_server} calls, and that a restart takes ${fleet.restart_minutes} minutes, are made-up assumptions.`,
  );
  $("plan").addEventListener("submit", async (e) => {
    e.preventDefault();
    await check();
    $("result").scrollIntoView({ block: "nearest" });
  });
  $("plan").addEventListener("change", () => shown && check());
  $("tour-start").addEventListener("click", () => {
    reset();
    showStep();
  });
  $("tour-next").addEventListener("click", tourNext);
  $("reset").addEventListener("click", reset);
}

start().catch(() => {
  $("error").textContent = "The page could not load its data. Reload to try again.";
  $("error").hidden = false;
});
