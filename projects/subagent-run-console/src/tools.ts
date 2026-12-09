import { CUSTOMERS, OPEN_SLOTS, PRICE_BOOK } from "./data";
import { AgentName } from "./types";

export interface Ledger {
  /** Side effects by idempotency key: the provider's own dedupe, which survives a worker crash. */
  applied: Map<string, unknown>;
  sent: { to: string; text: string }[];
  bookings: { to: string; slot: string }[];
  refunds: number;
}

export const newLedger = (): Ledger => ({ applied: new Map(), sent: [], bookings: [], refunds: 0 });

interface Tool {
  description: string;
  sideEffect: boolean;
  params: Record<string, "string" | "number">;
  run: (args: any, ledger: Ledger) => unknown;
}

export const TOOLS: Record<string, Tool> = {
  "crm.lookup": {
    description: "Find a customer by phone number",
    sideEffect: false,
    params: { phone: "string" },
    run: (a) => CUSTOMERS[a.phone] ?? { name: "New caller", note: "No history", visits: 0 },
  },
  "calendar.openSlots": {
    description: "List open visit slots",
    sideEffect: false,
    params: {},
    run: () => OPEN_SLOTS,
  },
  "calendar.book": {
    description: "Book a visit",
    sideEffect: true,
    params: { phone: "string", slot: "string" },
    run: (a, l) => { l.bookings.push({ to: a.phone, slot: a.slot }); return { booked: a.slot }; },
  },
  "pricebook.quote": {
    description: "Price a job from the owner's price book",
    sideEffect: false,
    params: { job: "string" },
    run: (a) => ({ usd: PRICE_BOOK[a.job] ?? null }),
  },
  "sms.send": {
    description: "Send a text to the customer",
    sideEffect: true,
    params: { phone: "string", text: "string" },
    run: (a, l) => { l.sent.push({ to: a.phone, text: a.text }); return { delivered: true }; },
  },
  "billing.refund": {
    description: "Refund a payment",
    sideEffect: true,
    params: { phone: "string", usd: "number" },
    run: (_a, l) => { l.refunds++; return { refunded: true }; },
  },
};

export const AGENTS: Record<AgentName, { job: string; tools: string[] }> = {
  coordinator: { job: "Plans the run, starts subagents, merges their results", tools: [] },
  triage: { job: "Decides what the customer wants and whether it is urgent", tools: [] },
  history: { job: "Pulls the customer's record", tools: ["crm.lookup"] },
  scheduler: { job: "Finds and books a visit", tools: ["calendar.openSlots", "calendar.book"] },
  quoter: { job: "Prices the job from the price book", tools: ["pricebook.quote"] },
  writer: { job: "Drafts and sends the reply", tools: ["sms.send"] },
};

/** Every proposed call passes here before anything runs, whatever the model asked for. */
export function checkCall(agent: AgentName, tool: string, args: Record<string, unknown>): string | null {
  const t = TOOLS[tool];
  if (!t) return `no tool named ${tool}`;
  if (!AGENTS[agent].tools.includes(tool)) return `${agent} is not allowed to call ${tool}`;
  for (const [name, type] of Object.entries(t.params)) {
    if (typeof args[name] !== type) return `${tool}: ${name} must be a ${type}`;
  }
  const extra = Object.keys(args).filter((k) => !(k in t.params));
  return extra.length ? `${tool}: unknown argument ${extra.join(", ")}` : null;
}
