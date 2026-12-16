export interface Issue {
  field: string;
  code: string;
  message: string;
}

export interface Listing {
  status: "live" | "error";
  error: Issue[] | null;
  channel_qty: number | null;
  channel_price_cents: number | null;
  job_id: number | null;
  publishing: boolean;
}

export interface Product {
  sku: string;
  title: string;
  category: string;
  brand: string;
  upc: string;
  color: string;
  material: string;
  weight_g: number;
  price_cents: number;
  qty: number;
  listings: Record<string, Listing>;
}

export interface ChannelInfo {
  id: string;
  name: string;
  required: string[];
  title_max: number;
  rate_per_sec: number;
  burst: number;
  mapping: Record<string, string>;
  rules: string[];
}

export interface SloView {
  objective_pct: number;
  threshold_ms: number;
  events: number;
  bad_events: number;
  sli_pct: number;
  budget_remaining_pct: number;
  meeting_objective: boolean;
}

export interface JobRow {
  id: number;
  sku: string;
  channel: string;
  status: string;
  attempts: number;
  rate_waits: number;
  latency_ms: number | null;
}

export interface QueueView {
  depth: number;
  published: number;
  listing_errors: number;
  listings_live: number;
  listings_total: number;
  rate_limit_waits: number;
  latency_p50_ms: number;
  latency_p95_ms: number;
  slo: SloView;
  recent: JobRow[];
}

export interface Suggestion {
  job_id: number;
  channel: string;
  sku: string;
  errors: Issue[];
  proposal: Record<string, string | number>;
  source: "rules" | "model";
  tier: string;
  valid: boolean;
  remaining_issues: Issue[];
}

export interface OrderRow {
  channel: string;
  order_id: string;
  sku: string;
  qty: number;
  status: string;
  reason: string | null;
}

export interface InventoryView {
  products: { sku: string; title: string; qty: number }[];
  orders: OrderRow[];
  audit: { kind: string; detail: string }[];
}

export interface BurstResult {
  sku: string;
  starting_stock: number;
  orders: number;
  units_requested: number;
  units_accepted: number;
  orders_rejected: number;
  remaining: number;
  results: (OrderRow & { duplicate: boolean })[];
}

export interface WebhookResult {
  http_status: number;
  status: string;
  signature: string;
  processed?: boolean;
  reason?: string;
  body: { event_id: string; order_id: string; sku: string; qty: number };
}

export interface DriftRow {
  sku: string;
  channel: string;
  title: string;
  platform_qty: number;
  channel_qty: number | null;
  platform_price_cents: number;
  channel_price_cents: number | null;
  kinds: string[];
  oversell_risk: boolean;
}

export interface PlatformView {
  spec: { name: string; language: string };
  files: Record<string, string>;
  metrics: QueueView;
}

export interface About {
  company: string;
  synthetic: string;
  ai: string;
  webhook_secret: string;
  model_available: boolean;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public body: unknown,
  ) {
    super(`request failed (${status})`);
  }
}

let firstCall: Promise<unknown> | null = null;

async function send<T>(path: string, init?: RequestInit): Promise<T> {
  const headers: Record<string, string> = init?.body ? { "content-type": "application/json" } : {};
  const res = await fetch(path, { credentials: "same-origin", ...init, headers });
  const text = await res.text();
  const body: unknown = text ? JSON.parse(text) : null;
  if (!res.ok) throw new ApiError(res.status, body);
  return body as T;
}

// The first request mints the session cookie; requests racing it would each mint their own session.
export async function call<T>(path: string, init?: RequestInit): Promise<T> {
  if (firstCall) {
    await firstCall;
    return send<T>(path, init);
  }
  const p = send<T>(path, init);
  firstCall = p.catch(() => undefined);
  return p;
}

export const get = <T>(path: string) => call<T>(path);
export const post = <T>(path: string, data?: unknown) =>
  call<T>(path, { method: "POST", body: data === undefined ? undefined : JSON.stringify(data) });
export const patch = <T>(path: string, data: unknown) =>
  call<T>(path, { method: "PATCH", body: JSON.stringify(data) });
