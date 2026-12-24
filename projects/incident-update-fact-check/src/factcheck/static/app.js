const $ = (id) => document.getElementById(id);
const NAMES = { status_page: "Status page", customers: "Customer email", leadership: "Leadership" };
const SEND = { status_page: "Publish to status page", customers: "Send to customers", leadership: "Send to leadership" };
let state, selected, shownCorrection;
const drafts = {};

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

const current = () => state.incidents.find((i) => i.id === selected);

function draftFor(inc) {
  drafts[inc.id] ??= {
    text: inc.draft,
    audience: "status_page",
    origin: "Draft left by the on-call engineer. Not sent, not checked.",
    result: [],
  };
  return drafts[inc.id];
}

function banner(cls, title, findings) {
  const box = el("div", undefined, `banner ${cls}`);
  box.append(el("strong", title));
  if (findings?.length) {
    const list = el("ul");
    for (const f of findings) {
      const item = el("li", f.why);
      if (f.sentence) item.append(el("q", f.sentence));
      list.append(item);
    }
    box.append(list);
  }
  return box;
}

function render() {
  selected ??= state.incidents[0].id;
  const inc = current();
  const d = draftFor(inc);
  if (inc.correction && shownCorrection !== inc.id + inc.correction.text) {
    shownCorrection = inc.id + inc.correction.text;
    Object.assign(d, {
      text: inc.correction.text,
      audience: inc.correction.audience,
      origin: "Rule-based correction, written from the record. Read it, then publish.",
    });
  }
  $("clock").textContent = `${state.now} UTC`;
  $("headline").textContent = state.headline;
  $("queue").replaceChildren(...state.incidents.map((i) => {
    const b = el("button");
    b.setAttribute("aria-pressed", i.id === selected);
    const when = i.correction ? "Correction needed" : i.pending ? "Send unconfirmed"
      : i.overdue_minutes ? `Update ${i.overdue_minutes} min overdue` : `Update due ${i.due} UTC`;
    b.append(el("b", `SEV${i.sev} · ${i.title}`),
      el("span", when, i.correction || i.pending || i.overdue_minutes ? "late" : "hint"));
    b.onclick = () => { selected = i.id; render(); };
    return b;
  }));
  $("title").textContent = `SEV${inc.sev} · ${inc.title}`;
  const fix = $("correction");
  fix.hidden = !inc.correction;
  if (inc.correction) {
    const c = inc.correction;
    fix.replaceChildren(...banner("bad",
      `Correction needed: the ${NAMES[c.audience].toLowerCase()} update of ${c.sent_at} UTC is now wrong.`,
      c.reasons).childNodes);
  }
  $("audience").value = d.audience;
  $("text").value = d.text;
  $("origin").textContent = d.origin;
  $("publish").textContent = SEND[d.audience];
  $("publish").disabled = Boolean(inc.pending);
  const result = [...d.result];
  if (inc.pending) {
    const box = banner("warn", "The status page did not answer in time. We do not know whether it posted.");
    box.append(el("p", "Retry asks the status page first, so it cannot post twice."));
    const retry = el("button", "Retry publish", "primary");
    retry.onclick = () => act("retry");
    box.append(retry);
    result.splice(0, result.length, box);
  }
  $("result").replaceChildren(...result);
  $("facts").replaceChildren(...inc.facts.map(([name, value, status]) => {
    const row = el("tr");
    const tag = el("td");
    tag.append(el("span", status, `tag ${status}`));
    row.append(el("td", name), el("td", value), tag);
    return row;
  }));
  $("room").textContent = `Who must be in the room: ${inc.room}.`
    + (inc.legal_signoff ? " Legal has signed off on external updates." : "");
  $("reading").hidden = !inc.has_reading;
  $("signoff").hidden = !inc.needs_signoff;
  $("sent").replaceChildren(...(inc.published.length ? inc.published.map((p) => {
    const item = el("li");
    item.append(el("b", `${p.at} UTC · ${NAMES[p.audience]}`), el("div", p.text));
    return item;
  }) : [el("li", "Nothing has been sent for this incident.", "hint")]));
}

async function call(path, body) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  return { status: res.status, ok: res.ok, data: await res.json() };
}

async function refresh() {
  state = await (await fetch("/api/state")).json();
}

async function act(action) {
  const id = selected;
  const d = draftFor(current());
  const body = action === "draft" ? { audience: d.audience } : { audience: d.audience, text: d.text };
  if ((action === "check" || action === "publish") && !d.text.trim()) {
    d.result = [banner("bad", "Write an update first.")];
    return render();
  }
  document.querySelectorAll("main button").forEach((b) => { b.disabled = true; });
  try {
    const r = await call(`/api/incidents/${id}/${action}`, body);
    if (!r.ok) {
      const soft = r.status === 424;
      d.result = soft ? [] : [banner("bad", r.data.detail || "That request was refused.", r.data.findings)];
    } else if (action === "check") {
      const n = r.data.findings.length;
      d.result = [n ? banner("bad", `Do not send this. ${n} problem${n > 1 ? "s" : ""}:`, r.data.findings)
        : banner("ok", "Every claim checked matches the record.")];
    } else if (action === "draft") {
      d.text = r.data.text;
      d.origin = r.data.source === "model"
        ? `Written by a language model (${r.data.label}) and passed the fact check.`
        : `Rule-based draft, no model text used. ${r.data.note}`;
      d.result = [];
    } else if (action === "publish") {
      d.result = [banner("ok", body.audience === "leadership" ? "Sent to leadership. The customer clock is unchanged."
        : "Sent. The next-update clock has restarted.")];
    } else if (action === "retry") {
      d.result = [banner("ok", r.data.outcome === "already_posted"
        ? "It had arrived the first time. Recorded once, not posted twice."
        : "It had not arrived. Sent now, once.")];
    } else if (action === "reading") {
      d.result = [banner("warn", `New reading: ${r.data.note}.`)];
    } else if (action === "signoff") {
      d.result = [banner("ok", "Legal sign-off recorded.")];
    }
  } catch {
    d.result = [banner("bad", "The app could not be reached. Try again.")];
  }
  await refresh().catch(() => {});
  document.querySelectorAll("main button").forEach((b) => { b.disabled = false; });
  render();
}

$("check").onclick = () => act("check");
$("rewrite").onclick = () => act("draft");
$("publish").onclick = () => act("publish");
$("reading").onclick = () => act("reading");
$("signoff").onclick = () => act("signoff");
$("text").oninput = () => {
  Object.assign(draftFor(current()), { text: $("text").value, origin: "Edited by you. Checked again when you send.", result: [] });
  $("result").replaceChildren();
  $("origin").textContent = draftFor(current()).origin;
};
$("audience").onchange = () => {
  Object.assign(draftFor(current()), { audience: $("audience").value, result: [] });
  render();
};
$("reset").onclick = async () => {
  await call("/api/reset");
  Object.keys(drafts).forEach((k) => delete drafts[k]);
  selected = shownCorrection = undefined;
  await refresh();
  render();
};

refresh().then(render).catch(() => { $("headline").textContent = "The app could not be reached. Reload the page."; });
