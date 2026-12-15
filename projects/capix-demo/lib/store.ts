import { createHash } from "node:crypto";

export type Status = "open" | "approved" | "corrected" | "rejected";
export interface QueueItem {
  tenant: string;
  key: string;
  row: number;
  field: string;
  company: string;
  proposed: string | null;
  confidence: number | null;
  source: string | null;
  reason: string;
  status: Status;
  value: string | null;
  created: number;
}
export interface AuditRow {
  tenant: string;
  ts: number;
  actor: string;
  action: string;
  target: string;
  detail: Record<string, unknown>;
  prev: string;
  hash: string;
}

function canon(v: unknown): string {
  if (v === null || v === undefined) return "null";
  if (Array.isArray(v)) return `[${v.map(canon).join(",")}]`;
  if (typeof v === "object") {
    const o = v as Record<string, unknown>;
    return `{${Object.keys(o).sort().map((k) => `${JSON.stringify(k)}:${canon(o[k])}`).join(",")}}`;
  }
  return JSON.stringify(v);
}

const digest = (prev: string, row: Pick<AuditRow, "tenant" | "ts" | "actor" | "action" | "target" | "detail">) =>
  createHash("sha256").update(prev + canon([row.tenant, row.ts, row.actor, row.action, row.target, row.detail])).digest("hex");

export class Store {
  items: QueueItem[] = [];
  rows: AuditRow[] = [];
  private seq = 0;

  enqueue(tenant: string, q: Omit<QueueItem, "tenant" | "status" | "value" | "created">): void {
    if (this.items.some((x) => x.tenant === tenant && x.key === q.key)) return;
    this.items.push({ ...q, tenant, status: "open", value: null, created: ++this.seq });
    this.record(tenant, "system", "queued", q.key, { reason: q.reason });
  }

  queue(tenant: string): QueueItem[] {
    return this.items.filter((q) => q.tenant === tenant).sort((a, b) => a.created - b.created).map((q) => ({ ...q }));
  }

  decide(tenant: string, key: string, status: Exclude<Status, "open">, actor: string, value: string | null): AuditRow | null {
    const q = this.items.find((x) => x.tenant === tenant && x.key === key);
    if (!q) return null;
    Object.assign(q, { status, value });
    return this.record(tenant, actor, status, key, { value });
  }

  record(tenant: string, actor: string, action: string, target: string, detail: Record<string, unknown>): AuditRow {
    const last = [...this.rows].reverse().find((r) => r.tenant === tenant);
    const prev = last ? last.hash : "";
    const row = { tenant, ts: Math.round(Date.now() / 10) / 100, actor, action, target, detail: JSON.parse(JSON.stringify(detail)) };
    const full: AuditRow = { ...row, prev, hash: digest(prev, row) };
    this.rows.push(full);
    return full;
  }

  audit(tenant: string): { entries: Omit<AuditRow, "tenant">[]; chain_ok: boolean } {
    let prev = "";
    let ok = true;
    const entries = this.rows
      .filter((r) => r.tenant === tenant)
      .map((r) => {
        ok = ok && r.prev === prev && r.hash === digest(prev, r);
        prev = r.hash;
        const { tenant: _t, ...rest } = r;
        return rest;
      });
    return { entries, chain_ok: ok };
  }

  clear(tenant: string): void {
    this.items = this.items.filter((q) => q.tenant !== tenant);
    this.rows = this.rows.filter((r) => r.tenant !== tenant);
  }
}
