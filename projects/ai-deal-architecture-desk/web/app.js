const $ = (id) => document.getElementById(id);
const sid = sessionStorage.sid || (sessionStorage.sid = crypto.randomUUID());
let setup;

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}
function table(id, head, rows) {
  const t = $(id);
  t.replaceChildren();
  const tr = el("tr");
  head.forEach((h) => tr.append(el("th", h)));
  t.append(tr);
  rows.forEach((cells) => {
    const r = el("tr");
    cells.forEach((c) => {
      const td = el("td");
      if (c instanceof Node) td.append(c);
      else {
        td.textContent = c;
        if (String(c).length > 60) td.className = "wide";
      }
      r.append(td);
    });
    t.append(r);
  });
}
const tag = (text, cls) => el("span", text, "tag " + cls);
const list = (id, items) => $(id).replaceChildren(...items.map((x) => el("li", x)));
async function api(path, body) {
  const headers = { "x-session": sid, "content-type": "application/json" };
  const r = await fetch(path, body === undefined ? { headers } : { method: "POST", headers, body: JSON.stringify(body) });
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || "request failed " + r.status);
  return r;
}
const json = async (path, body) => (await api(path, body)).json();

let rows = [];
function showRisks() {
  table("risks", ["Requirement", "Verdict", "What the customer said", "Answer", "Validation test"],
    rows.map((r) => {
      const req = el("div", r.requirement);
      req.append(el("div", r.severity + " · " + r.asked_by.join(", ") + (r.found_by === "rules" ? "" : " · " + r.found_by), "muted"));
      return [req, tag(r.verdict, r.status), r.quotes.join(" "), r.answer, r.test];
    }));
}
async function assessNow() {
  const a = await json("/api/assess", { notes: $("notes").value });
  rows = a.rows;
  $("verdict").textContent = a.verdict;
  showRisks();
  $("silent").textContent = a.not_discussed.length ? "Ask next, not yet discussed: " + a.not_discussed.join(", ") + "." : "";
  $("unmatched").textContent = a.unmatched.length
    ? "Not mapped to a requirement: " + a.unmatched.map((u) => u.who + ": " + u.sentence).join(" / ") : "";
  const names = Object.fromEntries(a.architecture.nodes);
  $("arch").replaceChildren(...a.architecture.edges.map(([x, y, how]) => {
    const d = el("div", undefined, "link");
    d.append(el("b", names[x]), el("span", "↓ " + how), el("b", names[y]));
    return d;
  }));
  list("boundary", a.architecture.boundary);
  $("modelnote").textContent = "";
}
$("assess").onclick = assessNow;
$("model").onclick = async () => {
  await assessNow();
  $("model").disabled = true;
  $("modelnote").textContent = "Asking the model…";
  try {
    const m = await json("/api/model-read", { notes: $("notes").value });
    rows = rows.concat(m.added);
    showRisks();
    $("modelnote").textContent = "Source: " + m.source + ". Added " + m.added.length + ", rejected " + m.rejected + ".";
  } catch (e) {
    $("modelnote").textContent = e.message;
  }
  $("model").disabled = false;
};
$("brief").onclick = async () => {
  const r = await api("/api/brief", { notes: $("notes").value, account: setup.accounts[$("account").value].name, money: money() });
  const a = el("a");
  a.href = URL.createObjectURL(await r.blob());
  a.download = "architecture-brief.md";
  a.click();
};

async function showLog() {
  const v = await json("/api/agent/log");
  table("log", ["#", "Agent", "Tool", "Target", "Decision", "Reason", "Hash"],
    v.log.map((e) => [e.n, setup.agents[e.agent]?.label || e.agent, e.tool, e.target, tag(e.decision, e.decision), e.reason, e.hash.slice(0, 10)]));
  $("chain").replaceChildren(v.log.length ? tag(v.chain_ok ? "hash chain intact" : "hash chain broken", v.chain_ok ? "allowed" : "denied") : "");
  $("pending").replaceChildren(...(v.pending.length ? v.pending.map((p) => {
    const d = el("div", undefined, "row");
    d.append(el("span", "#" + p.id + " " + p.tool + " for " + p.target));
    [["Approve", true], ["Reject", false]].forEach(([label, ok]) => {
      const b = el("button", label);
      b.onclick = async () => {
        try {
          const out = await json("/api/agent/approve", { id: p.id, approver: $("approver").value, ok });
          $("result").replaceChildren(tag(out.decision, out.decision), " " + (out.result || "Nothing was sent or changed."));
        } catch (e) {
          $("result").textContent = typeof e.message === "string" ? e.message : "Enter the approver's name.";
        }
        showLog();
      };
      d.append(b);
    });
    return d;
  }) : [el("p", "Nothing is waiting.", "muted")]));
}
function showScopes() {
  const a = setup.agents[$("agent").value];
  $("scopes").textContent = "Scopes: " + a.scopes.join(", ") + ". Runs in: " + a.region + ".";
}
$("agent").onchange = showScopes;
$("call").onclick = async () => {
  const r = await json("/api/agent/call", { agent: $("agent").value, tool: $("tool").value, target: $("target").value, eu_only: $("eu").checked });
  $("result").replaceChildren(tag(r.decision, r.decision), " " + (r.result || r.reason));
  showLog();
};
$("reset").onclick = async () => {
  await json("/api/agent/reset", {});
  $("result").textContent = "";
  showLog();
};
$("list").onclick = async () => {
  const r = await fetch("/mcp", {
    method: "POST",
    headers: { "content-type": "application/json", "x-agent": $("agent").value, "x-session": sid },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/list" }),
  });
  $("rpc").textContent = JSON.stringify(await r.json(), null, 1);
};

const FIELDS = [
  ["seats", "Seller seats", 900], ["price_per_seat_month", "Assumed price per seat a month ($)", 120],
  ["platform_fee_year", "Platform fee a year ($)", 30000], ["rollout_cost", "Rollout cost, once ($)", 80000],
  ["engineers", "Engineers to build", 6], ["engineer_cost_year", "Loaded cost per engineer ($)", 210000],
  ["build_months", "Months to build", 12], ["run_engineers", "Engineers to run it after", 3],
  ["model_cost_seat_month", "Model cost per seat a month ($)", 14], ["infra_year", "Infrastructure a year ($)", 90000],
  ["hours_saved_week", "Hours saved per seller a week", 2], ["seller_hour_cost", "Cost of a seller hour ($)", 70],
  ["adoption", "Adoption (0 to 1)", 0.6],
];
function money() {
  return Object.fromEntries(FIELDS.map(([k]) => [k, Number($("f_" + k).value)]));
}
const usd = (n) => (n < 0 ? "-$" : "$") + Math.abs(n).toLocaleString("en-US");
async function compare() {
  let c;
  try {
    c = await json("/api/tco", money());
  } catch {
    $("rec").textContent = "Check the figures: one is out of range.";
    return;
  }
  $("rec").textContent = "On these assumptions: " + c.recommend + ", ahead by " + usd(c.margin) + " over three years";
  table("costs", ["Option", "3-year cost", "3-year value", "Net", "Live in month"],
    ["buy", "build"].map((k) => [k === "buy" ? "Buy the platform" : "Build in house", usd(c.options[k].cost), usd(c.options[k].value), usd(c.options[k].net), c.options[k].live_month ?? "not within 3 years"]));
  table("sens", ["If", "Better option", "Changes the answer?"],
    c.sensitivity.map((s) => [s.case, s.winner, s.changes ? tag("yes", "held") : "no"]));
  $("breakeven").textContent = c.build_wins_from_seats
    ? "With the other figures unchanged, building comes out ahead from about " + c.build_wins_from_seats.toLocaleString("en-US") + " seats."
    : "With the other figures unchanged, building does not come out ahead at up to 100,000 seats.";
  list("measures", c.measures);
}
$("compare").onclick = compare;

function pick() {
  const a = setup.accounts[$("account").value];
  $("notes").value = a.notes;
  $("f_seats").value = a.seats;
  $("f_engineers").value = a.engineers;
  assessNow();
  compare();
}

(async () => {
  $("inputs").append(...FIELDS.map(([k, label, v]) => {
    const l = el("label", label);
    const i = el("input");
    Object.assign(i, { id: "f_" + k, type: "number", value: v, step: "any", min: 0 });
    l.append(i);
    return l;
  }));
  setup = await json("/api/setup");
  const fill = (id, obj, label) => $(id).append(...Object.entries(obj).map(([k, v]) => new Option(label(k, v), k)));
  fill("account", setup.accounts, (k, v) => v.name);
  fill("agent", setup.agents, (k, v) => v.label);
  fill("tool", setup.tools, (k) => k);
  $("account").onchange = pick;
  document.querySelectorAll("#tabs button").forEach((b) => (b.onclick = () => {
    document.querySelectorAll("#tabs button").forEach((x) => x.classList.toggle("on", x === b));
    document.querySelectorAll("main section").forEach((s) => (s.hidden = s.id !== b.dataset.tab));
  }));
  showScopes();
  showLog();
  pick();
})();
