import type { Both, Evaluation, Item, Message, Reading, Released, Sample, Sheet, Side, Value } from "./types";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "The desk did not answer. Your work is still in this tab. Try again.");
  }
  if (!r.ok) {
    const d = await r.json().catch(() => null);
    throw new ApiError(r.status, typeof d?.detail === "string" ? d.detail : `The desk answered with error ${r.status}.`);
  }
  return r.json();
}

// Only what the server needs; translations and sample replies stay in the tab.
export const wire = (i: Item) => ({
  sku: i.sku, name: i.name, unit: i.unit, qty: i.qty, max_price: i.max_price, max_lead: i.max_lead, required: i.required,
  messages: i.messages.map(({ id, side, date, text, readings }: Message) => ({ id, side, date, text, readings: readings ?? [] })),
  decisions: i.decisions, erp: { version: i.erp.version, record: i.erp.record }, released: i.released ?? null,
});

type Erp = { version: number; record: Record<string, Value>; log: string[]; replay?: boolean };
export type Pasted = {
  messages: { who: string; date: string; text: string }[]; speakers: { name: string; side: Side | "" }[];
  record: Record<string, Value>;
};

export const api = {
  sample: () => call<Sample>("/api/sample"),
  evaluate: (items: Item[]) => call<Evaluation[]>("/api/evaluate", { items: items.map(wire) }),
  release: (tab: string, item: Item, fault: string) =>
    call<{ erp: Erp; released: Released; sheet: Sheet }>("/api/release", { tab, item: wire(item), fault }),
  readErp: (tab: string, item: Item) => call<Erp>("/api/erp/read", { tab, item: wire(item) }),
  paste: (conversation: string, erp: string) => call<Pasted>("/api/paste", { conversation, erp }),
  message: (text: string) =>
    call<{ translation: string | null; readings: Reading[]; label: string | null; note: string }>("/api/model/message", { text }),
  draft: (item: Item, to: "client" | "factory") =>
    call<{ text: string; label: string | null; note: string }>("/api/model/draft", { item: wire(item), to }),
};
export type { Both };
