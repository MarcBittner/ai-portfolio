// Invented customers. Events are listed in the order they reached the server.
import type { BillingEvent, Kind, Store } from "./entitlement";

export const TODAY = "2026-06-15";

export interface Customer {
  id: string;
  story: string;
  opensOn: string;
  events: BillingEvent[];
}

type Row = [kind: Kind, store: Store, sub: string, occurred: string, periodEnd: string, plan?: "teams"];

function customer(id: string, story: string, opensOn: string, rows: Row[]): Customer {
  return {
    id,
    story,
    opensOn,
    events: rows.map(([kind, store, sub, occurredAt, periodEnd, plan], i) => ({
      id: `${id}-evt${i + 1}`,
      customerId: id,
      subscriptionId: `${id}-${sub}`,
      store,
      kind,
      plan: plan ?? "pro",
      occurredAt,
      periodEnd,
    })),
  };
}

export const NAMED: Customer[] = [
  customer("C-101", "Bought Pro on iPhone, then opens the web dashboard", "Web dashboard", [
    ["purchased", "app_store", "a", "2026-03-01T10:00:00Z", "2027-03-01"],
  ]),
  customer("C-102", "Card failed on renewal, store is still retrying", "Android app", [
    ["purchased", "google_play", "a", "2026-05-10T09:00:00Z", "2026-06-10"],
    ["payment_failed", "google_play", "a", "2026-06-10T09:00:00Z", "2026-06-10"],
  ]),
  customer("C-103", "Refunded, but an older renewal notice arrived late", "Web dashboard", [
    ["purchased", "stripe", "a", "2026-05-01T12:00:00Z", "2026-06-01"],
    ["refunded", "stripe", "a", "2026-06-03T12:00:00Z", "2026-07-01"],
    ["renewed", "stripe", "a", "2026-06-01T12:00:00Z", "2026-07-01"],
  ]),
  customer("C-104", "Got 3 months of Pro with a tap card bought in the online shop", "iPhone app", [
    ["purchased", "shopify", "a", "2026-05-20T15:00:00Z", "2026-08-20"],
  ]),
  customer("C-105", "Has a company team seat and canceled their own plan", "Profile opened by a tap", [
    ["purchased", "app_store", "a", "2026-02-01T08:00:00Z", "2027-02-01"],
    ["purchased", "team_admin", "t", "2026-04-01T08:00:00Z", "2027-04-01", "teams"],
    ["canceled", "app_store", "a", "2026-06-02T08:00:00Z", "2027-02-01"],
  ]),
];

const STORES: Store[] = ["stripe", "app_store", "google_play", "shopify"];

function generated(n: number): Customer {
  const id = `C-${200 + n}`;
  const store = STORES[n % 4];
  const day = String(1 + (n % 27)).padStart(2, "0");
  const retrying = n % 9 === 2;
  const end = retrying ? `2026-06-0${1 + (n % 8)}` : `2026-07-${day}`;
  const rows: Row[] = [["purchased", store, "a", `2026-04-${day}T10:00:00Z`, end]];
  if (retrying) rows.push(["payment_failed", store, "a", `${end}T10:00:00Z`, end]);
  if (n % 7 === 1) rows.push(["canceled", store, "a", `2026-05-${day}T10:00:00Z`, end]);
  if (n % 11 === 3) rows.push(["refunded", store, "a", `2026-05-${day}T11:00:00Z`, end]);
  return customer(id, "Generated customer", "Web dashboard", rows);
}

export const CUSTOMERS: Customer[] = [...NAMED, ...Array.from({ length: 60 }, (_, i) => generated(i))];
