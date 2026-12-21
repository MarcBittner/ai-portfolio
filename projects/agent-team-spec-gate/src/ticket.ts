export type FieldType = "string" | "integer";
export type Field = { name: string; type: FieldType; required: boolean };
export type Check =
  | { kind: "status"; equals: number }
  | { kind: "field"; path: string; op: "eq" | "gte" | "lte" | "present" | "same-as-first"; value?: string | number };
export type Criterion = {
  id: string;
  text: string;
  request: Record<string, unknown>;
  repeat?: boolean;
  checks: Check[];
};
export type Ticket = {
  id: string;
  title: string;
  contract: { method: string; path: string; request: Field[]; response: Field[]; errors: number[] };
  criteria: Criterion[];
};

export type Finding = { level: "error" | "warning"; rule: string; message: string };

const VAGUE = ["fast", "quickly", "appropriate", "appropriately", "user-friendly", "user friendly", "robust", "properly", "nice", "as needed", "etc", "should work", "easy", "intuitive", "seamless"];

export function lint(t: Ticket): { findings: Finding[]; executable: boolean } {
  const f: Finding[] = [];
  const err = (rule: string, message: string) => f.push({ level: "error", rule, message });
  const warn = (rule: string, message: string) => f.push({ level: "warning", rule, message });
  const c = t.contract;
  if (!c || !["GET", "POST", "PUT", "PATCH", "DELETE"].includes(c.method)) err("contract-method", "The contract names no valid HTTP method.");
  else if (!c.path?.startsWith("/")) err("contract-path", "The contract path must start with /.");
  if (!c?.response?.length) err("contract-response", "No response fields are declared, so an agent cannot know what to return.");
  if (!c?.errors?.length) err("contract-errors", "No error statuses are declared (for example 400).");
  if (c && c.method === "POST" && !c.request.length) err("contract-request", "A POST with no request fields cannot be built or tested.");
  if (!t.criteria?.length) err("criteria-missing", "No acceptance criteria. An agent has nothing to be checked against.");
  for (const k of t.criteria ?? []) {
    const text = k.text.toLowerCase();
    if (!/\bwhen\b/.test(text) || !/\bthen\b/.test(text)) err("criteria-shape", `${k.id}: write it as "When ... then ...".`);
    const hit = VAGUE.find((w) => new RegExp(`\\b${w}\\b`).test(text));
    if (hit) err("criteria-vague", `${k.id}: "${hit}" cannot be checked by a machine. Give a number or a value.`);
    if (!k.checks.length) err("criteria-unchecked", `${k.id}: no machine-checkable assertion.`);
  }
  const covered = new Set<number>();
  for (const k of t.criteria ?? []) for (const ch of k.checks) if (ch.kind === "status") covered.add(ch.equals);
  for (const e of c?.errors ?? []) if (!covered.has(e)) err("error-uncovered", `Declared error ${e} has no acceptance criterion.`);
  const touched = new Set<string>();
  for (const k of t.criteria ?? []) for (const ch of k.checks) if (ch.kind === "field") touched.add(ch.path);
  for (const r of c?.response ?? []) if (r.required && !touched.has(r.name) && t.criteria?.length) warn("field-untested", `Response field "${r.name}" is required but no criterion asserts it.`);
  return { findings: f, executable: !f.some((x) => x.level === "error") };
}

export const TICKETS: Ticket[] = [
  {
    id: "subscription-checkout",
    title: "Subscription checkout endpoint",
    contract: {
      method: "POST",
      path: "/api/checkout/subscription",
      request: [
        { name: "userId", type: "string", required: true },
        { name: "plan", type: "string", required: true },
        { name: "couponCode", type: "string", required: false },
      ],
      response: [
        { name: "orderId", type: "string", required: true },
        { name: "plan", type: "string", required: true },
        { name: "priceCents", type: "integer", required: true },
        { name: "variant", type: "string", required: true },
      ],
      errors: [400, 409],
    },
    criteria: [
      { id: "c1", text: "When a new user buys the monthly plan, then the order is created and costs 4900 cents.", request: { userId: "u-1", plan: "monthly" }, checks: [{ kind: "status", equals: 201 }, { kind: "field", path: "priceCents", op: "eq", value: 4900 }, { kind: "field", path: "orderId", op: "present" }, { kind: "field", path: "plan", op: "eq", value: "monthly" }, { kind: "field", path: "variant", op: "present" }] },
      { id: "c2", text: "When the coupon WELCOME10 is applied to the monthly plan, then the price is 4410 cents.", request: { userId: "u-2", plan: "monthly", couponCode: "WELCOME10" }, checks: [{ kind: "status", equals: 201 }, { kind: "field", path: "priceCents", op: "eq", value: 4410 }] },
      { id: "c3", text: "When the same user subscribes twice, then the second call is refused with 409 and error already_subscribed.", request: { userId: "u-3", plan: "monthly" }, repeat: true, checks: [{ kind: "status", equals: 409 }, { kind: "field", path: "error", op: "eq", value: "already_subscribed" }] },
      { id: "c4", text: "When the plan is unknown, then the call is refused with 400 and error unknown_plan.", request: { userId: "u-4", plan: "lifetime" }, checks: [{ kind: "status", equals: 400 }, { kind: "field", path: "error", op: "eq", value: "unknown_plan" }] },
      { id: "c5", text: "When userId is missing, then the call is refused with 400.", request: { plan: "monthly" }, checks: [{ kind: "status", equals: 400 }] },
    ],
  },
  {
    id: "experiment-assignment",
    title: "Experiment assignment endpoint",
    contract: {
      method: "POST",
      path: "/api/experiments/assign",
      request: [
        { name: "experiment", type: "string", required: true },
        { name: "userId", type: "string", required: true },
      ],
      response: [
        { name: "experiment", type: "string", required: true },
        { name: "variant", type: "string", required: true },
        { name: "bucket", type: "integer", required: true },
      ],
      errors: [400, 404],
    },
    criteria: [
      { id: "a1", text: "When the same user is assigned twice, then both calls return the same variant.", request: { experiment: "checkout-annual-nudge", userId: "u-9" }, repeat: true, checks: [{ kind: "status", equals: 200 }, { kind: "field", path: "variant", op: "same-as-first" }, { kind: "field", path: "experiment", op: "eq", value: "checkout-annual-nudge" }] },
      { id: "a2", text: "When the experiment does not exist, then the call is refused with 404.", request: { experiment: "no-such-test", userId: "u-9" }, checks: [{ kind: "status", equals: 404 }] },
      { id: "a3", text: "When userId is missing, then the call is refused with 400.", request: { experiment: "checkout-annual-nudge" }, checks: [{ kind: "status", equals: 400 }] },
      { id: "a4", text: "When any user is assigned, then the bucket is between 0 and 99.", request: { experiment: "plan-card-order", userId: "u-10" }, checks: [{ kind: "field", path: "bucket", op: "gte", value: 0 }, { kind: "field", path: "bucket", op: "lte", value: 99 }] },
    ],
  },
  {
    id: "faster-checkout",
    title: "Make checkout fast and user-friendly",
    contract: { method: "POST", path: "/checkout", request: [], response: [], errors: [] },
    criteria: [{ id: "v1", text: "Checkout should work properly and feel seamless.", request: {}, checks: [] }],
  },
];
