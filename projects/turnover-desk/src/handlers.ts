// The Lambda business logic. AWS adapters (src/lambda.ts) and the in-process runtime (src/runtime.ts) both call it.
import { HOMES, type Message, type WorkOrder } from "./domain.ts";
import { type Chat, readMessage } from "./model.ts";
import { decide } from "./policy.ts";

export class BadRequest extends Error {}

export interface Store {
  get(id: string): Promise<WorkOrder | undefined>;
  putIfNew(order: WorkOrder): Promise<boolean>;
}
export interface Queue { send(m: Message): Promise<void> }

export async function ingest(input: { id?: unknown; homeId?: unknown; text?: unknown }, queue: Queue): Promise<Message> {
  const id = String(input.id ?? "").slice(0, 64);
  const homeId = String(input.homeId ?? "");
  const text = String(input.text ?? "").trim();
  if (!/^[\w-]+$/.test(id)) throw new BadRequest("id must be the sender's message id");
  if (!HOMES.some((h) => h.id === homeId)) throw new BadRequest("unknown home");
  if (!text || text.length > 600) throw new BadRequest("message must be 1 to 600 characters");
  const message = { id, homeId, text };
  await queue.send(message);
  return message;
}

export async function triage(message: Message, deps: { store: Store; chat: Chat; visitor: string }, attempt = 1): Promise<{ duplicate: boolean; order: WorkOrder }> {
  // At-least-once delivery: look before paying for a model call, then write conditionally.
  const seen = await deps.store.get(message.id);
  if (seen) return { duplicate: true, order: seen };
  const home = HOMES.find((h) => h.id === message.homeId)!;
  const read = await readMessage(message.text, deps.chat, deps.visitor);
  const decision = decide(message.text, read, home);
  const order: WorkOrder = {
    ...message, ...decision,
    notes: [...read.notes, ...decision.notes],
    summary: read.summary, evidence: read.evidence, source: read.source, attempts: attempt,
    status: decision.needsApproval ? "awaiting_approval" : decision.urgency === "none" ? "answered" : "dispatched",
  };
  const fresh = await deps.store.putIfNew(order);
  return { duplicate: !fresh, order };
}
