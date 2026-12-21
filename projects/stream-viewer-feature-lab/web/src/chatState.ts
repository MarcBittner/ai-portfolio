export interface ChatMsg {
  id: number;
  user: string;
  text: string;
  kind: "viewer" | "you";
  t: number;
}

export function mergeMessages(existing: ChatMsg[], incoming: ChatMsg[], max = 200): ChatMsg[] {
  const byId = new Map<number, ChatMsg>();
  for (const m of [...existing, ...incoming]) byId.set(m.id, m);
  return [...byId.values()].sort((a, b) => a.id - b.id).slice(-max);
}

export function lastId(msgs: ChatMsg[]): number {
  return msgs.length ? (msgs[msgs.length - 1] as ChatMsg).id : 0;
}

export function formatViewers(n: number): string {
  if (n < 1000) return String(n);
  if (n < 10000) return (n / 1000).toFixed(1) + "K";
  return Math.round(n / 1000) + "K";
}

export function describeError(status: number, body: { message?: string; retry_after?: number | null } | null): string {
  if (status >= 500 || !body?.message) return "Chat is unavailable right now. Your message was not sent.";
  return body.message;
}
