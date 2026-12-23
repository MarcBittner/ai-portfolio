const $ = (id) => document.getElementById(id);
let sid = sessionStorage.getItem("sid");

const el = (tag, text, cls) => {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
};
const row = (cells) => {
  const tr = el("tr");
  cells.forEach((c) => {
    const td = el("td");
    td.append(c instanceof Node ? c : String(c));
    tr.append(td);
  });
  return tr;
};
const label = { met: "Met", gap: "Gap", no_evidence: "No evidence", not_run: "Not run" };

async function call(path, options = {}) {
  $("error").hidden = true;
  const r = await fetch(path, { ...options, headers: { "x-session": sid, ...(options.headers || {}) } });
  const body = await r.json().catch(() => ({ detail: `request failed (${r.status})` }));
  if (!r.ok) {
    $("error").textContent = typeof body.detail === "string" ? body.detail : "request rejected";
    $("error").hidden = false;
    $("error").scrollIntoView({ block: "nearest" });
    throw new Error(r.status);
  }
  return body;
}
const post = (path, data) => call(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(data || {}) });

function render(s) {
  $("vendor").textContent = `Vendor: ${s.vendor}`;
  $("files").textContent = `${s.files.length} files: ${s.files.map((f) => f.name).join(", ")}. ${s.chunks} chunks indexed.`;
  $("log").replaceChildren(...s.log.map((e) => row([e.message, e.file, e.attempt, e.parser || "-", e.chunks, e.result])));
  $("dead").hidden = !s.dead.length;
  $("dead").replaceChildren();
  s.dead.forEach((d) => $("dead").append(el("div", `Dead-letter queue: ${d.file} after ${d.attempts} attempts, ${d.error}.`)));
  if (s.dead.length) {
    const b = el("button", "Replace with the corrected file and redrive");
    b.onclick = () => act(b, () => post("/api/redrive"));
    $("dead").append(b);
  }
  $("spend").textContent = `Spend for this vendor: $${s.spend.toFixed(6)} over ${s.calls} model calls, ${s.cache_hits} cache hits.`;
  $("findings").replaceChildren(...s.findings.map((f) => {
    const ev = el("div");
    if (f.quote) ev.append(el("q", f.quote), el("div", f.source, "muted"));
    else ev.append(f.why || "Nothing indexed answers this.");
    const who = f.cached ? "cache" : f.provider || "-";
    const tried = f.attempts.filter((a) => a.result !== "ok").map((a) => a.provider);
    const by = el("div", who);
    if (tried.length) by.append(el("div", `after ${tried.map((p) => ({ bedrock: "Bedrock", openai: "OpenAI", vertex: "Vertex AI" })[p]).join(" and ")} throttled`, "muted"));
    let extra = "";
    if (s.real_model && f.status !== "not_run") {
      extra = el("button", "Ask a real model");
      extra.onclick = () => secondOpinion(extra, f);
    }
    const what = el("div", f.control);
    what.append(el("div", f.question, "muted"));
    return row([what, el("span", label[f.status], `pill ${f.status}`), ev, by, `$${f.cost.toFixed(6)}`, extra]);
  }));
  $("trace").replaceChildren(...s.trace.map((t) => row([t.name, t.ms, el("span", Object.entries(t.attributes).map(([k, v]) => `${k}=${v}`).join("  "), "muted")])));
}

async function act(button, fn) {
  button.disabled = true;
  try {
    render(await fn());
  } catch (e) {
    console.warn(e);
  } finally {
    button.disabled = false;
  }
}

async function secondOpinion(button, finding) {
  button.disabled = true;
  const box = $("second");
  box.hidden = false;
  box.textContent = "Asking the model...";
  try {
    const r = await post(`/api/findings/${finding.id}/real-model`);
    box.textContent = r.accepted
      ? `${finding.control}: the model's reply passed both checks. It says ${label[r.status]}${r.quote ? `, quoting "${r.quote}" (${r.source})` : ""}. The rule reader says ${label[finding.status]}.`
      : `${finding.control}: reply rejected, ${r.reason}. The finding is unchanged. Raw reply: ${r.raw}`;
  } catch (e) {
    box.hidden = true;
  } finally {
    button.disabled = false;
  }
}

$("ingest").onclick = () => act($("ingest"), () => post("/api/ingest", { deliver_twice: $("twice").checked }));
$("assess").onclick = () => act($("assess"), () => post("/api/assess", {
  throttled: $("throttle").value.split(",").filter(Boolean), budget: Number($("budget").value),
}));
$("reset").onclick = () => { $("second").hidden = true; $("verdict").hidden = true; act($("reset"), () => post("/api/reset")); };
$("upload").onchange = () => {
  const f = $("upload").files[0];
  if (f) act($("upload"), () => call(`/api/files/${encodeURIComponent(f.name)}`, { method: "PUT", body: f })).then(() => ($("upload").value = ""));
};
$("eval").onclick = async () => {
  $("eval").disabled = true;
  try {
    const r = await call(`/api/eval/${$("candidate").value}`);
    const box = $("verdict");
    box.hidden = false;
    box.replaceChildren(
      el("strong", r.ship ? "Ship: no regression. " : "Blocked: quality regressed. "),
      `${r.candidate.label}: ${r.candidate.correct} of ${r.candidate.total} golden answers, current pipeline ${r.baseline.correct} of ${r.baseline.total}.`,
      ...r.candidate.misses.map((m) => el("div", `${m.question}: expected ${label[m.expected]}, got ${label[m.got]}`)),
    );
  } finally {
    $("eval").disabled = false;
  }
};

(async () => {
  if (!sid) {
    sid = (await (await fetch("/api/session")).json()).id;
    sessionStorage.setItem("sid", sid);
  }
  render(await call("/api/state"));
})();
