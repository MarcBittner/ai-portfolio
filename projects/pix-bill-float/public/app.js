const $ = (id) => document.getElementById(id);
const brl = (c) => (c / 100).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const visitor = crypto.randomUUID();
let businesses = [], current, payKey, notices = 0;

async function api(path, extra = {}) {
  $("error").textContent = "";
  const res = await fetch("/api/" + path, {
    method: "POST",
    headers: { "content-type": "application/json", "x-visitor": visitor },
    body: JSON.stringify({ business: current.id, code: $("code").value, days: Number($("days").value), ...extra }),
  });
  const data = await res.json();
  if (!res.ok) { $("error").textContent = data.error; throw new Error(data.error); }
  return data;
}

const el = (tag, text, cls) => {
  const n = document.createElement(tag);
  n.textContent = text;
  if (cls) n.className = cls;
  return n;
};

function render(s) {
  $("balance").textContent = brl(s.balanceCents);
  $("limit").textContent = brl(s.limitCents);
  $("available").textContent = brl(s.availableCents);
  $("day").textContent = s.day;
  $("events").replaceChildren(...s.events.map((e) => el("li", e)));
  $("loans").replaceChildren(...s.loans.map((l) => {
    const d = el("div", `${l.payee}: ${brl(l.principalCents + l.feeCents)}, due day ${l.dueDay}, ${l.status} `, "loan");
    if (l.status !== "repaid") {
      const b = el("button", "Repay by Pix");
      b.onclick = async () => {
        const endToEndId = `E2E${++notices}-${l.id}`;
        await api("webhook", { loanId: l.id, endToEndId });
        render((await api("webhook", { loanId: l.id, endToEndId })).state);
      };
      d.append(b);
    }
    return d;
  }));
  const g = s.ledger;
  $("ledger").textContent = `receivable ${g.receivableCents}\nsettlement ${g.settlementCents}\nfee income ${g.feeIncomeCents}\n\n` +
    g.entries.map((e) => `${e.ref}  ${e.lines.map((l) => `${l.account} ${l.cents}`).join("  ")}`).join("\n");
}

function chart(flow) {
  const values = flow.flatMap((f) => [f.withCents, f.withoutCents, 0]);
  const min = Math.min(...values), max = Math.max(...values, min + 1);
  const x = (i) => 10 + (i * 580) / (flow.length - 1);
  const y = (v) => 165 - ((v - min) * 150) / (max - min);
  const line = (key, color, dash) =>
    `<polyline fill="none" stroke="${color}" stroke-width="3" stroke-dasharray="${dash}" points="${flow.map((f, i) => `${x(i)},${y(f[key])}`).join(" ")}"/>`;
  $("chart").innerHTML = `<line x1="10" x2="590" y1="${y(0)}" y2="${y(0)}" stroke="#999"/><text x="12" y="${y(0) - 4}" font-size="11">zero</text>` +
    line("withoutCents", "#a4341f", "6 5") + line("withCents", "#0b7a5c", "0");
  const low = (k) => Math.min(...flow.map((f) => f[k]));
  $("flowNote").textContent = `Lowest point: ${brl(low("withoutCents"))} paying from cash today (dashed), ${brl(low("withCents"))} on the ${$("days").value}-day credit (solid). Assumes 55% of sales goes to costs.` + (low("withCents") < 0 ? " A longer term keeps more cash on hand." : "");
}

async function quote() {
  const { quote: q, state } = await api("quote");
  render(state);
  const d = q.decision;
  $("offer").hidden = false;
  $("summary").textContent = `${q.payee} (${q.city}) · ${brl(q.amountCents)}. ` +
    (d.approved ? `Approved: repay ${brl(d.totalCents)} by day ${q.dueDay} (fee ${brl(d.feeCents)}).` : "Not approved.");
  $("checks").replaceChildren(...d.checks.map((c) => el("li", `${c.rule}: ${c.detail}`, c.ok ? "ok" : "no")));
  chart(q.flow);
  $("pay").disabled = !d.approved;
  $("again").hidden = true;
  $("receipt").textContent = "";
  $("explanation").textContent = "";
  payKey = crypto.randomUUID();
}

async function pay() {
  const out = await api("pay", { key: payKey });
  render(out.state);
  $("receipt").textContent = out.replayed
    ? `Same request again: still one Pix, ${brl(out.loan.principalCents)} to ${out.loan.payee}.`
    : `Sent ${brl(out.loan.principalCents)} by Pix to ${out.loan.payee}.`;
  $("pay").disabled = true;
  $("again").hidden = false;
}

async function choose(b) {
  current = b;
  for (const n of $("businesses").children) n.setAttribute("aria-pressed", String(n.dataset.id === b.id));
  $("what").textContent = b.what;
  $("code").value = b.code;
  $("offer").hidden = true;
  render((await api("state")).state);
}

$("quote").onclick = quote;
$("pay").onclick = pay;
$("again").onclick = pay;
$("days").oninput = () => { $("daysOut").textContent = $("days").value; $("offer").hidden = true; };
$("code").oninput = () => { $("offer").hidden = true; };
$("explain").onclick = async () => {
  $("explanation").textContent = "Asking…";
  const out = await api("explain");
  $("explanation").textContent = `${out.text} [${out.source}]`;
};
for (const b of document.querySelectorAll("[data-advance]")) {
  b.onclick = async () => { $("offer").hidden = true; render((await api("advance", { days: Number(b.dataset.advance) })).state); };
}
$("reset").onclick = async () => { $("offer").hidden = true; render((await api("reset")).state); };

// api() has already shown the message on screen.
addEventListener("unhandledrejection", (e) => e.preventDefault());

(async () => {
  businesses = await (await fetch("/api/businesses")).json();
  $("businesses").replaceChildren(...businesses.map((b) => {
    const n = el("button", `${b.name} · ${b.trade}, ${b.city}`);
    n.dataset.id = b.id;
    n.onclick = () => choose(b);
    return n;
  }));
  await choose(businesses[0]);
})();
