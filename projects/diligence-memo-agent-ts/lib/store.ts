import { createHash } from "node:crypto";

export type Kind = "term" | "scan" | "question";
export interface QueueItem {
  tenant: string;
  key: string;
  kind: Kind;
  label: string;
  reason: string;
  status: "open" | "approved" | "corrected" | "confirmed_absent";
  value: string | null;
  doc: string | null;
  page: number | null;
  note: string | null;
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

const STATUS = { approve: "approved", correct: "corrected", confirm_absent: "confirmed_absent" } as const;
export type Action = keyof typeof STATUS;

export class Store {
  items: QueueItem[] = [];
  rows: AuditRow[] = [];

  enqueue(tenant: string, key: string, kind: Kind, label: string, reason: string): void {
    if (this.items.some((q) => q.tenant === tenant && q.key === key)) return;
    this.items.push({ tenant, key, kind, label, reason, status: "open", value: null, doc: null, page: null, note: null, created: Date.now() });
    this.audit_(tenant, "system", "queued", key, { reason });
  }

  queue(tenant: string): QueueItem[] {
    return this.items
      .filter((q) => q.tenant === tenant)
      .sort((a, b) => a.created - b.created || (a.key < b.key ? -1 : 1))
      .map((q) => ({ ...q }));
  }

  decide(tenant: string, key: string, action: Action, actor: string, value: string | null, doc: string | null,
    page: number | null, note: string | null): AuditRow | null {
    const q = this.items.find((x) => x.tenant === tenant && x.key === key);
    if (!q) return null;
    Object.assign(q, { status: STATUS[action], value, doc, page, note });
    return this.audit_(tenant, actor, action, key, { value, doc, page, note });
  }

  private audit_(tenant: string, actor: string, action: string, target: string, detail: Record<string, unknown>): AuditRow {
    const last = [...this.rows].reverse().find((r) => r.tenant === tenant);
    const prev = last ? last.hash : "";
    const row = { tenant, ts: Math.round(Date.now()) / 1000, actor, action, target, detail: JSON.parse(JSON.stringify(detail)) };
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
}
