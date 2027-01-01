"use strict";
const $ = (id) => document.getElementById(id);
const FIELDS = ["country", "min_share", "topic", "max_fee", "rival", "min_adults", "looking_for"];
const STEPS = [
  ["understood", "1 of 4: check what the page understood from the brief."],
  ["max_fee", "2 of 4: change “Most we pay for one post”, for example to 9000, then click elsewhere."],
  ["changes", "3 of 4: see who came in, who went out and why."],
  ["leftOut", "4 of 4: the biggest name left out, with the condition that put them out."],
];
let info, shown, step, latest = 0;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
const number = (n) => n.toLocaleString("en-US");

function options(select, entries, none) {
  select.replaceChildren();
  if (none) select.add(new Option(none, ""));
  for (const [value, label] of entries) select.add(new Option(label, value));
}

function fillSample() {
  $("brief").value = info.samples.find((s) => s.id === $("sample").value).brief;
  count();
}
function count() {
  $("left").textContent = `${$("brief").value.length} of ${info.limits.brief} characters`;
}

function conditions() {
  const value = (id) => $(id).value.trim();
  const whole = (id, max) => Math.min(max, Math.max(0, Math.round(Number(value(id)) || 0)));
  const country = value("country") || null;
  return {
    country,
    min_share: country ? whole("min_share", 90) : 0,
    topic: value("topic") || null,
    max_fee: value("max_fee") === "" ? null : whole("max_fee", 1000000),
    rival: value("rival") || null,
    leave_out: [...$("leave_out").querySelectorAll("input:checked")].map((box) => box.value),
    min_adults: whole("min_adults", 95),
    looking_for: $("looking_for").value,
  };
}

function showConditions(data) {
  const c = data.conditions;
  for (const id of FIELDS) $(id).value = c[id] ?? "";
  for (const box of $("leave_out").querySelectorAll("input")) box.checked = c.leave_out.includes(box.value);
  $("min_share").disabled = !c.country;
  $("min_share").title = c.country ? "" : "Pick an audience country first.";
  $("shareNote").hidden = Boolean(c.country);
  const who = {
    recorded: "Read from your brief: recorded answers of a Claude model (this is one of the three samples, unchanged).",
    model: "Read from your brief by a language model just now, then checked by code.",
    rules: "Read from your brief by plain rules, not a model, because this is not an unchanged sample.",
    you: "Set by you. The brief is not read again until you press Find ten creators.",
  }[data.read_by];
  $("readBy").textContent = data.note ? `${data.note} ${who}` : who;
}

function fact(list, name, value) {
  const pair = el("div");
  pair.append(el("dt", name), el("dd", value));
  list.append(pair);
}

function showResult(data) {
  const c = data.conditions;
  const came = new Set((data.changes?.came_in ?? []).map((x) => x.handle));
  $("h-ten").textContent = data.ten.length === 10 ? "Ten to ask" : data.ten.length ? `Only ${data.ten.length} to ask` : "Nobody passes";
  $("summary").textContent = data.passed
    ? `${number(data.passed)} of ${number(data.total)} creators pass every condition. Conditions decide who is in; `
      + `${data.ranked_by === "meaning" ? "the meaning of their posts" : "the words in their posts"} decides the order.`
    : `None of the ${number(data.total)} creators passes every condition. Loosen one above.`;
  $("ten").replaceChildren(...data.ten.map((r) => {
    const item = el("li", undefined, came.has(r.handle) ? "new" : "");
    const body = el("div");
    const figures = el("dl");
    fact(figures, "Followers", number(r.followers));
    if (c.country) fact(figures, `In ${info.options.countries[c.country]}`, `${r.share}%`);
    fact(figures, "Fee per post", `$${number(r.fee)}`);
    fact(figures, "Typical views", number(r.typical_views));
    fact(figures, "Adults", `${r.adults}%`);
    fact(figures, "Earlier paid posts", String(r.paid_count));
    if (r.paid_rate !== null) fact(figures, "Likes and comments per view, paid", `${r.paid_rate}%`);
    if (r.closeness !== null) fact(figures, "Closeness to your brief, of 100", String(r.closeness));
    const quote = el("blockquote");
    quote.append(el("span", `“${r.post.text}”`),
      el("small", `Closest post, ${r.post.days_ago} day${r.post.days_ago === 1 ? "" : "s"} ago: ${number(r.post.views)} views, ${number(r.post.likes)} likes`));
    body.append(el("b", r.handle + (came.has(r.handle) ? " (new)" : "")), el("p", r.reason, "reason"), figures, quote);
    item.append(el("span", String(r.place), "place"), body);
    return item;
  }));

  const left = data.left_out;
  $("leftOut").hidden = !left;
  if (left) {
    $("leftWho").textContent = `${left.handle}, ${number(left.followers)} followers`
      + (c.topic ? `, the most followed ${c.topic.toLowerCase()} creator that a condition put out` : "");
    $("leftWhy").replaceChildren(...left.why.map((why) => el("li", why)));
  }

  const changes = data.changes;
  $("changes").hidden = !changes;
  if (changes) {
    const nothing = !changes.came_in.length && !changes.went_out.length;
    $("same").hidden = !nothing;
    for (const [list, title, rows, name] of [["cameIn", "inTitle", changes.came_in, "Came in"],
      ["wentOut", "outTitle", changes.went_out, "Went out"]]) {
      $(title).textContent = nothing ? "" : `${name} (${rows.length})`;
      $(list).replaceChildren(...rows.map((x) => {
        const item = el("li");
        item.append(el("b", x.handle + " "), el("span", x.why));
        return item;
      }));
    }
  }
}

async function run(body) {
  const mine = ++latest;
  $("go").disabled = true;
  $("error").hidden = true;
  try {
    const response = await fetch("/api/find", {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
    if (!response.ok) throw new Error((await response.json().catch(() => ({}))).detail);
    const data = await response.json();
    if (mine !== latest) return false;
    shown = data.conditions;
    showConditions(data);
    showResult(data);
    $("out").hidden = false;
    $("reset").hidden = false;
    return true;
  } catch (error) {
    if (mine === latest) {
      $("error").textContent = error.message === "Write a brief first." ? error.message
        : "That did not work. Check the numbers and the brief, then try again.";
      $("error").hidden = false;
    }
    return false;
  } finally {
    if (mine === latest) $("go").disabled = false;
  }
}

function tour(at) {
  step = at;
  document.querySelectorAll(".here").forEach((n) => n.classList.remove("here"));
  $("tour").hidden = at >= STEPS.length;
  if (at >= STEPS.length) return;
  const [target, text] = STEPS[at];
  $("tourText").textContent = target === "changes" && $("changes").hidden
    ? "3 of 4: change a condition above, and who came in and who went out shows here." : text;
  $("tourNext").textContent = at === STEPS.length - 1 ? "Close" : "Next";
  if (at > 0) {
    $(target).classList.add("here");
    $(target).scrollIntoView({ block: "center" });
  }
}

function reset() {
  $("reset").hidden = true;
  latest++;
  shown = undefined;
  $("go").disabled = false;
  $("out").hidden = true;
  $("error").hidden = true;
  $("sample").selectedIndex = 0;
  fillSample();
  scrollTo(0, 0);
}

async function begin() {
  info = await (await fetch("/api/start")).json();
  $("count").textContent = number(info.creators);
  options($("sample"), info.samples.map((s) => [s.id, s.name]));
  options($("country"), Object.entries(info.options.countries), "any country");
  options($("topic"), info.options.topics.map((t) => [t, t]), "any topic");
  options($("rival"), info.options.rivals.map((r) => [r, r]), "nobody left out for this");
  $("brief").maxLength = info.limits.brief;
  $("looking_for").maxLength = info.limits.looking_for;
  for (const flag of info.options.leave_out) {
    const label = el("label");
    const box = el("input");
    box.type = "checkbox";
    box.value = flag;
    label.append(box, flag);
    $("leave_out").append(label);
  }
  $("method").textContent = info.ranked_by === "meaning"
    ? "A small open language model turns each post, and your “posts should be about” line, into a list of numbers. "
      + "Posts whose numbers point the same way mean similar things. A creator is placed by their three closest posts."
    : "The language model is not loaded here, so posts are matched by the words they share with your brief. "
      + "A creator is placed by their three best matching posts.";
  const m = info.measure;
  if (m) {
    $("measure").textContent = `Test on ${m.briefs} made-up briefs, each with its fitting creators listed before the ranking was `
      + `built: on average ${m.meaning} of the ten fit, against ${m.followers} when the same creators are sorted by followers `
      + `(at most ${m.possible} could).`;
  }
  $("query").textContent = info.query;
  $("sample").addEventListener("change", () => { shown = undefined; $("out").hidden = true; fillSample(); });
  $("brief").addEventListener("input", count);
  $("reset").addEventListener("click", reset);
  $("tourNext").addEventListener("click", () => tour(step + 1));
  $("form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const first = !shown;
    if (await run({ brief: $("brief").value, previous: shown ?? null }) && first) tour(0);
  });
  $("understood").addEventListener("change", () => {
    run({ brief: $("brief").value || "-", conditions: conditions(), previous: shown });
  });
  fillSample();
}
begin();
