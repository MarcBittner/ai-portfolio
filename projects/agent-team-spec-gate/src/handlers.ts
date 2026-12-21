import { createHash } from "node:crypto";
import { assign, EXPERIMENTS } from "./ab.js";

export type Reply = { status: number; body: Record<string, unknown> };
export type Handler = (req: Record<string, unknown>) => Reply;

const PRICES: Record<string, number> = { monthly: 4900, quarterly: 12900 };

export function checkoutHandler(defects: ReadonlySet<string>): Handler {
  const subscribed = new Set<string>();
  return (req) => {
    const userId = typeof req.userId === "string" && req.userId ? req.userId : "";
    if (!userId) return defects.has("missing-user-ok") ? { status: 200, body: { error: "user_required" } } : { status: 400, body: { error: "user_required" } };
    const plan = String(req.plan);
    if (!(plan in PRICES)) return { status: 400, body: { error: "unknown_plan" } };
    if (subscribed.has(userId)) return { status: defects.has("duplicate-as-400") ? 400 : 409, body: { error: "already_subscribed" } };
    subscribed.add(userId);
    let price = PRICES[plan];
    if (req.couponCode === "WELCOME10") price = defects.has("coupon-float") ? price * 0.8999 : Math.round(price * 0.9);
    const orderId = "ord_" + createHash("sha256").update(userId + plan).digest("hex").slice(0, 10);
    const body: Record<string, unknown> = { orderId, plan, priceCents: price, variant: assign("checkout-annual-nudge", userId).variant };
    if (defects.has("leaks-margin")) body.marginCents = Math.round(price * 0.31);
    return { status: 201, body };
  };
}

export function assignHandler(defects: ReadonlySet<string>): Handler {
  let calls = 0;
  return (req) => {
    const userId = typeof req.userId === "string" && req.userId ? req.userId : "";
    if (!userId) return { status: 400, body: { error: "user_required" } };
    const experiment = String(req.experiment);
    if (!(experiment in EXPERIMENTS)) return defects.has("unknown-as-200") ? { status: 200, body: { experiment, variant: "control", bucket: 0 } } : { status: 404, body: { error: "unknown_experiment" } };
    calls++;
    const a = assign(experiment, defects.has("random-variant") ? userId + calls : userId);
    return { status: 200, body: { experiment, variant: a.variant, bucket: a.bucket } };
  };
}

export const HANDLERS: Record<string, (defects: ReadonlySet<string>) => Handler> = {
  "subscription-checkout": checkoutHandler,
  "experiment-assignment": assignHandler,
};
