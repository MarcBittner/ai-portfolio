import { BACKOFF_SECONDS, EVENT_TYPES, MAX_ATTEMPTS, SIGNATURE_TOLERANCE_SECONDS } from "./integration";

const errorSchema = {
  type: "object",
  required: ["error"],
  properties: {
    error: {
      type: "object",
      required: ["code", "message"],
      properties: { code: { type: "string" }, message: { type: "string" } },
    },
  },
};

const deliverySchema = {
  type: "object",
  properties: {
    id: { type: "string" },
    tenantId: { type: "string" },
    customerRef: { type: "string" },
    pickup: { type: "object", properties: { address: { type: "string" } } },
    dropoff: { type: "object", properties: { address: { type: "string" } } },
    items: { type: "array", items: { type: "object", properties: { name: { type: "string" }, quantity: { type: "integer" } } } },
    serviceLevel: { type: "string", enum: ["standard", "express"] },
    status: { type: "string", enum: ["requested", "accepted", "en_route", "delivered", "failed"] },
    createdAt: { type: "string", format: "date-time" },
    updatedAt: { type: "string", format: "date-time" },
  },
};

export function openApiDocument(baseUrl: string) {
  return {
    openapi: "3.1.0",
    info: {
      title: "Delivery Platform Integration API",
      version: "1.0.0",
      description:
        "REST API and signed webhooks for enterprise retailers creating deliveries. Every request is scoped to the tenant that owns the API key. Write requests that create a delivery must carry an Idempotency-Key; retrying the same key and body returns the original delivery with 200. Webhooks are signed with HMAC-SHA256 over `<timestamp>.<body>` in the X-Delivery-Signature header (`t=<unix seconds>,v1=<hex>`), tolerate " +
        `${SIGNATURE_TOLERANCE_SECONDS} seconds of clock skew, retry up to ${MAX_ATTEMPTS - 1} times after waits of ${BACKOFF_SECONDS.join("s and ")}s, and then move to a dead-letter queue that can be replayed.`,
    },
    servers: [{ url: baseUrl }],
    security: [{ bearerAuth: [] }],
    components: {
      securitySchemes: {
        bearerAuth: { type: "http", scheme: "bearer", description: "Per-tenant API key: Authorization: Bearer <key>" },
      },
      schemas: {
        Error: errorSchema,
        Delivery: deliverySchema,
        DeliveryInput: {
          type: "object",
          required: ["customerRef", "pickup", "dropoff", "items"],
          properties: {
            customerRef: { type: "string", description: "The retailer's order reference." },
            pickup: { type: "object", required: ["address"], properties: { address: { type: "string" } } },
            dropoff: { type: "object", required: ["address"], properties: { address: { type: "string" } } },
            items: { type: "array", minItems: 1, maxItems: 50, items: { type: "object", required: ["name", "quantity"], properties: { name: { type: "string" }, quantity: { type: "integer", minimum: 1, maximum: 99 } } } },
            serviceLevel: { type: "string", enum: ["standard", "express"], default: "standard" },
          },
        },
        WebhookEndpointInput: {
          type: "object",
          required: ["url", "events"],
          properties: {
            url: { type: "string", format: "uri", description: "https:// address that receives POSTed events." },
            events: { type: "array", items: { type: "string", enum: [...EVENT_TYPES] } },
          },
        },
        WebhookEvent: {
          type: "object",
          properties: {
            id: { type: "string" },
            type: { type: "string", enum: [...EVENT_TYPES] },
            status: { type: "string", enum: ["pending", "retrying", "delivered", "dead_letter"] },
            attempts: { type: "array", items: { type: "object", properties: { number: { type: "integer" }, at: { type: "string", format: "date-time" }, httpStatus: { type: ["integer", "null"] }, outcome: { type: "string" } } } },
            nextAttemptAt: { type: ["string", "null"], format: "date-time" },
            deliveredAt: { type: ["string", "null"], format: "date-time" },
          },
        },
      },
    },
    paths: {
      "/health": {
        get: {
          summary: "Liveness probe",
          security: [],
          responses: { "200": { description: "Service is up", content: { "application/json": { schema: { type: "object", properties: { status: { type: "string" } } } } } } },
        },
      },
      "/v1/deliveries": {
        post: {
          summary: "Create a delivery",
          description: "Requires scope deliveries:write and an Idempotency-Key header. The same key with the same body returns the original delivery (200, Idempotency-Replayed: true). The same key with a different body returns 409.",
          parameters: [{ name: "Idempotency-Key", in: "header", required: true, schema: { type: "string", maxLength: 128 } }],
          requestBody: { required: true, content: { "application/json": { schema: { $ref: "#/components/schemas/DeliveryInput" } } } },
          responses: {
            "201": { description: "Delivery created", content: { "application/json": { schema: { type: "object", properties: { delivery: { $ref: "#/components/schemas/Delivery" }, replayed: { type: "boolean" } } } } } },
            "200": { description: "Idempotent replay of the original delivery", content: { "application/json": { schema: { type: "object", properties: { delivery: { $ref: "#/components/schemas/Delivery" }, replayed: { type: "boolean" } } } } } },
            "400": { description: "Missing Idempotency-Key or invalid body", content: { "application/json": { schema: { $ref: "#/components/schemas/Error" } } } },
            "401": { description: "Missing or unknown API key", content: { "application/json": { schema: { $ref: "#/components/schemas/Error" } } } },
            "403": { description: "Key lacks deliveries:write", content: { "application/json": { schema: { $ref: "#/components/schemas/Error" } } } },
            "409": { description: "Idempotency-Key reused with a different body", content: { "application/json": { schema: { $ref: "#/components/schemas/Error" } } } },
          },
        },
      },
      "/v1/deliveries/{id}": {
        get: {
          summary: "Read a delivery",
          description: "Requires scope deliveries:read. A delivery owned by another tenant answers 404, the same as an unknown id.",
          parameters: [{ name: "id", in: "path", required: true, schema: { type: "string" } }],
          responses: {
            "200": { description: "The delivery", content: { "application/json": { schema: deliverySchema } } },
            "404": { description: "Not found", content: { "application/json": { schema: { $ref: "#/components/schemas/Error" } } } },
          },
        },
      },
      "/v1/deliveries/{id}/status": {
        post: {
          summary: "Move a delivery to its next status",
          description: "Allowed moves: requested to accepted or failed; accepted to en_route or failed; en_route to delivered or failed. Any other move answers 409 invalid_transition. Each accepted move emits delivery.status_changed.",
          parameters: [{ name: "id", in: "path", required: true, schema: { type: "string" } }],
          requestBody: { required: true, content: { "application/json": { schema: { type: "object", required: ["status"], properties: { status: { type: "string", enum: ["accepted", "en_route", "delivered", "failed"] } } } } } },
          responses: {
            "200": { description: "Updated delivery", content: { "application/json": { schema: deliverySchema } } },
            "409": { description: "Invalid transition", content: { "application/json": { schema: { $ref: "#/components/schemas/Error" } } } },
          },
        },
      },
      "/v1/webhook-endpoints": {
        post: {
          summary: "Subscribe a webhook endpoint",
          description: "Requires scope webhooks:manage. Returns the signing secret once; later reads only show a preview.",
          requestBody: { required: true, content: { "application/json": { schema: { $ref: "#/components/schemas/WebhookEndpointInput" } } } },
          responses: {
            "201": { description: "Endpoint created with its secret", content: { "application/json": { schema: { type: "object", properties: { endpoint: { type: "object" }, secret: { type: "string" }, note: { type: "string" } } } } } },
            "400": { description: "Invalid url or events", content: { "application/json": { schema: { $ref: "#/components/schemas/Error" } } } },
          },
        },
        get: {
          summary: "List webhook endpoints",
          description: "Requires scope webhooks:manage. Secrets are masked.",
          responses: { "200": { description: "Endpoints for this tenant", content: { "application/json": { schema: { type: "object", properties: { endpoints: { type: "array", items: { type: "object" } } } } } } } },
        },
      },
      "/v1/webhook-events": {
        get: {
          summary: "List webhook deliveries and attempts",
          description: "Requires scope webhooks:manage. Each event shows every attempt, its HTTP status, and the next retry time.",
          responses: { "200": { description: "Events for this tenant", content: { "application/json": { schema: { type: "object", properties: { events: { type: "array", items: { $ref: "#/components/schemas/WebhookEvent" } } } } } } } },
        },
      },
      "/v1/webhook-events/{id}/replay": {
        post: {
          summary: "Replay a dead-letter event or resend a delivered event",
          description: "Requires scope webhooks:manage. Retries keep the original event id and a new X-Delivery-Attempt, so a consumer can de-duplicate on X-Delivery-Event-Id.",
          parameters: [{ name: "id", in: "path", required: true, schema: { type: "string" } }],
          responses: {
            "200": { description: "Updated event", content: { "application/json": { schema: { type: "object", properties: { event: { $ref: "#/components/schemas/WebhookEvent" } } } } } },
            "409": { description: "Event is waiting for its next retry", content: { "application/json": { schema: { $ref: "#/components/schemas/Error" } } } },
          },
        },
      },
    },
    "x-webhooks": {
      events: [...EVENT_TYPES],
      signatureHeader: "X-Delivery-Signature: t=<unix seconds>,v1=<hex HMAC-SHA256 of \"<t>.<raw body>\">",
      headers: ["X-Delivery-Event-Id", "X-Delivery-Event-Type", "X-Delivery-Attempt", "X-Delivery-Signature"],
      retries: { maxAttempts: MAX_ATTEMPTS, backoffSeconds: [...BACKOFF_SECONDS] },
    },
  };
}
