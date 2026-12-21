import { createHash, createHmac, randomBytes, timingSafeEqual } from "node:crypto";

export const EVENT_TYPES = ["delivery.created", "delivery.status_changed"] as const;
export type EventType = (typeof EVENT_TYPES)[number];

export const MAX_ATTEMPTS = 3;
export const BACKOFF_SECONDS = [30, 120];
export const SIGNATURE_TOLERANCE_SECONDS = 300;

export type Scope = "deliveries:write" | "deliveries:read" | "webhooks:manage";

export interface ApiKey {
  key: string;
  tenantId: string;
  tenantName: string;
  scopes: Scope[];
}

export interface Delivery {
  id: string;
  tenantId: string;
  customerRef: string;
  pickup: { address: string };
  dropoff: { address: string };
  items: { name: string; quantity: number }[];
  serviceLevel: "standard" | "express";
  status: DeliveryStatus;
  createdAt: string;
  updatedAt: string;
}

export type DeliveryStatus = "requested" | "accepted" | "en_route" | "delivered" | "failed";

const TRANSITIONS: Record<DeliveryStatus, DeliveryStatus[]> = {
  requested: ["accepted", "failed"],
  accepted: ["en_route", "failed"],
  en_route: ["delivered", "failed"],
  delivered: [],
  failed: [],
};

export interface WebhookEndpoint {
  id: string;
  tenantId: string;
  url: string;
  events: EventType[];
  secret: string;
  active: boolean;
  receiverMode: "up" | "down";
  createdAt: string;
}

export interface Attempt {
  number: number;
  at: string;
  httpStatus: number | null;
  ok: boolean;
  outcome: string;
  signatureValid: boolean;
  duplicate: boolean;
}

export interface WebhookEvent {
  id: string;
  tenantId: string;
  type: EventType;
  deliveryId: string;
  endpointId: string;
  payload: string;
  createdAt: string;
  status: "pending" | "retrying" | "delivered" | "dead_letter";
  attempts: Attempt[];
  nextAttemptAt: string | null;
  deliveredAt: string | null;
  lastSignature: string | null;
  lastSignatureAt: string | null;
}

export interface ReceiverRecord {
  at: string;
  endpointId: string;
  eventId: string;
  attempt: number;
  httpStatus: number;
  signatureValid: boolean;
  duplicate: boolean;
  outcome: string;
}

export interface GoLiveItem {
  id: string;
  stage: "scoping" | "build" | "launch";
  title: string;
  detail: string;
  owner: "Product" | "Customer Success" | "Customer Engineering";
  signedBy: string | null;
  signedAt: string | null;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
  ) {
    super(message);
  }
}

export function hashBody(body: string): string {
  return createHash("sha256").update(body).digest("hex");
}

export function signPayload(secret: string, timestampSeconds: number, body: string): string {
  const mac = createHmac("sha256", secret).update(`${timestampSeconds}.${body}`).digest("hex");
  return `t=${timestampSeconds},v1=${mac}`;
}

export interface VerifyResult {
  ok: boolean;
  reason: "signature_valid" | "malformed_signature_header" | "timestamp_out_of_tolerance" | "signature_mismatch";
}

export function verifySignature(
  secret: string,
  body: string,
  header: string,
  nowMs: number,
  toleranceSeconds = SIGNATURE_TOLERANCE_SECONDS,
): VerifyResult {
  const parts = header.split(",").map((p) => p.trim());
  let timestamp: number | null = null;
  const signatures: string[] = [];
  for (const part of parts) {
    const [name, value] = part.split("=");
    if (name === "t" && /^\d+$/.test(value ?? "")) timestamp = Number(value);
    if (name === "v1" && /^[0-9a-f]{64}$/i.test(value ?? "")) signatures.push(value.toLowerCase());
  }
  if (timestamp === null || signatures.length === 0) return { ok: false, reason: "malformed_signature_header" };
  if (Math.abs(Math.floor(nowMs / 1000) - timestamp) > toleranceSeconds) return { ok: false, reason: "timestamp_out_of_tolerance" };
  const expected = createHmac("sha256", secret).update(`${timestamp}.${body}`).digest();
  for (const candidate of signatures) {
    const got = Buffer.from(candidate, "hex");
    if (got.length === expected.length && timingSafeEqual(got, expected)) return { ok: true, reason: "signature_valid" };
  }
  return { ok: false, reason: "signature_mismatch" };
}

const DEMO_KEYS: ApiKey[] = [
  { key: "dk_atlas_live_7f3c92", tenantId: "atlas-retail", tenantName: "Atlas Retail", scopes: ["deliveries:write", "deliveries:read", "webhooks:manage"] },
  { key: "dk_meridian_live_41b8d0", tenantId: "meridian-goods", tenantName: "Meridian Goods", scopes: ["deliveries:write", "deliveries:read", "webhooks:manage"] },
  { key: "dk_atlas_readonly_5a10ee", tenantId: "atlas-retail", tenantName: "Atlas Retail (read only)", scopes: ["deliveries:read"] },
];

const GO_LIVE_TEMPLATE: Omit<GoLiveItem, "signedBy" | "signedAt">[] = [
  { id: "scope-auth", stage: "scoping", title: "Auth model agreed", detail: "Per-tenant API key, webhook signing secret, and a rotation plan.", owner: "Customer Engineering" },
  { id: "scope-events", stage: "scoping", title: "Event catalogue and payload contract agreed", detail: "Which events the retailer subscribes to and what each payload carries.", owner: "Product" },
  { id: "scope-volume", stage: "scoping", title: "Volume, peak and SLA expectations recorded", detail: "Daily deliveries, peak hour, retry window agreed with the retailer.", owner: "Customer Success" },
  { id: "build-sandbox", stage: "build", title: "Sandbox call succeeds", detail: "The retailer created a delivery with its own key.", owner: "Customer Engineering" },
  { id: "build-idempotency", stage: "build", title: "Idempotent retry verified", detail: "Same Idempotency-Key and body returns the original delivery once.", owner: "Customer Engineering" },
  { id: "build-signature", stage: "build", title: "Webhook signature verified", detail: "The retailer's endpoint checks the HMAC signature before acting.", owner: "Customer Engineering" },
  { id: "build-reliability", stage: "build", title: "Retry and dead-letter replay exercised", detail: "An outage is simulated, retries observed, the dead letter replayed.", owner: "Customer Success" },
  { id: "launch-contract", stage: "launch", title: "Contract tests pass in staging", detail: "The retailer's staging suite passes against the production contract.", owner: "Customer Engineering" },
  { id: "launch-runbook", stage: "launch", title: "Runbook and escalation contacts signed off", detail: "On-call rota, incident contacts, and rollback path agreed.", owner: "Customer Success" },
  { id: "launch-comms", stage: "launch", title: "Go-live comms and success check-in booked", detail: "Launch window announced and a first-week review scheduled.", owner: "Product" },
];

export interface DemoState {
  clock: string;
  eventTypes: EventType[];
  backoffSeconds: number[];
  maxAttempts: number;
  toleranceSeconds: number;
  keys: ApiKey[];
  endpoints: (Omit<WebhookEndpoint, "secret"> & { secretPreview: string })[];
  deliveries: Delivery[];
  events: WebhookEvent[];
  receiverLog: ReceiverRecord[];
  goLive: GoLiveItem[];
  goLiveReady: boolean;
  metrics: Record<string, number>;
}

export class IntegrationService {
  clockMs = Date.UTC(2026, 11, 20, 17, 0, 0);
  readonly keys: ApiKey[] = DEMO_KEYS;
  readonly deliveries = new Map<string, Delivery>();
  readonly endpoints = new Map<string, WebhookEndpoint>();
  readonly events = new Map<string, WebhookEvent>();
  readonly receiverLog: ReceiverRecord[] = [];
  readonly receiverSeen = new Map<string, Set<string>>();
  readonly idempotency = new Map<string, { hash: string; delivery: Delivery }>();
  goLive: GoLiveItem[] = GO_LIVE_TEMPLATE.map((i) => ({ ...i, signedBy: null, signedAt: null }));
  metrics: Record<string, number> = { deliveriesCreated: 0, deliveriesReplayed: 0, webhookAttempts: 0, webhookDelivered: 0, webhookFailedAttempts: 0, deadLettered: 0, replays: 0, idempotencyConflicts: 0 };
  private seq = 0;

  nowIso(): string {
    return new Date(this.clockMs).toISOString();
  }

  private nextId(prefix: string): string {
    this.seq += 1;
    return `${prefix}_${String(this.seq).padStart(4, "0")}`;
  }

  authenticate(header: string | undefined, scope: Scope): ApiKey {
    const token = (header ?? "").replace(/^Bearer\s+/i, "").trim();
    const key = this.keys.find((k) => k.key === token && k.key !== "");
    if (!token || !key) throw new ApiError(401, "unauthorized", "Send Authorization: Bearer <api key> with a key issued for this environment.");
    if (!key.scopes.includes(scope)) throw new ApiError(403, "forbidden", `This key does not carry the ${scope} scope.`);
    return key;
  }

  advanceClock(seconds: number): void {
    if (!Number.isFinite(seconds) || seconds <= 0 || seconds > 86400) throw new ApiError(400, "invalid_clock_step", "Advance by 1 to 86400 seconds.");
    this.clockMs += Math.round(seconds) * 1000;
    for (const event of this.events.values()) {
      if (event.status === "retrying" && event.nextAttemptAt && Date.parse(event.nextAttemptAt) <= this.clockMs) {
        this.deliver(event);
      }
    }
  }

  private validateDeliveryBody(body: unknown): Omit<Delivery, "id" | "tenantId" | "status" | "createdAt" | "updatedAt"> {
    if (!body || typeof body !== "object" || Array.isArray(body)) throw new ApiError(400, "invalid_body", "Expected a JSON object.");
    const b = body as Record<string, unknown>;
    const customerRef = typeof b.customerRef === "string" ? b.customerRef.trim() : "";
    if (!customerRef || customerRef.length > 64) throw new ApiError(400, "invalid_body", "customerRef must be 1 to 64 characters.");
    const pickup = (b.pickup as Record<string, unknown> | undefined)?.address;
    const dropoff = (b.dropoff as Record<string, unknown> | undefined)?.address;
    if (typeof pickup !== "string" || pickup.trim().length < 3) throw new ApiError(400, "invalid_body", "pickup.address must be at least 3 characters.");
    if (typeof dropoff !== "string" || dropoff.trim().length < 3) throw new ApiError(400, "invalid_body", "dropoff.address must be at least 3 characters.");
    if (!Array.isArray(b.items) || b.items.length === 0 || b.items.length > 50) throw new ApiError(400, "invalid_body", "items must hold 1 to 50 entries.");
    const items = b.items.map((raw) => {
      const it = (raw ?? {}) as Record<string, unknown>;
      const name = typeof it.name === "string" ? it.name.trim() : "";
      const quantity = typeof it.quantity === "number" ? it.quantity : NaN;
      if (!name || !Number.isInteger(quantity) || quantity < 1 || quantity > 99) throw new ApiError(400, "invalid_body", "Each item needs a name and an integer quantity from 1 to 99.");
      return { name, quantity };
    });
    const serviceLevel = b.serviceLevel === undefined ? "standard" : b.serviceLevel;
    if (serviceLevel !== "standard" && serviceLevel !== "express") throw new ApiError(400, "invalid_body", "serviceLevel must be standard or express.");
    return {
      customerRef,
      pickup: { address: pickup.trim() },
      dropoff: { address: dropoff.trim() },
      items,
      serviceLevel,
    };
  }

  createDelivery(tenantId: string, idempotencyKey: string | undefined, rawBody: unknown): { delivery: Delivery; replayed: boolean } {
    const key = (idempotencyKey ?? "").trim();
    if (!key || key.length > 128) throw new ApiError(400, "idempotency_key_required", "Send an Idempotency-Key header of 1 to 128 characters.");
    const body = this.validateDeliveryBody(rawBody);
    const hash = hashBody(JSON.stringify(body));
    const storeKey = `${tenantId}:${key}`;
    const prior = this.idempotency.get(storeKey);
    if (prior) {
      if (prior.hash !== hash) {
        this.metrics.idempotencyConflicts += 1;
        throw new ApiError(409, "idempotency_key_reuse", "This Idempotency-Key was already used with a different request body.");
      }
      this.metrics.deliveriesReplayed += 1;
      return { delivery: { ...prior.delivery }, replayed: true };
    }
    const delivery: Delivery = {
      id: this.nextId("dlv"),
      tenantId,
      ...body,
      status: "requested",
      createdAt: this.nowIso(),
      updatedAt: this.nowIso(),
    };
    this.deliveries.set(delivery.id, delivery);
    this.idempotency.set(storeKey, { hash, delivery: { ...delivery } });
    this.metrics.deliveriesCreated += 1;
    this.emitEvent(tenantId, "delivery.created", delivery.id, { delivery });
    return { delivery, replayed: false };
  }

  getDelivery(tenantId: string, id: string): Delivery {
    const d = this.deliveries.get(id);
    if (!d || d.tenantId !== tenantId) throw new ApiError(404, "not_found", "No delivery with that id.");
    return d;
  }

  updateStatus(tenantId: string, id: string, next: unknown): Delivery {
    const delivery = this.getDelivery(tenantId, id);
    if (typeof next !== "string" || !Object.hasOwn(TRANSITIONS, next)) throw new ApiError(400, "invalid_status", "status must be one of requested, accepted, en_route, delivered, failed.");
    const target = next as DeliveryStatus;
    if (!TRANSITIONS[delivery.status].includes(target)) {
      throw new ApiError(409, "invalid_transition", `A delivery that is ${delivery.status} cannot move to ${target}.`);
    }
    delivery.status = target;
    delivery.updatedAt = this.nowIso();
    this.emitEvent(tenantId, "delivery.status_changed", delivery.id, { delivery });
    return delivery;
  }

  createEndpoint(tenantId: string, body: unknown): { endpoint: WebhookEndpoint; secret: string } {
    if (!body || typeof body !== "object" || Array.isArray(body)) throw new ApiError(400, "invalid_body", "Expected a JSON object.");
    const b = body as Record<string, unknown>;
    const url = typeof b.url === "string" ? b.url.trim() : "";
    if (!/^https:\/\/[^\s]+$/i.test(url) || url.length > 300) throw new ApiError(400, "invalid_url", "url must be an https:// address.");
    const events = Array.isArray(b.events) ? b.events : [];
    if (events.length === 0 || events.some((e) => typeof e !== "string" || !EVENT_TYPES.includes(e as EventType))) {
      throw new ApiError(400, "invalid_events", `events must be a non-empty subset of ${EVENT_TYPES.join(", ")}.`);
    }
    const endpoint: WebhookEndpoint = {
      id: this.nextId("whe"),
      tenantId,
      url,
      events: [...new Set(events as EventType[])],
      secret: `whsec_${randomBytes(16).toString("hex")}`,
      active: true,
      receiverMode: "up",
      createdAt: this.nowIso(),
    };
    this.endpoints.set(endpoint.id, endpoint);
    return { endpoint, secret: endpoint.secret };
  }

  getEndpoint(tenantId: string, id: string): WebhookEndpoint {
    const ep = this.endpoints.get(id);
    if (!ep || ep.tenantId !== tenantId) throw new ApiError(404, "not_found", "No webhook endpoint with that id.");
    return ep;
  }

  updateEndpoint(tenantId: string, id: string, body: unknown): WebhookEndpoint {
    const ep = this.getEndpoint(tenantId, id);
    const b = (body ?? {}) as Record<string, unknown>;
    if (typeof b.active === "boolean") ep.active = b.active;
    if (b.receiverMode === "up" || b.receiverMode === "down") ep.receiverMode = b.receiverMode;
    if (b.active !== undefined || b.receiverMode !== undefined) return ep;
    throw new ApiError(400, "invalid_body", "Send active (boolean) or receiverMode (up or down).");
  }

  private emitEvent(tenantId: string, type: EventType, deliveryId: string, data: unknown): void {
    for (const ep of this.endpoints.values()) {
      if (ep.tenantId !== tenantId || !ep.active || !ep.events.includes(type)) continue;
      const id = this.nextId("evt");
      const createdAt = this.nowIso();
      const payload = JSON.stringify({ id, type, created_at: createdAt, data });
      const event: WebhookEvent = {
        id,
        tenantId,
        type,
        deliveryId,
        endpointId: ep.id,
        payload,
        createdAt,
        status: "pending",
        attempts: [],
        nextAttemptAt: null,
        deliveredAt: null,
        lastSignature: null,
        lastSignatureAt: null,
      };
      this.events.set(id, event);
      this.deliver(event);
    }
  }

  private deliver(event: WebhookEvent): void {
    const endpoint = this.endpoints.get(event.endpointId);
    if (!endpoint) return;
    const number = event.attempts.length + 1;
    const timestamp = Math.floor(this.clockMs / 1000);
    const signature = signPayload(endpoint.secret, timestamp, event.payload);
    event.lastSignature = signature;
    event.lastSignatureAt = this.nowIso();

    const seen = this.receiverSeen.get(endpoint.id) ?? new Set<string>();
    let record: ReceiverRecord;
    if (endpoint.receiverMode === "down") {
      record = { at: this.nowIso(), endpointId: endpoint.id, eventId: event.id, attempt: number, httpStatus: 503, signatureValid: false, duplicate: false, outcome: "endpoint_unavailable" };
    } else {
      const check = verifySignature(endpoint.secret, event.payload, signature, this.clockMs);
      const duplicate = seen.has(event.id);
      if (!duplicate) seen.add(event.id);
      this.receiverSeen.set(endpoint.id, seen);
      record = {
        at: this.nowIso(),
        endpointId: endpoint.id,
        eventId: event.id,
        attempt: number,
        httpStatus: 200,
        signatureValid: check.ok,
        duplicate,
        outcome: !check.ok ? "rejected_bad_signature" : duplicate ? "duplicate_acknowledged" : "accepted",
      };
    }
    this.receiverLog.push(record);
    this.metrics.webhookAttempts += 1;
    const ok = record.httpStatus >= 200 && record.httpStatus < 300 && record.signatureValid;
    event.attempts.push({ number, at: this.nowIso(), httpStatus: record.httpStatus, ok, outcome: record.outcome, signatureValid: record.signatureValid, duplicate: record.duplicate });
    if (ok) {
      event.status = "delivered";
      event.deliveredAt = this.nowIso();
      event.nextAttemptAt = null;
      this.metrics.webhookDelivered += 1;
    } else {
      this.metrics.webhookFailedAttempts += 1;
      if (event.attempts.length >= MAX_ATTEMPTS) {
        event.status = "dead_letter";
        event.nextAttemptAt = null;
        this.metrics.deadLettered += 1;
      } else {
        event.status = "retrying";
        const delay = BACKOFF_SECONDS[event.attempts.length - 1] ?? BACKOFF_SECONDS[BACKOFF_SECONDS.length - 1];
        event.nextAttemptAt = new Date(this.clockMs + delay * 1000).toISOString();
      }
    }
  }

  getEvent(tenantId: string, id: string): WebhookEvent {
    const ev = this.events.get(id);
    if (!ev || ev.tenantId !== tenantId) throw new ApiError(404, "not_found", "No webhook event with that id.");
    return ev;
  }

  replayEvent(tenantId: string, id: string): WebhookEvent {
    const event = this.getEvent(tenantId, id);
    if (event.status !== "dead_letter" && event.status !== "delivered") {
      throw new ApiError(409, "not_replayable", "Only a delivered or dead-letter event can be resent.");
    }
    this.metrics.replays += 1;
    this.deliver(event);
    return event;
  }

  signGoLive(itemId: string, signer: string): GoLiveItem[] {
    const item = this.goLive.find((i) => i.id === itemId);
    if (!item) throw new ApiError(404, "not_found", "No go-live item with that id.");
    const name = signer.trim();
    if (!name || name.length > 64) throw new ApiError(400, "invalid_signer", "Sign with a name of 1 to 64 characters.");
    item.signedBy = name;
    item.signedAt = this.nowIso();
    return this.goLive;
  }

  resetGoLive(): GoLiveItem[] {
    this.goLive = GO_LIVE_TEMPLATE.map((i) => ({ ...i, signedBy: null, signedAt: null }));
    return this.goLive;
  }

  verifyEventSignature(eventId: string, tamperBody: boolean): { ok: boolean; reason: string; header: string; body: string; checkedAt: string } {
    const event = this.events.get(eventId);
    if (!event) throw new ApiError(404, "not_found", "No webhook event with that id.");
    const endpoint = this.endpoints.get(event.endpointId);
    if (!endpoint || !event.lastSignature) throw new ApiError(409, "not_signed_yet", "This event has not been sent to an endpoint yet.");
    const body = tamperBody ? event.payload.replace('"status"', '"status" ') : event.payload;
    const result = verifySignature(endpoint.secret, body, event.lastSignature, this.clockMs);
    return { ok: result.ok, reason: result.reason, header: event.lastSignature, body, checkedAt: this.nowIso() };
  }

  state(): DemoState {
    return {
      clock: this.nowIso(),
      eventTypes: [...EVENT_TYPES],
      backoffSeconds: [...BACKOFF_SECONDS],
      maxAttempts: MAX_ATTEMPTS,
      toleranceSeconds: SIGNATURE_TOLERANCE_SECONDS,
      keys: this.keys,
      endpoints: [...this.endpoints.values()].map(({ secret, ...rest }) => ({ ...rest, secretPreview: `${secret.slice(0, 10)}…${secret.slice(-4)}` })),
      deliveries: [...this.deliveries.values()],
      events: [...this.events.values()],
      receiverLog: this.receiverLog,
      goLive: this.goLive,
      goLiveReady: this.goLive.every((i) => i.signedBy !== null),
      metrics: { ...this.metrics },
    };
  }
}
