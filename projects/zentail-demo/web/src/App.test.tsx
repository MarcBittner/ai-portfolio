import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AFFILIATION, App } from "./App";
import { TryBox } from "./TryBox";

const channels = ["meridian", "birchline", "tallowpost", "quillhaus"].map((id) => ({
  id,
  name: id[0].toUpperCase() + id.slice(1),
  required: ["title", "price_cents"],
  title_max: 80,
  rate_per_sec: 4,
  burst: 2,
  mapping: {},
  rules: [],
}));

const listing = (status: "live" | "error") => ({
  status,
  error: status === "error" ? [{ field: "weight_g", code: "missing_required", message: "required field weight_g is empty" }] : null,
  channel_qty: 3,
  channel_price_cents: 6800,
  job_id: status === "error" ? 41 : null,
  publishing: false,
});

const products = [
  {
    sku: "LMP-104",
    title: "Ceramic Table Lamp",
    category: "Lighting",
    brand: "Brightwell Home",
    upc: "036000029017",
    color: "white",
    material: "ceramic",
    weight_g: 0,
    price_cents: 6800,
    qty: 3,
    listings: { meridian: listing("live"), birchline: listing("live"), tallowpost: listing("error"), quillhaus: listing("live") },
  },
];

const queue = {
  depth: 0,
  published: 150,
  listing_errors: 1,
  listings_live: 7,
  listings_total: 8,
  rate_limit_waits: 0,
  latency_p50_ms: 900,
  latency_p95_ms: 1700,
  slo: { objective_pct: 99, threshold_ms: 15000, events: 150, bad_events: 1, sli_pct: 99.33, budget_remaining_pct: 33.3, meeting_objective: true },
  recent: [],
};

const suggestion = {
  job_id: 41,
  channel: "tallowpost",
  sku: "LMP-104",
  errors: [],
  proposal: { weight_g: 1500 },
  source: "rules",
  tier: "Rules engine (no model)",
  valid: true,
  remaining_issues: [],
};

function route(url: string, init?: RequestInit): unknown {
  if (url.startsWith("/api/products") && !init?.method) return { products, channels };
  if (url === "/api/queue") return queue;
  if (url === "/api/inventory") return { products: [], orders: [], accepted_by_channel: [], audit: [] };
  if (url === "/api/drift") return { drifted: [] };
  if (url === "/api/drift/simulate") return { drifted: [] };
  if (url.startsWith("/api/drift/repair")) return { repaired: 1, drifted: [] };
  if (url === "/api/about") return { company: "Zentail", synthetic: "", ai: "", webhook_secret: "s", model_available: false };
  if (url.startsWith("/api/jobs/41/suggest")) return suggestion;
  if (url === "/api/jobs/41/fix") return { applied: { weight_g: 1500 }, queued: 4, sku: "LMP-104" };
  if (url === "/api/platform")
    return { spec: { name: "channel-worker", language: "go" }, files: { "deploy/terraform/channel-worker.tf": "module \"channel_worker\" {}", "slo.yaml": "service: channel-worker" }, metrics: queue };
  return {};
}

const calls: { url: string; method: string }[] = [];

beforeEach(() => {
  calls.length = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url, method: init?.method ?? "GET" });
      return new Response(JSON.stringify(route(url, init)), { status: 200 });
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("App", () => {
  it("shows the affiliation line, the synthetic label, the AI statement and the Try this box", async () => {
    render(<App />);
    expect(screen.getByText(AFFILIATION)).toBeTruthy();
    expect(screen.getAllByText(/synthetic/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/Where AI is used/)).toBeTruthy();
    expect(screen.getByText(/Try this/)).toBeTruthy();
    await waitFor(() => expect(screen.getByText("Ceramic Table Lamp")).toBeTruthy());
  });

  it("states no fixed drift count in the inventory Try this steps", () => {
    render(<TryBox tab="inventory" />);
    expect(screen.getByText(/Repair drift to re-publish the listings that no longer match/)).toBeTruthy();
    expect(screen.queryByText(/three listings/)).toBeNull();
  });

  it("shows the Catalog counter in listings, not publish jobs", async () => {
    render(<App />);
    expect(await screen.findByText(/7 of 8 listings live/)).toBeTruthy();
    expect(screen.queryByText(/150 published/)).toBeNull();
  });

  it("reports what Repair drift repaired after a channel-side sale", async () => {
    render(<App />);
    fireEvent.click(screen.getByRole("tab", { name: /Inventory/ }));
    fireEvent.click(await screen.findByText("Simulate a channel-side sale"));
    fireEvent.click(screen.getByText("Repair drift"));
    expect(await screen.findByText(/Repaired 1 drifted listing/)).toBeTruthy();
    expect(calls.some((c) => c.url.startsWith("/api/drift/repair") && c.method === "POST")).toBe(true);
  });

  it("walks a failed listing through suggest, validation and apply", async () => {
    render(<App />);
    const fail = await screen.findByText("error");
    fireEvent.click(fail);
    fireEvent.click(await screen.findByText("Suggest fix"));
    expect(await screen.findByText("Rules engine (no model)")).toBeTruthy();
    expect(await screen.findByText(/passes\./)).toBeTruthy();
    fireEvent.click(screen.getByText("Apply and retry"));
    await waitFor(() => expect(calls.some((c) => c.url === "/api/jobs/41/fix" && c.method === "POST")).toBe(true));
  });

  it("switches to the platform screen and lists the generated files", async () => {
    render(<App />);
    fireEvent.click(screen.getByRole("tab", { name: /Platform/ }));
    expect(await screen.findByText(/module "channel_worker"/)).toBeTruthy();
    expect(screen.getByText(/error budget left 33.3%/)).toBeTruthy();
  });
});
