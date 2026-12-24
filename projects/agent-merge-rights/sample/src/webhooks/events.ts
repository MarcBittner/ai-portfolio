export type EventName = "call.started" | "call.transferred" | "call.ended";

export interface CallEvent {
  name: EventName;
  callId: string;
  at: number;
  sequence: number;
}

export interface Subscription {
  url: string;
  names: EventName[];
  paused: boolean;
}

export const MAX_BATCH = 10;

export function wants(subscription: Subscription, event: CallEvent): boolean {
  return !subscription.paused && (subscription.names.length === 0 || subscription.names.includes(event.name));
}

export function inOrder(events: CallEvent[]): CallEvent[] {
  return [...events].sort((left, right) => left.sequence - right.sequence);
}

export function batches(events: CallEvent[]): CallEvent[][] {
  const result: CallEvent[][] = [];
  for (const event of inOrder(events)) {
    const last = result.at(-1);
    if (last === undefined || last.length >= MAX_BATCH) result.push([event]);
    else last.push(event);
  }
  return result;
}

/** A receiver may get an event twice. It keeps the highest sequence for each call. */
export function isNew(seen: Map<string, number>, event: CallEvent): boolean {
  const known = seen.get(event.callId);
  if (known !== undefined && event.sequence <= known) return false;
  seen.set(event.callId, event.sequence);
  return true;
}
