export type Message = {
  id: number;
  tenant: string;
  body: Record<string, unknown>;
  dedupeId: string;
  receiveCount: number;
  visibleAt: number;
};

export const VISIBILITY_SECONDS = 30;
export const MAX_RECEIVES = 3;

export class Queue {
  now = 0;
  messages: Message[] = [];
  dlq: Message[] = [];
  private seen = new Set<string>();
  private nextId = 1;

  send(tenant: string, body: Record<string, unknown>, dedupeId: string): { id: number; duplicate: boolean } {
    const key = `${tenant}:${dedupeId}`;
    if (this.seen.has(key)) return { id: 0, duplicate: true };
    this.seen.add(key);
    const id = this.nextId++;
    this.messages.push({ id, tenant, body, dedupeId, receiveCount: 0, visibleAt: this.now });
    return { id, duplicate: false };
  }

  receive(max: number): Message[] {
    const out: Message[] = [];
    for (const m of [...this.messages]) {
      if (out.length >= max) break;
      if (m.visibleAt > this.now) continue;
      if (m.receiveCount >= MAX_RECEIVES) {
        this.messages = this.messages.filter((x) => x.id !== m.id);
        this.dlq.push(m);
        continue;
      }
      m.receiveCount += 1;
      m.visibleAt = this.now + VISIBILITY_SECONDS;
      out.push(m);
    }
    return out;
  }

  delete(id: number): void {
    this.messages = this.messages.filter((m) => m.id !== id);
  }

  wait(seconds: number): void {
    this.now += seconds;
  }

  depth(tenant?: string): { visible: number; inFlight: number; deadLetter: number } {
    const mine = (m: Message) => tenant === undefined || m.tenant === tenant;
    const live = this.messages.filter(mine);
    return {
      visible: live.filter((m) => m.visibleAt <= this.now).length,
      inFlight: live.filter((m) => m.visibleAt > this.now).length,
      deadLetter: this.dlq.filter(mine).length,
    };
  }
}
