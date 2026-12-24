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

const el = <T extends Element>(q: string) => document.querySelector(q) as T;
const money = (cents: number) => (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });

let transfers: Transfer[] = [];
let selected = "";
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
    r.append(...cells.map((c) => node(tag, c)));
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
      return `The worker stopped after calling partner ${t.partner}. ${sum} is out and no answer was written down.`;
    case "rejected":
      return `Partner ${t.partner} rejected the payout. ${sum} is still held there as USDC. It is now safe to move it.`;
    case "completed":
      return `The bank was paid ${sum} through partner ${t.partner}.`;
    case "refunded":
      return `The customer has the ${sum} back. The bank was not paid.`;
  }
}

function actionsFor(t: Transfer): [string, string][] {
  const ask: [string, string] = ["check", `Ask partner ${t.partner} what happened`];
  const resend: [string, string] = ["resend", `Resend to partner ${t.partner}`];
  const other: [string, string] = ["reroute", "Send through partner B"];
  const refund: [string, string] = ["refund", "Refund the customer"];
  if (t.status === "unknown") return [ask, resend, ...(t.partner === "A" ? [other] : []), refund];
  if (t.status === "rejected") return [...(t.partner === "A" ? [other] : []), refund];
  if (t.status === "stopped") return [["restart", "Restart worker"], ...(t.partner === "A" ? [other] : [])];
  return [];
}

function render(): void {
  el("#queue").replaceChildren(...transfers.map((t) => {
    const b = button("", () => { selected = t.id; message = null; render(); });
    b.append(node("b", `${t.id} · ${money(t.cents)}`), node("br"), node("span", t.recipient), node("br"),
      node("span", LABELS[t.status], `chip ${t.status}`));
    b.setAttribute("aria-current", String(t.id === selected));
    return b;
  }));

  const t = transfers.find((x) => x.id === selected);
  if (!t) return;
  const card = node("div", "", "card");
  card.append(node("span", LABELS[t.status], `chip ${t.status}`), node("h2", headline(t)),
    node("p", `${t.id} to ${t.recipient}`));

  const path = node("ul", "", "path");
  for (const account of Object.keys(NAMES) as Account[]) {
    const cents = t.position[account];
    if (account === "onramp" && cents === 0) continue;
    const li = node("li", "", cents ? "here" : "");
    li.append(node("span", NAMES[account]), node("b", money(cents)));
    path.append(li);
  }
  card.append(node("h3", "Where this transfer's money is, by our ledger"), path);
  if (t.status === "completed" || t.status === "refunded") {
    const sent = (["A", "B"] as const).filter((p) => t.requests[p])
      .map((p) => `partner ${p}: ${t.requests[p]}`).join(", ");
    card.append(node("p", `Payout requests received (${sent}). Bank payments in the partners' records: ${t.bankPayments}.`));
  }

  const actions = node("div", "", "actions");
  actions.append(...actionsFor(t).map(([action, text], i) =>
    button(text, () => act(t.id, action), i === 0 ? "primary" : "")));
  card.append(actions);
  if (message) card.append(node("div", message.text, `message${message.no ? " no" : ""}`));

  card.append(node("h3", "Workflow history"),
    table(["#", "Event", "Step", "Detail"],
      t.history.map((h) => [String(h.seq), h.type.replace("_", " "), h.step, h.detail])),
    node("h3", "Ledger (append-only)"),
    table(["Step", "From", "To", "Amount"],
      t.postings.map((p) => [p.step, NAMES[p.from], NAMES[p.to], money(p.cents)])));
  el("#detail").replaceChildren(card);
}

async function load(): Promise<void> {
  const data = await (await fetch("/api/transfers")).json() as { recipients: string[]; transfers: Transfer[] };
  transfers = data.transfers;
  if (!transfers.some((t) => t.id === selected)) selected = transfers[0]?.id ?? "";
  const list = el<HTMLSelectElement>('[name="recipient"]');
  if (!list.options.length) list.append(...data.recipients.map((r) => new Option(r, r)));
  render();
}

async function send(url: string, body?: object, headers: Record<string, string> = {}) {
  const buttons = document.querySelectorAll<HTMLButtonElement>("button");
  buttons.forEach((b) => (b.disabled = true));
  try {
    const res = await fetch(url, {
      method: "POST",
      headers: body ? { "content-type": "application/json", ...headers } : headers,
      body: body && JSON.stringify(body),
    });
    return { code: res.status, data: await res.json() };
  } catch {
    return { code: 0, data: { error: "The server could not be reached. Try again." } };
  } finally {
    buttons.forEach((b) => (b.disabled = false));
  }
}

async function act(id: string, action: string): Promise<void> {
  const { code, data } = await send(`/api/transfers/${id}/actions`, { action });
  if (code === 200) {
    const last = (data as Transfer).history.at(-1);
    message = { text: last ? `Done. ${last.step}: ${last.detail}` : "Done.", no: false };
  } else {
    message = { text: `Refused (${code}). ${data.error}`, no: true };
  }
  await load();
}

el<HTMLFormElement>("#new").onsubmit = async (event) => {
  event.preventDefault();
  const form = new FormData(event.target as HTMLFormElement);
  const { code, data } = await send("/api/transfers", {
    recipient: form.get("recipient"),
    cents: Math.round(Number(form.get("amount")) * 100),
    behaviour: form.get("behaviour"),
  }, { "idempotency-key": crypto.randomUUID() });
  // 424 still created the transfer: the partner is the one that did not answer.
  const created = code === 201 || code === 424;
  if (created) selected = data.id;
  message = created ? null : { text: `Refused (${code}). ${data.error}`, no: true };
  await load();
  el("#detail").scrollIntoView({ behavior: "smooth" });
};

el<HTMLButtonElement>("#reset").onclick = async () => {
  await send("/api/reset");
  selected = "";
  message = null;
  await load();
};

void load();
