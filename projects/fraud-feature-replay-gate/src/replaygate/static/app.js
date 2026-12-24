const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
};
const money = (x) => (Math.round(x) < 0 ? "-$" : "$") + Math.abs(Math.round(x)).toLocaleString("en-US");
const count = (x) => x.toLocaleString("en-US");
const plural = (n, word) => `${count(n)} ${word}${n === 1 ? "" : "s"}`;

let setup, result, shown, turn = 0;
const KEY = "replay-gate";

const settings = () => ({ sql: $("sql").value, approve: Number($("approve").value), window: $("window").value });
const same = (a, b) => a && b && a.sql.trim() === b.sql.trim() && a.approve === b.approve && a.window === b.window;

function save() {
  try { sessionStorage.setItem(KEY, JSON.stringify(settings())); } catch { /* private mode: the page works, a reload starts over */ }
}

function apply(s) {
  $("sql").value = s.sql;
  $("approve").value = s.approve;
  $("window").value = s.window;
  mark();
}

const first = () => ({ sql: setup.presets[0].sql, approve: 96, window: "settled" });

function mark() {
  const sql = $("sql").value.trim();
  for (const b of $("presets").children) b.setAttribute("aria-pressed", b.dataset.sql.trim() === sql);
  const p = setup.presets.find((x) => x.sql.trim() === sql);
  $("about").textContent = p ? p.note : "Your own version.";
  how();
  if (result) draw();
}

function how() {
  const w = setup.windows.find((x) => x.id === $("window").value);
  const lines = [
    `Both models train on orders from ${w.train}. The test weeks start ${setup.label_wait} days later, because chargebacks need that long to arrive.`,
    "Both approve the same share of orders, so less loss cannot come from declining more.",
    `Declined orders have no outcome. The live model lets ${setup.holdout * 100}% of them through at random, and each of those counts for ${1 / setup.holdout}.`,
    "Loss is the amount of approved orders that came back as a fraud chargeback. Margin, fees and won disputes are left out.",
    "The 95% range redraws whole delivery addresses, because orders to one address are often one fraud ring and not separate evidence.",
    `The sample warehouse was last loaded on ${setup.loaded_until}.`,
  ];
  $("how").replaceChildren(...lines.map((t) => el("li", "", t)));
}

function bar(cls, label, value, max) {
  const b = el("div", `bar ${cls}`);
  const top = el("div");
  top.append(el("span", "", label), el("strong", "", value === null ? "not replayed yet" : money(value)));
  b.append(top);
  const track = el("i"), fill = el("b");
  fill.style.width = `${value === null ? 0 : (100 * value) / max}%`;
  if (value !== null) track.append(fill);
  b.append(track);
  return b;
}

const TONE = { block: "stop", fix: "stop", worse: "stop", ready: "go", wait: "hold", unproven: "hold" };

function draw() {
  const r = result, box = $("result"), old = !same(settings(), shown);
  box.replaceChildren();
  if (old) box.append(el("p", "stale", "You changed the feature or a setting. Press Replay as production."));
  const inner = el("div", old ? "old" : "");
  const v = el("div", `verdict ${r.code ? TONE[r.code] : ""}`);
  if (r.code) {
    v.append(el("h3", "", r.title), el("p", "", r.reason), el("p", "", `Next: ${r.next}`));
  } else {
    v.append(el("h3", "", "Not checked yet"),
      el("p", "", `The backfill says this feature cuts chargeback loss by ${money(r.saved_claim)} in eight weeks. Press Replay as production to see what checkout would have known.`));
  }
  const bars = el("div", "bars");
  const max = Math.max(r.loss_live, r.loss_claim, r.loss_real || 0, 1);
  bars.append(el("h4", "", `Chargeback loss on approved orders, eight test weeks, ${shown.approve}% approved`),
    bar("live", "Live features only", r.loss_live, max),
    bar("claim", "With the feature, as the backfill says", r.loss_claim, max),
    bar(`real ${r.code ? "" : "none"}`, "With the feature, as production would run it", r.code ? r.loss_real : null, max));
  const facts = el("p", "facts", `${count(r.orders)} orders in the test weeks, ${count(r.fraud)} known fraud. ${plural(r.declined, "order")} declined by each model. ` +
    `${plural(r.holdout, "order")} let through at random. ${(100 * r.loaded).toFixed(r.loaded > 0.99 ? 1 : 0)}% of the expected chargebacks have loaded.`);
  inner.append(v, bars, facts);
  box.append(inner);
  $("copy").hidden = !r.code || old;
  $("notebox").hidden = true;
  evidence(old);
}

function evidence(old) {
  const r = result, list = r.examples || [];
  $("evidence").hidden = old || !list.length;
  if ($("evidence").hidden) return;
  const flips = list.filter((x) => x.outcome === "fraud" && x.said === "decline" && x.does === "approve").length;
  $("h-evidence").textContent = flips ? "Orders the backfill stopped by knowing the future" : "Orders whose value changes at checkout";
  $("evidence-text").textContent = `Of the ${count(r.changed_test)} changed orders in the test weeks, ${count(r.changed_fraud)} are known fraud and ${count(r.changed_good)} have no chargeback on record. ` +
    (flips ? "These cost the most. Press one to see which rows came too late." : "Press one to see which rows came too late.");
  $("orders").replaceChildren(...list.map((x, i) => {
    const b = el("button");
    b.append(el("span", "", `Order ${x.order_id}`), el("small", "", `$${x.amount.toFixed(2)}, ${x.outcome}`));
    b.onclick = () => pick(i);
    return b;
  }));
  pick(0);
}

const show = (v) => (v === null ? "no value" : String(v));
const date = (day) => new Date(Date.parse(setup.day_zero + " UTC") + day * 864e5)
  .toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });

function pick(i) {
  const x = result.examples[i], box = $("case");
  [...$("orders").children].forEach((b, j) => b.setAttribute("aria-pressed", i === j));
  const says = { approve: "approves", decline: "declines" };
  box.replaceChildren(el("p", "", `Ordered ${x.ordered}. In the backfill the feature is ${show(x.backfill)} and the model ${says[x.said]} it. ` +
    `At checkout it is ${show(x.checkout)} and the model ${says[x.does]} it.`));
  const rel = x.related;
  if (!rel.rows.length) {
    box.append(el("p", "muted", "No chargeback shares this order's address, device or buyer. The difference comes from other orders."));
    return;
  }
  const days = rel.rows.flatMap((c) => [c.disputed, c.loaded]).concat(x.cutoff);
  const lo = Math.min(...days) - 4, hi = Math.max(...days) + 4, at = (d) => `${(100 * (d - lo)) / (hi - lo)}%`;
  const time = el("div", "time");
  for (const c of rel.rows) {
    const row = el("div", "row"), track = el("div", "track"), span = el("div", `span ${c.loaded >= x.cutoff ? "late" : "in"}`);
    span.style.left = at(c.disputed);
    span.style.width = `${(100 * (c.loaded - c.disputed)) / (hi - lo)}%`;
    span.title = `Disputed ${date(c.disputed)}, loaded ${date(c.loaded)}`;
    track.append(span);
    const name = el("span", "", c.own ? "This order" : `Order ${c.order_id}`);
    if (!c.own) name.append(el("small", "", `same ${c.shares[0]}`));
    row.append(name, track);
    time.append(row);
  }
  const axis = el("div", "axis"), cut = el("div", "cut");
  cut.style.left = at(x.cutoff);
  cut.append(el("span", "", `Last load before checkout, ${date(x.cutoff)}`));
  axis.append(cut);
  for (const f of [0.1, 0.5, 0.9]) {
    const t = el("span", "tick", date(lo + f * (hi - lo)));
    t.style.left = `${100 * f}%`;
    axis.append(t);
  }
  time.append(axis);
  const scroll = el("div", "scroll");
  scroll.append(time);
  const key = el("p", "key");
  for (const [cls, text] of [["late", "from dispute to load, came too late"], ["in", "loaded in time"]]) {
    const item = el("span"), swatch = el("i", `span ${cls}`);
    swatch.style.position = "static";
    item.append(swatch, text);
    key.append(item);
  }
  box.append(el("p", "muted", `Chargebacks that share the address, device or buyer: ${rel.late} loaded too late for this checkout, ${rel.loaded} in time. ` +
    (rel.own ? "One of them is this order's own. " : "") +
    (rel.late + rel.loaded > rel.rows.length ? `The ${rel.rows.length} nearest are drawn.` : "")), scroll, key);
  // The label is centred on its line, then moved back inside the drawing where it would stick out.
  const label = cut.firstChild, half = label.offsetWidth / 2, middle = cut.offsetLeft;
  label.style.left = `${Math.max(half - middle, Math.min(0, axis.clientWidth - half - middle))}px`;
}

function busy(on, text = "", part = 0) {
  $("replay").disabled = on;
  $("progress").hidden = !on;
  $("progress").querySelector("span").textContent = text;
  $("progress").querySelector("b").style.width = `${100 * part}%`;
}

function fail(text) {
  $("sqlerror").textContent = text;
  $("sqlerror").hidden = !text;
  $("sql").classList.toggle("bad", Boolean(text));
}

async function run(replay) {
  const mine = ++turn, asked = settings();
  fail("");
  save();
  busy(true, replay ? "Backfilling and training" : "Building the sample log and training two models");
  let answer = { error: "The connection broke before the result came. Press Replay as production again." };
  try {
    const res = await fetch("/api/run", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...asked, replay }) });
    if (!res.ok) answer = await res.json().catch(() => answer);
    else {
      const reader = res.body.getReader(), text = new TextDecoder();
      let rest = "";
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        const lines = (rest + text.decode(value, { stream: true })).split("\n");
        rest = lines.pop();
        for (const line of lines.filter(Boolean)) {
          const x = JSON.parse(line);
          if (x.days === 0 && mine === turn) busy(true, "Waiting for the run ahead of yours");
          if (x.day && mine === turn) busy(true, `Replaying day ${x.day} of ${x.days}`, x.day / x.days);
          if (x.result || x.error) answer = x;
        }
      }
    }
  } catch { /* answer already says what to do */ }
  if (mine !== turn) return;
  busy(false);
  if (answer.error) {
    fail(answer.error);
    if ($("first")) $("first").textContent = "No result yet.";
    return;
  }
  result = answer.result;
  shown = asked;
  draw();
  // On a phone the answer is below the editor.
  if (replay && $("result").getBoundingClientRect().top > innerHeight * 0.7) $("h-worth").scrollIntoView({ block: "start" });
}

function note() {
  const r = result, w = setup.windows.find((x) => x.id === shown.window).label;
  return [`${r.title}.`, r.reason, `Test weeks ${w}, ${shown.approve}% approved. Loss on approved orders: ` +
    `${money(r.loss_live)} with live features, ${money(r.loss_claim)} in the backfill, ${money(r.loss_real)} as production would run it.`,
    `Next: ${r.next}`, "", shown.sql.trim()].join("\n");
}

async function start() {
  try {
    const res = await fetch("/api/setup");
    if (!res.ok) throw new Error();
    setup = await res.json();
  } catch {
    $("first").textContent = "The server is waking up. Trying again.";
    setTimeout(start, 2000);
    return;
  }
  $("presets").replaceChildren(...setup.presets.map((p) => {
    const b = el("button", "", p.label);
    b.dataset.sql = p.sql;
    b.onclick = () => { $("sql").value = p.sql; mark(); run(true); };
    return b;
  }));
  $("approve").replaceChildren(...setup.approve.map((a) => new Option(`${a}% of orders`, a)));
  $("window").replaceChildren(...setup.windows.map((w) => new Option(w.label, w.id)));
  let s = first();
  try { s = { ...s, ...JSON.parse(sessionStorage.getItem(KEY) || "{}") }; } catch { /* start from the sample */ }
  apply(s);
  if (!$("approve").value || !$("window").value) apply(first());
  $("sql").oninput = () => { fail(""); mark(); save(); };
  $("approve").onchange = $("window").onchange = () => { mark(); run(Boolean(result && result.code)); };
  $("replay").onclick = () => run(true);
  $("reset").onclick = () => { apply(first()); run(false); };
  $("copy").onclick = async () => {
    const text = note();
    try {
      await navigator.clipboard.writeText(text);
      $("copy").textContent = "Copied";
      setTimeout(() => { $("copy").textContent = "Copy review note"; }, 1500);
    } catch {
      $("note").value = text;
      $("notebox").hidden = false;
      $("note").select();
    }
  };
  run(false);
}
start();
