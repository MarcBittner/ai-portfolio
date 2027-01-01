import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { createApp, GETS, POSTS } from "../src/server/app";
import { evals, runSample, type View } from "../src/server/view";
import { SAMPLES, TASKS } from "../src/evals/tasks";

const server = createServer(createApp("no-web-here"));
let base = "";
beforeAll(() => new Promise<void>((done) => server.listen(0, () => {
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  done();
})));
afterAll(() => { server.close(); });

let visits = 0;
const visitor = () => `visitor-${Date.now()}-${++visits}-aaaaaaaa`;
async function post(who: string, path: string, body: object = {}) {
  const res = await fetch(base + path, { method: "POST", headers: { "x-session": who }, body: JSON.stringify(body) });
  return { status: res.status, body: await res.json() };
}
const get = async (who: string) => (await (await fetch(`${base}/api/view`, { headers: { "x-session": who } })).json()) as View;
const yesTo = (card: NonNullable<View["request"]>["cards"][number], who?: string) =>
  ({ proposalId: card.id, yes: true, with: card.with, versions: card.versions, who });
const ask = async (who: string, sample = "wool") => (await post(who, "/api/run", { sample, sentence: false })).body as View;

describe("the recorded answers", () => {
  it("cover every ready request and all 40 test requests, without and with the sentence", () => {
    for (const id of SAMPLES) {
      for (const sentence of [false, true]) expect(runSample(id, sentence)).not.toBeNull();
    }
    expect(evals().rows).toHaveLength(TASKS.length);
  });

  it("give a first request with changes that hang together", async () => {
    const v = await ask(visitor(), "markup");
    expect(v.request!.cards.length).toBeGreaterThanOrEqual(4);
    expect(v.request!.cards.some((c) => c.state === "with")).toBe(true);
  });
});

describe("the program behind the page", () => {
  it("moves nothing before a yes, then puts it back, and keeps visitors apart", async () => {
    const a = visitor(), b = visitor();
    const v = await ask(a);
    expect(v.changed).toBe(false);
    const done = await post(a, "/api/decide", yesTo(v.request!.cards[0]));
    expect(done.status).toBe(200);
    expect((await get(a)).changed).toBe(true);
    expect((await get(b)).record).toEqual([]);
    expect((await post(a, "/api/undo")).body.changed).toBe(false);
    expect((await post(a, "/api/reset")).body.record).toEqual([]);
  });

  it("does one yes when two arrive together", async () => {
    const a = visitor();
    const card = (await ask(a)).request!.cards[0];
    const both = await Promise.all([1, 2].map(() => post(a, "/api/decide", yesTo(card))));
    expect(both.map((r) => r.status).sort()).toEqual([200, 409]);
  });

  it("refuses the pricing colleague's yes to a fabric however the address is written", async () => {
    expect([...GETS, ...Object.keys(POSTS)].sort()).toEqual([
      "/api/decide", "/api/edit", "/api/evals", "/api/meta", "/api/reset", "/api/run", "/api/undo", "/api/view", "/health",
    ]);
    const a = visitor();
    const card = (await ask(a)).request!.cards[0];
    for (const path of ["/api/decide", "/%61pi/decide", "//api/decide", "/API/DECIDE", "/api/decide/"]) {
      expect([403, 404]).toContain((await post(a, path, yesTo(card, "pricing"))).status);
    }
    expect((await get(a)).changed).toBe(false);
  });

  it("answers plainly to bad input and stays up", async () => {
    const a = visitor();
    expect((await post(a, "/api/run", { sample: "locked-price", sentence: false })).status).toBe(422);
    expect((await post(a, "/api/decide", { proposalId: "1" })).status).toBe(422);
    expect((await post(a, "/api/edit", { itemId: 1, field: "price", to: "x".repeat(9000), version: 1 })).status).toBe(422);
    expect((await fetch(`${base}/..%2f..%2fetc%2fpasswd`)).status).toBe(404);
    expect((await fetch(`${base}/health`)).status).toBe(200);
  });
});
