import type { AddressInfo } from "node:net";
import { describe, expect, it } from "vitest";
import { ticketPayload, validate } from "../src/flow.js";
import { personById } from "../src/permissions.js";
import { app } from "../src/server.js";
import { Store } from "../src/store.js";
import type { NewRequest } from "../src/types.js";

const [maya, omar, priya, lena, sam] = ["maya", "omar", "priya", "lena", "sam"].map((id) => personById(id)!);

const input: NewRequest = {
  type: "Policy exception",
  title: "Allow an old VPN client",
  system: "VPN",
  sensitivity: "Restricted",
  severity: "Low",
  days: 45,
  justification: "The vendor cannot upgrade until next month.",
};

const measure = (s: Store, who = priya, name = "Open requests") => s.view(who).measures.find((m) => m.name === name)!.value;

describe("approvals", () => {
  it("sends a high risk request to the analyst and then the CISO, and dates the expiry", () => {
    const s = new Store();
    const r = s.submit(maya, input);
    expect(() => s.decide(lena, r.id, true)).toThrow(/Cyber Analysts/);
    expect(s.decide(priya, r.id, true).status).toBe("Waiting for CISO");
    expect(() => s.decide(priya, r.id, true)).toThrow(/CISO/);
    const done = s.decide(lena, r.id, true);
    expect(done.status).toBe("Approved");
    expect(done.expiresAt! - done.decidedAt!).toBe(45 * 86_400_000);
  });

  it("never lets anyone approve their own request", () => {
    const s = new Store();
    const r = s.submit(priya, input);
    expect(() => s.decide(priya, r.id, true)).toThrow(/own request/);
  });

  it("reminds, then escalates a silent analyst step to the CISO", () => {
    const s = new Store();
    const r = s.submit(maya, { ...input, sensitivity: "Internal", days: 5 });
    s.advance(25);
    expect(r.reminded).toBe(true);
    s.advance(1);
    expect(s.decide(lena, r.id, true).status).toBe("Approved");
  });

  it("refuses a form that is incomplete", () => {
    expect(validate({ ...input, title: "x", days: 400, justification: "short" })).toHaveLength(3);
    expect(() => new Store().submit(sam, input)).toThrow(/cannot add/);
  });
});

describe("flow", () => {
  it("fails loudly when ticketing is down and resubmits without a second ticket", () => {
    const s = new Store();
    s.setTicketing(priya, true);
    const r = s.submit(maya, input);
    expect(r.status).toBe("Needs attention");
    const failed = s.view(priya).runs![0];
    expect(failed.status).toBe("Failed");
    expect(s.view(priya).alerts![0].text).toContain(r.id);
    s.setTicketing(priya, false);
    const tickets = s.tickets.size;
    s.resubmit(priya, failed.id);
    expect(r.status).toBe("Waiting for analyst");
    expect(s.tickets.size).toBe(tickets + 1);
    expect(() => s.resubmit(priya, failed.id)).toThrow(/failed run/);
    expect(() => s.resubmit(maya, failed.id)).toThrow(/security team/);
  });

  it("keeps the justification inside unless the data is Internal", () => {
    const s = new Store();
    expect(ticketPayload(s.submit(maya, input))).not.toHaveProperty("justification");
    expect(ticketPayload(s.submit(maya, { ...input, sensitivity: "Internal" }))).toHaveProperty("justification");
  });
});

describe("security trimming", () => {
  it("shows requesters their own items and leads their department without the justification", () => {
    const s = new Store();
    expect(s.view(omar).requests.every((r) => r.requester === "omar")).toBe(true);
    const lead = s.view(sam);
    expect(lead.requests.every((r) => r.department === "Finance" && r.justification === null)).toBe(true);
    expect(lead.runs).toBeNull();
    const mine = s.submit(maya, input);
    expect(() => s.decide(omar, mine.id, true)).toThrow(/No such item/);
  });

  it("counts only the rows the viewer may read", () => {
    const s = new Store();
    expect(Number(measure(s))).toBe(Number(measure(s, maya)) + Number(measure(s, omar)));
    const before = Number(measure(s));
    s.submit(maya, input);
    expect(Number(measure(s))).toBe(before + 1);
    expect(measure(s, sam)).toBe(measure(s, omar));
  });
});

describe("http", () => {
  it("serves health, requires an identity and returns the permission error", async () => {
    const server = app(new Store(), "/nonexistent").listen(0);
    const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
    try {
      expect((await fetch(`${base}/health`)).status).toBe(200);
      expect((await fetch(`${base}/api/view`)).status).toBe(401);
      const view = await (await fetch(`${base}/api/view?as=priya`)).json();
      const res = await fetch(`${base}/api/requests/${view.requests[0].id}/decision?as=maya`, { method: "POST", body: '{"approve":true}' });
      expect([403, 404]).toContain(res.status);
      expect((await fetch(`${base}/api/requests?as=maya`, { method: "POST", body: "nope" })).status).toBe(400);
    } finally {
      server.close();
    }
  });
});
