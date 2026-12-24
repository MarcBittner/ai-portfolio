type Status = "stopped" | "unknown" | "rejected" | "completed" | "refunded";
type Account = "customer" | "onramp" | "wallet" | "partnerA" | "partnerB" | "recipient";

interface Transfer {
  id: string;
  recipient: string;
  cents: number;
  status: Status;
  partner: "A" | "B";
  position: Record<Account, number>;
  bankPayments: number;
  requests: { A: number; B: number };
  history: { seq: number; type: string; step: string; detail: string }[];
  postings: { seq: number; step: string; from: Account; to: Account; cents: number }[];
}

const NAMES: Record<Account, string> = {
  customer: "Customer's USD balance",
  onramp: "On-ramp",
  wallet: "Our USDC wallet",
  partnerA: "Payout partner A",
  partnerB: "Payout partner B",
  recipient: "Recipient's bank",
};
const LABELS: Record<Status, string> = {
  stopped: "worker stopped", unknown: "outcome unknown", rejected: "rejected", completed: "paid", refunded: "refunded",
};

const STEPS: Record<string, string> = {
  check: "ask the partner what happened", resend: "resend with the same key", reroute: "send through partner B",
  refund: "refund the customer", restart: "restart the worker",
};
const OFFLINE = "The server did not answer. Check your connection and try again. Pressing the same button again is safe.";

const el = <T extends Element>(q: string) => document.querySelector(q) as T;
const newKey = () => [...crypto.getRandomValues(new Uint8Array(16))].map((b) => b.toString(16).padStart(2, "0")).join("");
const money = (cents: number) => (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });

let transfers: Transfer[] = [];
let selected = "";
let working = false;
let visit = "new";
try { visit = sessionStorage.getItem("visit") ?? visit; } catch { /* storage is blocked */ }
let message: { text: string; no: boolean } | null = null;

function node(tag: string, text = "", cls = ""): HTMLElement {
  const n = document.createElement(tag);
  n.textContent = text;
  if (cls) n.className = cls;
  return n;
}

function button(text: string, onClick: () => unknown, cls = ""): HTMLButtonElement {
  const b = node("button", text, cls) as HTMLButtonElement;
  b.type = "button";
  b.onclick = onClick;
  return b;
}

function table(head: string[], rows: string[][]): HTMLElement {
  const t = node("table");
  const tr = (cells: string[], tag: string) => {
    const r = node("tr");
    r.append(...cells.map((c, i) => {
      const cell = node(tag, c);
      if (tag === "td") cell.dataset.label = head[i];
      return cell;
    }));
    return r;
  };
  t.append(tr(head, "th"), ...rows.map((r) => tr(r, "td")));
  const box = node("div", "", "scroll");
  box.append(t);
  return box;
}

function headline(t: Transfer): string {
  const sum = money(t.cents);
  switch (t.status) {
    case "unknown":
      return `Partner ${t.partner} did not answer. ${sum} left our wallet and we do not know if the bank was paid.`;
    case "stopped":
      return `Our worker stopped after it called partner ${t.partner}. ${sum} left our wallet and no answer was written down.`;
    case "rejected":
      return `Partner ${t.partner} rejected the payout. It still holds ${sum} in USDC. It is now safe to move the money.`;
    case "completed":
      return `The bank was paid ${sum} through partner ${t.partner}.`;
    case "refunded":
      return `The customer has the ${sum} back. The bank was not paid.`;
  }
}

function hint(t: Transfer): string {
  switch (t.status) {
    case "unknown":
      if (t.history.some((h) => h.type === "no_record")) {
        return `Next: resend to partner ${t.partner} with the same key. If the first request did arrive, the partner will not pay again.`;
      }
      return t.history.some((h) => h.type === "refused")
        ? `Next: ask partner ${t.partner}. If it has no record of the payout, resend with the same key.`
        : "Try the tempting move first: press “Send through partner B”. It is refused, and you see why. Then ask partner A.";
    case "stopped":
      return "Next: restart the worker. It reads its history, skips the finished steps and repeats the payout request with the same key.";
    case "rejected":
      return "Next: pay through partner B, or give the customer the dollars back.";
    default:
      return "Nothing left to do here. For another problem, choose one under “New transfer” and press “Send transfer”.";
  }
}

function actionsFor(t: Transfer): [string, string][] {
  const ask: [string, string] = ["check", `Ask partner ${t.partner} what happened`];
  const resend: [string, string] = ["resend", `Resend to partner ${t.partner}, same key`];
  const other: [string, string] = ["reroute", "Send through partner B"];
  const refund: [string, string] = ["refund", "Refund the customer"];
  if (t.status === "unknown") return [ask, resend, other, refund];
  if (t.status === "rejected") return [other, refund];
  if (t.status === "stopped") return [["restart", "Restart worker"], other];
  return [];
}

/** What the last button did, read from the history the server sent back. */
function outcome(t: Transfer, action: string): string {
  const last = t.history.at(-1);
  if (last?.type === "no_record") {
    return `Partner ${t.partner} has no record of this payout. That does not prove the bank was not paid: the request may still be on its way. Resend with the same key, or ask again.`;
  }
  const paid = t.status === "completed";
  const answer = `Partner ${t.partner} answered: ${paid ? "paid" : "rejected"}.`;
  if (action === "refund") return "The money came back from the partner and is on the customer's balance again.";
  if (action === "reroute") return `The USDC came back from partner A and went to partner B. ${answer}`;
  if (action === "restart") {
    const since = t.history.map((h) => h.type).lastIndexOf("decision");
    const skipped = t.history.slice(since).filter((h) => h.type === "replayed").length;
    return `The worker skipped ${skipped} finished steps and repeated the payout request with the same key. ${answer}`;
  }
  return paid ? `${answer} The transfer is finished.` : `${answer} The bank was not paid, so another route is safe now.`;
}

function render(): void {
  el("#queue").replaceChildren(...transfers.map((t) => {
    const b = button("", () => { selected = t.id; message = null; render(); });
    b.append(node("b", t.id), node("b", money(t.cents)), node("span", t.recipient),
      node("span", LABELS[t.status], `chip ${t.status}`));
    b.setAttribute("aria-current", String(t.id === selected));
    return b;
  }));

  const t = transfers.find((x) => x.id === selected);
  if (!t) return;
  const card = node("div", "", "card");
  card.append(node("p", `${t.id} to ${t.recipient}`), node("h2", headline(t)), node("p", hint(t), "hint"));

  const actions = node("div", "", "actions");
  actions.append(...actionsFor(t).map(([action, text], i) =>
    button(text, () => act(t.id, action), i === 0 ? "primary" : "")));
  if (message) card.append(messageBox());
  card.append(actions);

  const path = node("ul", "", "path");
  for (const account of Object.keys(NAMES) as Account[]) {
    const cents = t.position[account];
    if (account === "onramp" && cents === 0) continue;
    const li = node("li", "", cents ? "here" : "");
    li.append(node("span", NAMES[account]), node("b", money(cents)));
    path.append(li);
  }
  card.append(node("h3", "Where the money is, by our ledger"), path);
  if (t.status === "completed" || t.status === "refunded") {
    const sent = (["A", "B"] as const).filter((p) => t.requests[p])
      .map((p) => `partner ${p}: ${t.requests[p]}`).join(", ");
    card.append(node("p", `Payout requests received (${sent}). Bank payments in the partners' records: ${t.bankPayments}.`));
  }

  el("#detail").replaceChildren(card);

  const record = node("div", "", "card");
  const history = table(["#", "Event", "Step", "Detail"],
      t.history.map((h, i) => [String(i + 1), h.detail.endsWith(": rejected") ? "rejected" : h.type.replace("_", " "), STEPS[h.step] ?? h.step, h.detail]));
  history.classList.add("history");
  record.append(node("h2", `The record of ${t.id}`), node("h3", "Workflow history"), history,
    node("h3", "Ledger (append-only)"),
    table(["Step", "From", "To", "Amount"],
      t.postings.map((p) => [p.step, NAMES[p.from], NAMES[p.to], money(p.cents)])));
  el("#record").replaceChildren(record);
}

function messageBox(): HTMLElement {
  const box = node("div", message!.text, `message${message!.no ? " no" : ""}`);
  box.setAttribute("role", "status");
  return box;
}

function request(url: string, init: RequestInit = {}): Promise<Response> {
  return fetch(url, {
    ...init,
    headers: { ...init.headers as Record<string, string>, "x-visit": visit },
    signal: AbortSignal.timeout(10_000),
  });
}

async function load(): Promise<void> {
  try {
    const res = await request("/api/transfers");
    if (!res.ok) throw new Error(String(res.status));
    const data = await res.json() as { visit: string; recipients: string[]; transfers: Transfer[] };
    visit = data.visit;
    try { sessionStorage.setItem("visit", visit); } catch { /* storage is blocked: the visit lasts until a reload */ }
    transfers = data.transfers;
    if (!transfers.some((t) => t.id === selected)) selected = transfers[0]?.id ?? "";
    const list = el<HTMLSelectElement>('[name="recipient"]');
    if (!list.options.length) list.append(...data.recipients.map((r) => new Option(r, r)));
    render();
  } catch {
    if (transfers.length) {
      message = { text: OFFLINE, no: true };
      render();
      return;
    }
    const card = node("div", "", "card");
    card.append(node("p", OFFLINE), button("Load the transfers again", () => load(), "primary"));
    el("#detail").replaceChildren(card);
  }
}

async function post(url: string, body?: object, headers: Record<string, string> = {}) {
  try {
    const res = await request(url, {
      method: "POST",
      headers: body ? { "content-type": "application/json", ...headers } : headers,
      body: body && JSON.stringify(body),
    });
    return { code: res.status, data: await res.json() };
  } catch {
    return { code: 0, data: { error: OFFLINE } };
  }
}

const problem = (code: number, error: string) => ({
  text: code === 409 || code === 422 ? `Refused (${code}). ${error}` : error, no: true,
});

/** One request at a time: the buttons stay off until the new state is on the screen. */
async function busy(job: () => Promise<void>): Promise<void> {
  if (working) return;
  working = true;
  document.querySelectorAll<HTMLButtonElement>("button").forEach((b) => (b.disabled = true));
  try {
    await job();
  } finally {
    working = false;
    document.querySelectorAll<HTMLButtonElement>("button").forEach((b) => (b.disabled = false));
  }
}

const act = (id: string, action: string) => busy(async () => {
  const { code, data } = await post(`/api/transfers/${id}/actions`, { action });
  message = code === 200 ? { text: outcome(data as Transfer, action), no: false } : problem(code, data.error);
  await load();
});

// The key stays the same until the server answers, so that a retry after a lost connection cannot send twice.
let pending: { form: string; key: string } | null = null;

el<HTMLFormElement>("#new").onsubmit = (event) => {
  event.preventDefault();
  const form = new FormData(event.target as HTMLFormElement);
  const body = {
    recipient: form.get("recipient"),
    cents: Math.round(Number(form.get("amount")) * 100),
    behaviour: form.get("behaviour"),
  };
  const text = JSON.stringify(body);
  if (pending?.form !== text) pending = { form: text, key: newKey() };
  const { key } = pending;
  void busy(async () => {
    const { code, data } = await post("/api/transfers", body, { "idempotency-key": key });
    if (code && code < 500) pending = null;
    // 424 still created the transfer: the partner is the one that did not answer.
    const created = code === 201 || code === 424;
    if (created) selected = data.id;
    message = created ? null : problem(code, data.error);
    await load();
    el("#detail").scrollIntoView({ behavior: "smooth" });
  });
};

el<HTMLButtonElement>("#reset").onclick = () => busy(async () => {
  const { code, data } = await post("/api/reset");
  message = code === 200 ? { text: "The sample data is back to the start.", no: false } : problem(code, data.error);
  if (code === 200) selected = "";
  await load();
});

void load();
