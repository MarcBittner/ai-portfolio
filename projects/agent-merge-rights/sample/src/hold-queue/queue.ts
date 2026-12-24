export type Priority = "urgent" | "normal" | "callback";

export interface Waiting {
  callId: string;
  priority: Priority;
  joinedAt: number;
  lastMessageAt: number;
  callbackOffered: boolean;
}

export interface Speaker {
  say(callId: string, text: string): void;
  offerCallback(callId: string): void;
}

export const MESSAGE_EVERY_MS = 30_000;
export const OFFER_CALLBACK_AFTER_MS = 180_000;
export const URGENT_BONUS_MS = 600_000;
export const MAX_QUEUE = 50;

export function rank(waiting: Waiting, now: number): number {
  const waited = now - waiting.joinedAt;
  if (waiting.priority === "urgent") return waited + URGENT_BONUS_MS;
  if (waiting.priority === "callback") return waited / 2;
  return waited;
}

export function join(queue: Waiting[], callId: string, priority: Priority, now: number): Waiting[] {
  if (queue.length >= MAX_QUEUE) return queue;
  if (queue.some((entry) => entry.callId === callId)) return queue;
  return [...queue, { callId, priority, joinedAt: now, lastMessageAt: now, callbackOffered: false }];
}

export function next(queue: Waiting[], now: number): Waiting | null {
  let best: Waiting | null = null;
  for (const entry of queue) {
    if (best === null || rank(entry, now) > rank(best, now)) best = entry;
  }
  return best;
}

export function leave(queue: Waiting[], callId: string): Waiting[] {
  return queue.filter((entry) => entry.callId !== callId);
}

export function position(queue: Waiting[], callId: string, now: number): number {
  const own = queue.find((entry) => entry.callId === callId);
  if (own === undefined) return 0;
  let ahead = 0;
  for (const entry of queue) {
    if (rank(entry, now) > rank(own, now)) ahead += 1;
  }
  return ahead + 1;
}

export function expectedWait(place: number, freeAgents: number, averageCallMs: number): number {
  if (freeAgents <= 0) return place * averageCallMs;
  return Math.max(0, ((place - freeAgents) * averageCallMs) / freeAgents);
}

export function keepCompany(queue: Waiting[], now: number, speaker: Speaker): Waiting[] {
  return queue.map((entry) => {
    if (now - entry.joinedAt >= OFFER_CALLBACK_AFTER_MS && !entry.callbackOffered) {
      speaker.offerCallback(entry.callId);
      return { ...entry, callbackOffered: true, lastMessageAt: now };
    }
    if (now - entry.lastMessageAt >= MESSAGE_EVERY_MS) {
      speaker.say(entry.callId, `You are number ${position(queue, entry.callId, now)} in the queue.`);
      return { ...entry, lastMessageAt: now };
    }
    return entry;
  });
}
