"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
const money = (n) => "$" + n.toLocaleString("en-US");
const HEADS = { in: "In the contract", out: "Not in the contract", partly: "Partly in the contract" };
let data, state = { take: null, hours: null }, turn = 0;

function mail() { return data.mails.find((m) => m.id === $("mail").value); }

function contract(marks = []) {
  const box = $("contract");
  box.textContent = "";
  data.pages.forEach((page, i) => {
    const div = el("article", undefined, "page");
    if (i === 0) div.append(el("h2", data.title), el("p", data.parties, "small"));
    for (const s of page) {
      const p = el("p");
      p.append(el("b", `${s.n} ${s.title}. `));
      s.sentences.forEach((t) => {
        const hit = marks.find((m) => m.quote === t || t.includes(m.quote));
        p.append(hit ? el("mark", t, hit.cls) : document.createTextNode(t), " ");
      });
      div.append(p);
    }
    if (i === 1) {
      const table = el("table");
      for (const r of data.hours_table) {
        const tr = el("tr");
        tr.append(el("td", `${r.n} ${r.name}`), el("td", `${r.hours} h`));
        table.append(tr);
      }
      div.append(el("p", "Hours behind the fee", "small"), table);
    }
    div.append(el("p", `Page ${i + 1} of ${data.pages.length}`, "small"));
    box.append(div);
  });
}

function clearResult() {
  turn++;
  state = { take: null, hours: null };
  $("result").hidden = true;
  $("reset").hidden = true;
  $("copied").textContent = "";
  contract();
}

async function check() {
  const mine = ++turn;
  const q = new URLSearchParams({ mail: $("mail").value });
  if (state.hours !== null) q.set("hours", state.hours);
  if (state.take !== null) q.set("take", state.take.join(",") || "none");
  let r;
  try {
    const res = await fetch("/api/check?" + q);
    if (!res.ok) throw new Error();
    r = await res.json();
  } catch {
    r = null;
  }
  if (mine !== turn) return;
  $("result").hidden = false;
  $("reset").hidden = false;
  $("copied").textContent = "";
  if (!r || r.refused) {
    $("verdictcard").className = "card";
    $("verdict").textContent = r ? "Read this one yourself" : "The check did not answer";
    $("quotes").textContent = r ? r.why : "Press the button again.";
    $("checked").textContent = "";
    $("change").hidden = $("replycard").hidden = true;
    return;
  }
  show(r);
}

function show(r) {
  $("replycard").hidden = false;
  $("verdictcard").className = "card v-" + r.verdict;
  $("verdict").textContent = HEADS[r.verdict];
  const quotes = $("quotes");
  quotes.textContent = "";
  const marks = [];
  r.quotes.forEach((q, i) => {
    const covered = r.verdict === "in" || i > 0;
    marks.push({ quote: q.quote, cls: covered ? "m-in" : "m-out" });
    const p = el("p", undefined, "quote");
    const label = r.verdict === "partly" ? (covered ? `Included: ${r.asked_included}. ` : `Not included: ${r.asked_outside}. `) : "";
    p.append(label, `Section ${q.section} says: `, el("q", q.quote));
    quotes.append(p);
  });
  const jump = el("button", "Show it in the contract", "link");
  jump.type = "button";
  jump.onclick = () => document.querySelector("mark").scrollIntoView({ behavior: "smooth", block: "center" });
  quotes.append(jump);
  $("checked").textContent = `Code found ${r.quotes.length > 1 ? "both sentences" : "the sentence"} in the contract, word for word. ${r.agreement}`;
  contract(marks);
  $("draft").textContent = r.draft;
  $("change").hidden = r.verdict === "in";
  if (r.verdict === "in") return;
  state.hours = r.hours;
  state.take = r.take_out;
  $("hours").value = r.hours;
  $("hoursval").textContent = r.hours;
  $("opt1").textContent = `${r.hours} h x ${money(data.rate)} = ${money(r.price)}. Go-live moves ${r.days} working day${r.days > 1 ? "s" : ""}, to ${r.new_date}.`;
  document.querySelectorAll("#takes input").forEach((c) => { c.checked = r.take_out.includes(c.value); });
  $("opt2").textContent = r.swap_ok
    ? `Taking out ${r.freed} h covers the ${r.hours} h needed${r.freed > r.hours ? `, with ${r.freed - r.hours} h to spare` : ""}.`
    : `Only ${r.freed} h taken out, ${r.hours - r.freed} h short: the reply offers the change order alone until you take out more.`;
  $("ratecard").textContent = `Made-up rate card: ${money(data.rate)} an hour; the team can give ${data.per_day} hours a working day to extra work. Monday to Friday, holidays not counted.`;
}

const STEPS = [
  ["ask", "Pick one of four mails from the client. This one asks for something new."],
  ["verdictcard", "The answer: in, not in, or partly, with the sentence that decides it."],
  ["contract", "The same sentence is marked in the two-page contract."],
  ["change", "Move the hours or take something out: price, date and the reply follow."],
];
let step = -1;

async function tour(n) {
  document.querySelectorAll(".lit").forEach((e) => e.classList.remove("lit"));
  step = n;
  $("tour").hidden = n < 0 || n >= STEPS.length;
  if ($("tour").hidden) return;
  if (n === 0 && mail().hours === 0) { $("mail").value = "forecast"; pick(); }
  if (n > 0 && ($("result").hidden || (n === 3 && $("change").hidden))) {
    if (n === 3 && mail().hours === 0) { $("mail").value = "forecast"; pick(); }
    await check();
  }
  const [id, text] = STEPS[n];
  $("tourstep").textContent = `Step ${n + 1} of ${STEPS.length}`;
  $("tourtext").textContent = text;
  $("tournext").textContent = n === STEPS.length - 1 ? "Finish" : "Next";
  const target = n === 2 ? document.querySelector("mark") : $(id);
  target.classList.add("lit");
  target.scrollIntoView({ block: n === 0 ? "nearest" : "start" });
}

function pick() {
  $("mailtext").textContent = `${mail().who}: "${mail().text}"`;
  clearResult();
}

async function init() {
  data = await (await fetch("/api/start")).json();
  for (const m of data.mails) {
    const o = el("option", m.label);
    o.value = m.id;
    $("mail").append(o);
  }
  for (const item of data.removable) {
    const label = el("label");
    const box = el("input");
    box.type = "checkbox";
    box.value = item.id;
    box.onchange = () => { state.take = [...document.querySelectorAll("#takes input:checked")].map((c) => c.value); check(); };
    label.append(box, ` ${item.name} (section ${item.id}, ${item.hours} h)`);
    $("takes").append(label);
  }
  $("hours").max = data.max_hours;
  $("hours").oninput = () => { state.hours = Number($("hours").value); $("hoursval").textContent = state.hours; check(); };
  const fresh = () => { $("mail").value = "forecast"; pick(); };
  $("mail").onchange = pick;
  $("go").onclick = async () => { await check(); $("verdictcard").scrollIntoView({ behavior: "smooth", block: "nearest" }); };
  $("reset").onclick = () => { tour(-1); fresh(); window.scrollTo(0, 0); };
  $("tourbtn").onclick = () => tour(0);
  $("tournext").onclick = () => tour(step + 1);
  $("tourclose").onclick = () => tour(-1);
  $("copy").onclick = async () => {
    try {
      await navigator.clipboard.writeText($("draft").textContent);
      $("copied").textContent = "Copied.";
    } catch {
      $("copied").textContent = "This browser does not allow copying: select the text above.";
    }
  };
  fresh();
}
init();
