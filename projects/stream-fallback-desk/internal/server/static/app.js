const $ = (id) => document.getElementById(id);
const usd = (n) => "$" + n.toFixed(5);
let names = {};

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

const choice = () => ({ primary: $("primary").value, fault: $("fault").value, strategy: $("strategy").value });

async function load() {
  const c = await (await fetch("api/catalog")).json();
  for (const p of c.providers) {
    names[p.id] = p.name;
    $("primary").add(new Option(p.name, p.id));
  }
  for (const f of c.faults) $("fault").add(new Option(f.label, f.id));
  $("fault").value = "cut";
  $("prompt").textContent = c.prompt;
}

function show(o) {
  if (o.type === "delta") $("answer").textContent += o.text;
  if (o.type === "reset") $("answer").textContent = "";
  if (o.type === "attempt") {
    const a = o.attempt, row = el("div", undefined, "row");
    row.append(el("strong", names[a.provider]), el("div", a.outcome, a.outcome === "complete" ? "good" : "bad"));
    if (!a.outcome.startsWith("skipped"))
      row.append(el("div", `HTTP ${a.status} · first word ${a.first_token_ms ? a.first_token_ms + " ms" : "never"} · ${a.total_ms} ms · ${a.tokens_in} tokens in, ${a.tokens_out} out${a.estimated ? " (estimated: no usage report)" : ""} · ${usd(a.cost_usd)}`, "muted"));
    $("attempts").append(row);
  }
  if (o.type === "end") {
    const r = o.result;
    $("verdict").textContent = r.complete
      ? (r.attempts.length > 1 ? `Complete answer, after ${r.attempts.length} attempts.` : "Complete answer, first try.")
      : `Failed: ${r.error}. ${r.text ? "The text above is only part of an answer." : "No text arrived."}`;
    $("verdict").className = "verdict " + (r.complete ? "good" : "bad");
    $("totals").textContent = `Total ${r.total_ms} ms · billed ${usd(r.cost_usd)} · of that paid for nothing: ${usd(r.wasted_usd)}`;
  }
}

async function send() {
  $("send").disabled = true;
  $("answer").textContent = "";
  $("totals").textContent = "";
  $("attempts").replaceChildren();
  $("verdict").textContent = "Streaming…";
  $("verdict").className = "verdict";
  try {
    const res = await fetch("api/stream?" + new URLSearchParams(choice()));
    if (!res.ok) throw new Error((await res.json()).error);
    const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
    let buf = "", ended = false;
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += value;
      const frames = buf.split("\n\n");
      buf = frames.pop();
      for (const f of frames) {
        const o = JSON.parse(f.slice(6));
        ended ||= o.type === "end";
        show(o);
      }
    }
    if (!ended) throw new Error("the connection closed early");
  } catch (e) {
    $("verdict").textContent = "Could not finish: " + e.message;
    $("verdict").className = "verdict bad";
  }
  $("send").disabled = false;
}

async function burst() {
  $("burst").disabled = true;
  $("burst-out").replaceChildren(el("p", "Running 80 requests…"));
  try {
    const res = await fetch("api/burst", { method: "POST", body: JSON.stringify(choice()) });
    const b = await res.json();
    if (!res.ok) throw new Error(b.error);
    const t = el("table");
    const ms = (v, x) => x.answered ? v + " ms" : "none";
    const rows = [["Forty requests", "No breaker", "Breaker"]];
    for (const [label, key, f] of [
      ["Answered in full", "answered"], ["Failed", "failed"], ["Calls to the broken provider", "calls_to_primary"],
      ["Skipped by the breaker", "skipped"], ["First word, median", "p50_first_token_ms", ms],
      ["First word, 95th percentile", "p95_first_token_ms", ms], ["Billed", "cost_usd", usd], ["Paid for nothing", "wasted_usd", usd]])
      rows.push([label, ...[b.without_breaker, b.with_breaker].map((x) => (f || String)(x[key], x))]);
    rows.forEach((r, i) => {
      const tr = el("tr");
      r.forEach((c) => tr.append(el(i ? "td" : "th", c)));
      t.append(tr);
    });
    $("burst-out").replaceChildren(t);
  } catch (e) {
    $("burst-out").replaceChildren(el("p", e.message, "bad"));
  }
  $("burst").disabled = false;
}

const sample = `event: message_start
data: {"type":"message_start","message":{"usage":{"input_tokens":42}}}

event: content_block_delta
data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"Your refund was "}}

event: content_block_delta
data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"not "}}

`;

async function inspect() {
  try {
    const res = await fetch("api/inspect", { method: "POST", body: $("raw").value });
    const r = await res.json();
    if (!res.ok) throw new Error(r.error);
    const out = [el("p", "Verdict: " + r.verdict, "verdict " + (r.complete ? "good" : "bad")), el("p", `Format read as ${r.dialect} · ${r.events.length} events`, "muted")];
    if (r.text) out.push(el("p", "Text: " + r.text));
    for (const p of r.problems) out.push(el("p", p, "bad"));
    $("inspect-out").replaceChildren(...out);
  } catch (e) {
    $("inspect-out").replaceChildren(el("p", e.message, "bad"));
  }
}

const tour = [
  ["setup", "Pick a provider and a fault. The default drops the connection halfway through an answer. Then press Send request."],
  ["reply", "The caller sees one plain stream, whatever format the provider speaks. An answer counts as complete only when the model says why it stopped."],
  ["trace", "Each attempt shows its status, timing, tokens and cost, including tokens billed for an answer that never arrived. Try all three choices and compare."],
  ["load", "A fault under load: the breaker stops sending traffic to a provider that keeps failing."],
  ["paste", "Paste a stream from your own logs to see whether a client should have trusted it."],
];
let step = -1;
function go(i) {
  document.querySelectorAll(".lit").forEach((e) => e.classList.remove("lit"));
  step = i;
  $("tour").hidden = i < 0 || i >= tour.length;
  document.body.classList.toggle("touring", !$("tour").hidden);
  if ($("tour").hidden) return;
  const [id, text] = tour[i];
  $(id).classList.add("lit");
  $(id).scrollIntoView({ block: "start", behavior: "smooth" });
  $("tour-text").textContent = `${i + 1} of ${tour.length}. ${text}`;
  $("tour-next").textContent = i === tour.length - 1 ? "Done" : "Next";
}

$("send").onclick = send;
$("burst").onclick = burst;
$("sample").onclick = () => ($("raw").value = sample);
$("inspect").onclick = inspect;
$("tour-start").onclick = () => go(0);
$("tour-next").onclick = () => go(step + 1);
$("tour-end").onclick = () => go(-1);
load();
