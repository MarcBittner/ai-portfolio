import type { BillingEvent, Plan, Store } from "./entitlement";

export type Surface = "ios" | "android" | "web" | "tap_profile";

export const SURFACES: Record<Surface, string> = {
  ios: "iPhone app",
  android: "Android app",
  web: "Web dashboard",
  tap_profile: "Profile opened by a tap",
};

// The "before" picture: each surface trusts only its own store, and takes whatever arrived last as the truth.
const TRUSTS: Record<Surface, Store[] | null> = {
  ios: ["app_store"],
  android: ["google_play"],
  web: ["stripe"],
  tap_profile: null,
};

export function legacyPlan(events: BillingEvent[], surface: Surface, today: string): Plan {
  const own = events.filter((e) => TRUSTS[surface]?.includes(e.store) ?? true);
  const last = own[own.length - 1];
  if (!last || last.periodEnd < today) return "free";
  return last.kind === "purchased" || last.kind === "renewed" ? last.plan : "free";
}
