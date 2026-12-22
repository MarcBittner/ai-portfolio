const $ = (id) => document.getElementById(id);
const sliders = ["meaning", "taste", "diversity", "boost"];
let followups = [];
let shown = [];

const COLORS = { coral:"#e8836b", pink:"#e58fb0", apricot:"#f0b488", blush:"#efc4c0", sage:"#a9bda0", white:"#fdfdfb", cream:"#f0e6cf", black:"#26221f", emerald:"#1f7a5c", silver:"#c3c6ca", burgundy:"#7a2036", navy:"#24365c", charcoal:"#48464a", tan:"#c49a6c", rust:"#b05a32", red:"#c0392b", oat:"#d9cbb2", camel:"#c19a6b", sand:"#d8c3a0", grey:"#a5a3a1", ivory:"#f3ecdc", champagne:"#e8d5ae", blue:"#5b7fa6", gold:"#c9a23f", nude:"#d8b39a", natural:"#cfb27d", brown:"#7b5235", beige:"#d6c4a4" };
const SHAPES = {
  dress:"M42 8h16l-3 22 17 58H28l17-58z", blazer:"M32 14l12-6 6 14 6-14 12 6 8 62H58V40H42v36H24z",
  top:"M30 20l14-10h12l14 10 8 20-12 5v35H34V45l-12-5z", trousers:"M34 10h32l4 80H54l-4-52-4 52H30z",
  skirt:"M38 20h24l16 60H22z", shoes:"M20 62c18 0 24-20 36-24l6 20c12 4 20 6 20 16H20z",
  bag:"M24 40h52l6 44H18zM36 40c0-30 28-30 28 0h-6c0-22-16-22-16 0z", jewelry:"M50 20a28 28 0 1 0 .1 0zm0 10a18 18 0 1 1-.1 0z",
  outerwear:"M30 16l12-8 8 16 8-16 12 8 10 74H20z"
};

const esc = (v) => String(v).replace(/[&<>"']/g, (c) => ({ "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;" }[c]));

function ranking() {
  const out = Object.fromEntries(sliders.map((s) => [s, Number($(s).value)]));
  out.boost_store = $("boost_store").value;
  return out;
}

async function post(path, body) {
  const res = await fetch(path, { method:"POST", headers:{ "Content-Type":"application/json" }, body:JSON.stringify(body) });
  if (!res.ok) throw new Error("request failed: " + res.status);
  return res.json();
}

function card(item) {
  const total = Object.entries(item.parts).filter(([n, v]) => n !== "repeat" && v > 0);
  const sum = total.reduce((a, [, v]) => a + v, 0) || 1;
  const bar = total.map(([n, v]) => `<i class="${n}" style="width:${(v / sum) * 100}%" title="${n} ${v}"></i>`).join("");
  const why = total.map(([n, v]) => `${n} ${v.toFixed(2)}`).join(" · ") + (item.parts.repeat < 0 ? ` · repeat brand ${item.parts.repeat.toFixed(2)}` : "");
  return `<article class="card"><svg viewBox="0 0 100 100" aria-hidden="true"><path fill="${COLORS[item.color] || "#999"}" stroke="#6d645d" stroke-width="1" fill-rule="evenodd" d="${SHAPES[item.category]}"/></svg>
    <h3>${esc(item.title)}</h3><p>${esc(item.brand)} · ${esc(item.store)}</p><p class="price">$${item.price}</p>
    <p>${esc(item.description)}</p><div class="bar">${bar}</div><p>${esc(why)}</p></article>`;
}

async function search(keepPrices) {
  const data = await post("/api/search", { ...ranking(), query:$("query").value, followups, shopper:$("shopper").value, shown_prices:keepPrices ? shown.map((r) => r.price) : [] });
  shown = data.results;
  followups = data.intent.followups;
  const i = data.intent;
  const chips = [i.category && `type: ${i.category}`, i.max_price && `up to $${i.max_price}`, i.color && `color: ${i.color}`,
    ...i.excluded.map((w) => `no ${w}`), i.also.length && `also searching: ${i.also.join(", ")}`, ...followups.map((f) => `you said: ${f}`)].filter(Boolean);
  $("intent").innerHTML = chips.map((c) => `<span>${esc(c)}</span>`).join("");
  $("results").innerHTML = data.results.map(card).join("") || "<p>Nothing matches every limit. Start over or loosen one.</p>";
  $("look").innerHTML = data.look.map(card).join("");
  $("lookbox").hidden = !data.look.length;
  $("history").textContent = data.history.length ? "This shopper's history: " + data.history.join(", ") : "";
  $("note").textContent = "";
  $("source").textContent = "";
}

async function evaluate() {
  const button = $("evaluate");
  button.disabled = true;
  try {
    const r = await post("/api/evaluate", ranking());
    const runs = r.runs.map((x) => `<tr><th>${esc(x.name)}</th><td>${x.ndcg.toFixed(3)}</td><td>${Math.round(x.variety * 100)}%</td><td>${Math.round(x.coverage * 100)}%</td><td>${x.p95_ms} ms</td></tr>`).join("");
    const rows = [...r.rows].sort((a, b) => (a.yours - a.baseline) - (b.yours - b.baseline) || a.yours - b.yours)
      .map((x) => `<tr><td><a data-q="${esc(x.query)}">${esc(x.query)}</a></td><td>${x.baseline.toFixed(2)}</td><td class="${x.yours < x.baseline ? "down" : ""}">${x.yours.toFixed(2)}</td><td>${esc(x.top.join(", "))}</td></tr>`).join("");
    $("report").innerHTML = `<p class="verdict ${r.passed ? "pass" : "fail"}">${r.passed ? "Gate passed" : "Gate failed"}: relevance ${r.change >= 0 ? "+" : ""}${r.change.toFixed(3)} against the baseline (allowed drop ${r.allowed_drop}).</p>
      <div class="scroll"><table><thead><tr><th>Ranker</th><th>Relevance (NDCG@${r.k})</th><th>Brand variety</th><th>Catalog shown</th><th>Latency p95</th></tr></thead><tbody>${runs}</tbody></table></div>
      <div class="scroll"><table><thead><tr><th>Query (worst change first)</th><th>Baseline</th><th>Yours</th><th>Your top three</th></tr></thead><tbody>${rows}</tbody></table></div>`;
    $("report").hidden = false;
  } finally {
    button.disabled = false;
  }
}

async function start() {
  const options = await (await fetch("/api/options")).json();
  $("shopper").innerHTML = options.shoppers.map((s) => `<option value="${s.id}">${esc(s.name)}</option>`).join("");
  $("boost_store").innerHTML = options.stores.map((s) => `<option>${esc(s)}</option>`).join("");
  $("boost_store").value = "Marigold Market";
  for (const s of sliders) {
    const input = $(s);
    const out = input.parentElement.querySelector("output");
    const paint = () => { out.textContent = Number(input.value).toFixed(2); };
    input.addEventListener("input", paint);
    input.addEventListener("change", () => search(false));
    paint();
  }
  $("shopper").addEventListener("change", () => search(false));
  $("boost_store").addEventListener("change", () => search(false));
  $("ask").addEventListener("submit", (e) => { e.preventDefault(); followups = []; search(false); });
  $("examples").addEventListener("click", (e) => { if (e.target.tagName === "BUTTON") { $("query").value = e.target.textContent; followups = []; search(false); } });
  $("refine").addEventListener("submit", (e) => {
    e.preventDefault();
    const text = $("followup").value.trim();
    if (!text) return;
    followups = [...followups, text].slice(-8);
    $("followup").value = "";
    search(true);
  });
  $("reset").addEventListener("click", () => { followups = []; search(false); });
  $("evaluate").addEventListener("click", evaluate);
  $("report").addEventListener("click", (e) => {
    const q = e.target.dataset.q;
    if (q) { $("query").value = q; followups = []; search(false); $("results").scrollIntoView({ behavior:"smooth" }); }
  });
  $("write").addEventListener("click", async () => {
    if (!shown.length) return;
    $("write").disabled = true;
    $("note").textContent = "Writing…";
    try {
      const n = await post("/api/note", { query:$("query").value, ids:shown.map((r) => r.id) });
      $("note").textContent = n.text;
      $("source").textContent = n.source + (n.rejected.length ? " Reason: " + n.rejected.join("; ") + "." : "");
    } finally {
      $("write").disabled = false;
    }
  });
  search(false);
}

start();
