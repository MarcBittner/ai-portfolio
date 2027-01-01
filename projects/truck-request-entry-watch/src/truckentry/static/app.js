const $ = (id) => document.getElementById(id);
const first = () => ({ show: null, decisions: [], later: false });
let state = first();
let last = null;
let turn = 0;

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "onclick") node.onclick = v;
    else node.setAttribute(k, v);
  }
  node.append(...children.filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}

const rule = () => ({
  value_limit: Number($("limit").value),
  check_per_100: Number($("check").value),
  confirm: [...document.querySelectorAll("#confirm input:checked")].map((i) => i.value),
});

async function refresh() {
  const mine = ++turn;
  $("later").disabled = true;
  if (state.later) $("later").textContent = "Running six weeks…";
  $("error").hidden = true;
  try {
    const response = await fetch("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ rule: rule(), ...state }),
    });
    const body = await response.json();
    if (!response.ok) {
      throw new Error(typeof body.detail === "string" ? body.detail : "That could not be read.");
    }
    if (mine !== turn) return true;
    last = body;
    draw(body);
    return true;
  } catch (error) {
    if (mine === turn) {
      $("error").textContent = error.message;
      $("error").hidden = false;
      $("error").scrollIntoView({ block: "center" });
    }
    return false;
  } finally {
    if (mine === turn) {
      $("later").disabled = false;
      $("later").textContent = "Run 144 new requests (6 more weeks)";
    }
  }
}

function page(svg, doc) {
  const NS = "http://www.w3.org/2000/svg";
  svg.setAttribute("viewBox", `30 30 ${doc.width - 60} ${doc.height - 30}`);
  svg.replaceChildren();
  const add = (tag, attrs, text) => {
    const node = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    if (text) node.textContent = text;
    svg.append(node);
  };
  for (const [x0, top, x1, bottom] of doc.marks) add("rect", { x: x0, y: top, width: x1 - x0, height: bottom - top });
  for (const [text, x0, top, x1] of doc.words) {
    add("text", { x: x0, y: top + 8, textLength: x1 - x0, lengthAdjust: "spacingAndGlyphs" }, text);
  }
}

function table(head, rows) {
  return el("div", { class: "scroll" }, el("table", {},
    el("thead", {}, el("tr", {}, ...head.map((h) => el("th", {}, h)))),
    el("tbody", {}, ...rows)));
}

function decide(id, field, value) {
  state.decisions = state.decisions.filter((d) => !(d.id === id && d.field === field));
  state.decisions.push({ id, field, value: String(value) });
  refresh().then((ok) => {
    // A refused answer must not stay behind and block every later call.
    if (!ok) state.decisions = state.decisions.filter((d) => !(d.id === id && d.field === field));
  });
}

function question(doc, reason) {
  const chosen = state.decisions.find((d) => d.id === doc.id && d.field === reason.field);
  const input = el("input", { maxlength: "40", "aria-label": `${reason.name}, your answer` });
  const buttons = reason.options.map((o) =>
    el("button", { type: "button", onclick: () => decide(doc.id, reason.field, o.value) }, `Enter ${o.label}`));
  const typed = reason.options.length ? [] : [input,
    el("button", { type: "button", onclick: () => decide(doc.id, reason.field, input.value) }, "Enter it")];
  return el("div", {},
    el("h3", {}, reason.name),
    ...reason.why.map((w) => el("p", {}, w)),
    el("p", {}, el("b", {}, reason.question)),
    el("div", { class: "choices" }, ...buttons, ...typed),
    chosen && el("p", { class: "small" }, "Your answer is noted. Answer the other questions too."));
}

function outcome(doc) {
  if (!doc.entry) {
    return el("div", { class: "card person" },
      el("h2", {}, "Sent to a person"),
      el("p", { class: "small" }, "The place in question is marked yellow on the request, where the request has one."),
      ...doc.reasons.map((r) => question(doc, r)));
  }
  const wrong = doc.entry.some((row) => row.right !== null);
  const title = doc.decided ? "Entered after your decision" : wrong ? "Entered alone, and wrong" : "Entered alone by the agent";
  return el("div", { class: `card ${wrong ? "wrong" : "entered"}` },
    el("h2", {}, title),
    el("p", { class: "small" }, "Read back from the insurer's system:"),
    table(["Field", "Saved"], doc.entry.map((row) => el("tr", {},
      el("td", {}, row.name),
      el("td", row.right === null ? {} : { class: "miss" },
        row.value || "(empty)", row.right === null ? null : el("div", {}, `Right: ${row.right}`))))),
    doc.note && el("p", {}, doc.note),
    doc.decided && el("p", { class: "small" }, "Your answer now counts as one more past request with a known answer."));
}

const plural = (n, word, many = `${word}s`) => `${n} ${n === 1 ? word : many}`;

function later(report) {
  const box = $("later-out");
  box.hidden = !report;
  if (!report) return;
  const n = report.noticed;
  const sys = report.system;
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", "The first request on the new form");
  page(svg, report.changed_page);
  const head = n
    ? [el("h2", {}, `Broker ${n.broker} changed its form. Noticed at ${n.id}, ${n.received}.`),
      el("p", {}, `It was request number ${n.nth} on the new form, noticed by ${n.how === "random check" ? "a person's random check" : "the broker's figures"}. `,
        el("b", {}, `${plural(n.wrong_before, "wrong entry", "wrong entries")} went in before that.`)),
      el("p", {}, `Broker ${n.broker}'s last 10 requests: ${n.figures.same_day} start on the day they were sent (before: ${n.usual.same_day}). ` +
        `Form labels still in their known places: ${Math.round(100 * n.figures.likeness)}% (before: ${Math.round(100 * n.usual.likeness)}%).`),
      el("p", { class: "small" }, "A broker is stopped when a person's check finds a wrong entry, when 6 or more of its last 10 requests start on the day sent, or when, over those 10, under 85% of the labels are in their known places.")]
    : [el("h2", {}, "The changed form was not noticed in six weeks."),
      el("p", {}, "That follows from the rule you set.")];
  box.replaceChildren(
    el("div", { class: "card stop" }, ...head,
      el("p", {}, "The date signed now stands where the start date stood. It is a real date, so every check on the single request passes.")),
    el("div", { class: "two" },
      el("div", { class: "paper" }, svg, el("p", { class: "small" },
        `${report.changed_page.id}, the first request on the new form. Marked: what is read as the start date. On this page ${report.changed_page.likeness}% of the labels are in their known places. `,
        el("a", { href: `/api/documents/${report.changed_page.id}.pdf`, target: "_blank", rel: "noopener" }, "Open the PDF"))),
      el("div", {},
        el("h3", {}, "Only that broker is stopped"),
        table(["Broker", "Now", "Entered alone", "To a person"], Object.entries(report.brokers).map(([b, s]) =>
          el("tr", {}, el("td", {}, b), el("td", s.stopped ? { class: "miss" } : {}, s.stopped ? "stopped" : "going on"),
            el("td", {}, String(s.alone)), el("td", {}, String(s.person))))),
        report.to_correct.length ? el("h3", {}, "Entries since the change, to correct") : null,
        report.to_correct.length ? table(["Request", "Start date entered", "Sent"], report.to_correct.map((r) =>
          el("tr", {}, el("td", {}, el("a", { href: `/api/documents/${r.id}.pdf`, target: "_blank", rel: "noopener" }, r.id)),
            el("td", {}, r.entered), el("td", {}, r.received)))) : null,
        el("h3", {}, "The insurer's system"),
        el("p", {}, `${report.requests} requests arrived. ${plural(sys.entries, "entry", "entries")} saved, ${sys.duplicates} double. ` +
          `${plural(sys.late, "answer")} came too late, and the agent read back before sending again. ` +
          `${plural(sys.resends, "request")} sent twice made no second entry. ${sys.corrections} corrected ones changed the entry and both versions are kept.`),
        el("p", { class: "small" }, `The random check looked at ${plural(report.checked, "entry", "entries")}. ${report.slips_found ? `It also found ${plural(report.slips_found, "broker slip")}.` : ""}`))));
}

function draw(body) {
  const f = body.figures;
  $("f-alone").textContent = f.alone;
  $("f-person").textContent = f.person;
  $("f-wrong").textContent = f.wrong;
  $("f-hours").textContent = f.hours;
  $("f-hours-label").textContent = `staff hours for the ${f.cases} (all by hand: ${f.hours_by_hand})`;
  $("basis").textContent = `Counted over ${f.cases} past requests` +
    (f.added ? `, ${f.added} of them added by your decisions` : "") +
    ". Made-up times: 10 minutes for each request a person handles, 4 minutes for each re-check. The figure entered wrongly counts every wrong entry, before any re-check.";
  const b = body.bound;
  $("bound").textContent = `${b.wrong} wrong in ${b.seen} entered alone. With 95 of 100 certainty, as many as ${b.at_most} of 100 could be wrong. ` +
    `Even none wrong in ${b.seen} would only show no more than ${b.if_none} of 100. The insurer's limit is ${b.limit} of 100 (made up): ` +
    (b.more ? `${b.more} more entries must be seen, none of them wrong, before it can be promised.` : "it can be promised.");

  const doc = body.shown;
  const select = $("show");
  const option = (r) => el("option", { value: r.id }, r.label);
  select.replaceChildren(
    el("optgroup", { label: "Examples" }, ...body.examples.map((r) => option({ id: r.id, label: `${r.label} (request ${r.id})` }))),
    el("optgroup", { label: "All past requests" }, ...body.requests.map(option)));
  const chosen = [...select.options].find((o) => o.value === doc.id);
  if (chosen) chosen.selected = true;
  page($("page"), doc);
  $("pdf").href = `/api/documents/${doc.id}.pdf`;
  $("how-read").textContent = doc.letter
    ? `A free letter, read once by a Claude model while this was built: a recorded answer. Of the ${body.letters.past} past letters it read ${body.letters.misread ? `${body.letters.misread} wrongly` : "every one as written"}.`
    : "A fixed form, read by the known places in the PDF.";
  $("outcome").replaceChildren(outcome(doc));
  later(body.later);
}

const TOUR = [
  { text: "1 of 4. The insurer asks for the vehicle number to match its own records. Watch the four figures.", spot: "confirm", button: "Tick it",
    act: () => { document.querySelector('#confirm input[value="vin"]').checked = true; return refresh(); } },
  { text: "2 of 4. Next, a request whose wrong vehicle number still passes the check digit. Under your rule it waits for a person.", spot: "outcome", button: "Show it",
    act: () => { state.show = last.examples[1].id; return refresh(); } },
  { text: "3 of 4. Now run six more weeks of requests under your rule.", spot: "later", button: "Run them",
    act: () => { state.later = true; return refresh(); } },
  { text: "4 of 4. One broker changed its form. See when it was noticed and what has to be corrected. Then try a random check of 0 or 20.", spot: "later-out", button: "Close" },
];
let step = -1;

function tour(to) {
  document.querySelectorAll(".spot").forEach((n) => n.classList.remove("spot"));
  step = to;
  $("tour").hidden = to < 0;
  document.body.classList.toggle("touring", to >= 0);
  if (to < 0) return;
  $("tour-text").textContent = TOUR[to].text;
  $("tour-next").textContent = TOUR[to].button;
  const target = $(TOUR[to].spot);
  target.classList.add("spot");
  if (to > 0) target.scrollIntoView({ block: "start" });
}

$("tour-start").onclick = () => tour(0);
$("tour-next").onclick = async () => {
  const now = TOUR[step];
  if (!now.act) return tour(-1);
  $("tour-next").disabled = true;
  await now.act();
  $("tour-next").disabled = false;
  tour(step + 1);
};
$("rule").onchange = () => refresh();
$("rule").onsubmit = (event) => event.preventDefault();
$("later").onclick = async () => {
  state.later = true;
  const ok = await refresh();
  if (ok) $("later-out").scrollIntoView({ behavior: "smooth" });
};
$("show").onchange = () => { state.show = $("show").value; refresh(); };
$("reset").onclick = () => {
  state = first();
  $("rule").reset();
  tour(-1);
  window.scrollTo(0, 0);
  refresh();
};
$("rule").reset();
refresh();
