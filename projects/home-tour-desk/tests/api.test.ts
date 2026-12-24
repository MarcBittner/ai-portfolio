import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { createApp } from "../src/server/app";
import { HOMES } from "../src/server/homes";
import { percentile } from "../src/server/ops";
import { tourDays } from "../src/server/tours";

const { app, retry } = createApp();
let server: ReturnType<typeof app.listen>;
let base = "";
beforeAll(async () => {
  await new Promise<void>((done) => (server = app.listen(0, () => done())));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
afterAll(() => void server.close());

const call = async (path: string, body?: unknown, desk = "a") => {
  const res = await fetch(base + path, {
    method: body ? "POST" : "GET",
    headers: { "content-type": "application/json", "x-desk-id": desk },
    body: body ? JSON.stringify(body) : undefined,
  });
  return { status: res.status, data: await res.json() };
};

describe("api", () => {
  it("raises an alert while the calendar is down and clears it after recovery", async () => {
    const tour = { homeId: HOMES[1].id, day: tourDays()[0], time: "10:00", name: "Sam", email: "sam@example.com" };
    await call("/api/drill/calendar", { mode: "down" });
    expect((await call("/api/tours", tour)).status).toBe(202);
    const during = (await call("/api/ops")).data;
    expect(during.alerts.map((a: { name: string }) => a.name)).toContain("Tours waiting on the agent calendar");
    expect(JSON.stringify(during.lines)).not.toContain("sam@example.com");
    expect((await call("/api/ops", undefined, "b")).data.alerts).toEqual([]);
    await call("/api/drill/calendar", { mode: "healthy" });
    await retry();
    expect((await call("/api/ops")).data.alerts).toEqual([]);
    expect((await call("/api/tours")).data.tours[0].status).toBe("confirmed");
  });

  it("serves health and homes", async () => {
    expect((await call("/health")).status).toBe(200);
    expect((await call("/api/homes?kind=buy")).data.homes.length).toBeGreaterThan(0);
  });

  it("computes percentiles", () => {
    expect(percentile([10, 20, 30, 40, 1000], 50)).toBe(30);
    expect(percentile([10, 20, 30, 40, 1000], 95)).toBe(1000);
    expect(percentile([], 95)).toBe(0);
  });
});
