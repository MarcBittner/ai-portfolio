import { createHash } from "node:crypto";

const GENESIS = "0".repeat(64);

export function digest(prev, event) {
  return createHash("sha256").update(prev + JSON.stringify(event)).digest("hex");
}

export class AuditLog {
  constructor() {
    this.events = [];
  }

  append(actor, action, entryId, detail = {}) {
    const prev = this.events.length ? this.events[this.events.length - 1].hash : GENESIS;
    const event = { seq: this.events.length + 1, actor, action, entryId, detail };
    this.events.push({ ...event, prev, hash: digest(prev, event) });
  }

  verify() {
    let prev = GENESIS;
    for (const e of this.events) {
      const { prev: p, hash, ...event } = e;
      if (p !== prev || digest(prev, event) !== hash) return { ok: false, brokenAt: e.seq, checked: this.events.length };
      prev = hash;
    }
    return { ok: true, brokenAt: null, checked: this.events.length };
  }
}
