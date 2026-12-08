export interface Msg { subject: string; id: string; data: Record<string, unknown> }

export class Bus {
  log: Msg[] = [];
  private seen = new Set<string>();
  private subs = new Map<string, ((m: Msg) => void)[]>();
  duplicates = 0;

  subscribe(subject: string, fn: (m: Msg) => void) {
    this.subs.set(subject, [...(this.subs.get(subject) ?? []), fn]);
  }

  publish(subject: string, id: string, data: Record<string, unknown>) {
    const key = `${subject}/${id}`;
    if (this.seen.has(key)) { this.duplicates++; return; }
    this.seen.add(key);
    const m = { subject, id, data };
    this.log.push(m);
    for (const fn of this.subs.get(subject) ?? []) fn(m);
  }
}
