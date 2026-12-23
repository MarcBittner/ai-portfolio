// Imported by the server, the web dashboard and the React Native screen, so the three cannot disagree.
export type Store = "stripe" | "app_store" | "google_play" | "shopify" | "team_admin";
export type Kind = "purchased" | "renewed" | "payment_failed" | "canceled" | "refunded" | "seat_removed";
export type Plan = "free" | "pro" | "teams";
export type Feature = "custom_links" | "lead_capture" | "contact_export" | "team_directory";

export interface BillingEvent {
  id: string;
  customerId: string;
  subscriptionId: string;
  store: Store;
  kind: Kind;
  plan: "pro" | "teams";
  occurredAt: string;
  periodEnd: string;
}

export interface Rules {
  graceDays: number;
  honorDeviceBundle: boolean;
  keepPaidTimeAfterCancel: boolean;
}

export const CURRENT_RULES: Rules = { graceDays: 16, honorDeviceBundle: true, keepPaidTimeAfterCancel: true };

export interface Entitlement {
  plan: Plan;
  until: string | null;
  grantedBy: Store | null;
  reason: string;
}

export const FEATURES: Record<Feature, { label: string; plans: Plan[] }> = {
  custom_links: { label: "Custom links", plans: ["pro", "teams"] },
  lead_capture: { label: "Lead capture", plans: ["pro", "teams"] },
  contact_export: { label: "Contact export", plans: ["pro", "teams"] },
  team_directory: { label: "Team directory", plans: ["teams"] },
};

export const STORE_NAMES: Record<Store, string> = {
  stripe: "Stripe (web)",
  app_store: "App Store",
  google_play: "Google Play",
  shopify: "Shopify (device bundle)",
  team_admin: "Team seat",
};

export const can = (e: Entitlement, f: Feature): boolean => FEATURES[f].plans.includes(e.plan);

const DAY = 86_400_000;
export const addDays = (iso: string, days: number): string =>
  new Date(Date.parse(iso) + days * DAY).toISOString().slice(0, 10);

interface Subscription {
  store: Store;
  plan: "pro" | "teams";
  periodEnd: string;
  state: "active" | "retrying" | "canceled" | "revoked";
}

// Stores retry and reorder webhooks: dedupe by id and replay in the order things happened, not the order they arrived.
export function subscriptions(events: BillingEvent[]): Subscription[] {
  const unique = [...new Map(events.map((e) => [e.id, e])).values()];
  unique.sort((a, b) => a.occurredAt.localeCompare(b.occurredAt) || a.id.localeCompare(b.id));
  const subs = new Map<string, Subscription>();
  for (const e of unique) {
    const s = subs.get(e.subscriptionId) ?? { store: e.store, plan: e.plan, periodEnd: e.periodEnd, state: "active" as const };
    if (e.kind === "purchased" || e.kind === "renewed") Object.assign(s, { state: "active", periodEnd: e.periodEnd, plan: e.plan });
    else if (e.kind === "payment_failed") s.state = "retrying";
    else if (e.kind === "canceled") s.state = "canceled";
    else {
      s.state = "revoked";
      s.periodEnd = e.occurredAt.slice(0, 10);
    }
    subs.set(e.subscriptionId, s);
  }
  return [...subs.values()];
}

export function resolve(events: BillingEvent[], today: string, rules: Rules = CURRENT_RULES): Entitlement {
  const grants: Entitlement[] = [];
  let lapsed = "No subscription in any store.";
  for (const s of subscriptions(events)) {
    const name = STORE_NAMES[s.store];
    if (s.store === "shopify" && !rules.honorDeviceBundle) {
      lapsed = "Device bundle months are not counted under this rule.";
      continue;
    }
    if (s.state === "revoked") {
      lapsed = `${name}: ${s.store === "team_admin" ? "seat removed" : "refunded"} on ${s.periodEnd}.`;
      continue;
    }
    let until = s.periodEnd;
    let reason = `${name}: paid through ${until}.`;
    if (s.state === "retrying") {
      until = addDays(s.periodEnd, rules.graceDays);
      reason = `${name}: card retry, access held through ${until}.`;
    } else if (s.state === "canceled") {
      if (!rules.keepPaidTimeAfterCancel) {
        lapsed = `${name}: canceled, access ended at once.`;
        continue;
      }
      reason = `${name}: canceled, keeps access through ${until}.`;
    }
    if (until < today) {
      lapsed = `${name}: ended ${until}.`;
      continue;
    }
    grants.push({ plan: s.plan, until, grantedBy: s.store, reason });
  }
  grants.sort((a, b) => Number(b.plan === "teams") - Number(a.plan === "teams") || b.until!.localeCompare(a.until!));
  return grants[0] ?? { plan: "free", until: null, grantedBy: null, reason: lapsed };
}
