import { randomUUID } from "node:crypto";
import type { INestApplication } from "@nestjs/common";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { createApp } from "../server/app.js";
import { parseAnswer } from "../server/model.js";

let app: INestApplication;
let base = "";
beforeAll(async () => {
  app = await createApp();
  await app.listen(0, "127.0.0.1");
  base = `http://127.0.0.1:${(app.getHttpServer().address() as { port: number }).port}`;
});
afterAll(() => app?.close());

const visitor = () => {
  const space = randomUUID();
  return async (method: string, path: string, body?: unknown) => {
    const r = await fetch(base + path, {
      method, headers: { "content-type": "application/json", "x-space": space }, body: body === undefined ? undefined : JSON.stringify(body),
    });
    return { status: r.status, body: await r.json() };
  };
};
const send = (key: string, text: string) => ({ key, visitId: "v1", text });
const points = (state: any, name: string) => state.board.people.find((p: any) => p.name === name)?.points ?? 0;

describe("one comment counts once", () => {
  it("answers a repeated request with the first result", async () => {
    const go = visitor();
    const key = randomUUID();
    const before = points((await go("GET", "/api/state")).body, "Priya Raman");
    const a = await go("POST", "/api/comments", send(key, "Priya was wonderful."));
    const b = await go("POST", "/api/comments", send(key, "Priya was wonderful."));
    expect([a.status, a.body.repeated, b.body.repeated, b.body.commentId]).toEqual([201, false, true, a.body.commentId]);
    expect(points((await go("GET", "/api/state")).body, "Priya Raman")).toBe(before + 10);
  });
  it("holds when ten copies arrive at the same moment", async () => {
    const go = visitor();
    const key = randomUUID();
    const before = points((await go("GET", "/api/state")).body, "Priya Raman");
    const all = await Promise.all(Array.from({ length: 10 }, () => go("POST", "/api/comments", send(key, "Priya was wonderful."))));
    expect(all.filter((r) => !r.body.repeated)).toHaveLength(1);
    expect(points((await go("GET", "/api/state")).body, "Priya Raman")).toBe(before + 10);
  });
  it("refuses the same key for another text", async () => {
    const go = visitor();
    const key = randomUUID();
    await go("POST", "/api/comments", send(key, "Danny was wonderful."));
    expect((await go("POST", "/api/comments", send(key, "Priya was wonderful."))).status).toBe(409);
  });
  it("gives points once a stay, however many thanks one patient writes", async () => {
    const go = visitor();
    await go("GET", "/api/state");
    for (const t of ["Tomas was wonderful.", "Tomas was so patient."]) await go("POST", "/api/comments", send(randomUUID(), t));
    const s = (await go("GET", "/api/state")).body;
    expect(points(s, "Tomas Vale")).toBe(10);
    expect(s.board.people.find((p: any) => p.name === "Tomas Vale").thanks).toBe(3); // the sample comment and two more
  });
});

describe("a person decides", () => {
  const held = async (go: ReturnType<typeof visitor>) => (await go("GET", "/api/state")).body.held.find((p: any) => p.candidates.length === 2);

  it("sends a held thank-you to the person chosen, once", async () => {
    const go = visitor();
    const p = await held(go);
    const body = { action: "send", caregiverIds: [p.candidates[0]] };
    const both = await Promise.all([go("POST", `/api/pieces/${p.id}/decide`, body), go("POST", `/api/pieces/${p.id}/decide`, body)]);
    expect(both.map((r) => r.status).sort()).toEqual([201, 409]);
    const s = (await go("GET", "/api/state")).body;
    expect(s.board.people.find((x: any) => x.id === p.candidates[0]).points).toBe(10);
  });
  it("does not send thanks to someone who was not there", async () => {
    const go = visitor();
    const p = await held(go);
    const r = await go("POST", `/api/pieces/${p.id}/decide`, { action: "send", caregiverIds: ["helen"] });
    expect(r.status).toBe(422);
    expect(r.body.message).toContain("Helen Brandt");
  });
  it("takes points back with a second entry when a caregiver says it was not me", async () => {
    const go = visitor();
    const s0 = (await go("GET", "/api/state")).body;
    const item = s0.board.items.find((i: any) => i.caregiverIds.includes("daniel"));
    const r = await go("POST", `/api/pieces/${item.id}/not-me`, { caregiverId: "daniel" });
    expect(r.status).toBe(201);
    const s = (await go("GET", "/api/state")).body;
    expect(points(s, "Daniel Osei")).toBe(points(s0, "Daniel Osei") - 10);
    expect(s.ledger.filter((l: any) => l.caregiverId === "daniel").map((l: any) => l.points)).toEqual([10, -10]);
    expect(s.held.some((h: any) => h.id === item.id)).toBe(true);
    expect((await go("POST", `/api/pieces/${item.id}/not-me`, { caregiverId: "daniel" })).status).toBe(409);
  });
  it("after it was not me, suggests only who was in question before", async () => {
    const go = visitor();
    const p = await held(go);
    await go("POST", `/api/pieces/${p.id}/decide`, { action: "send", caregiverIds: ["maria-s"] });
    await go("POST", `/api/pieces/${p.id}/not-me`, { caregiverId: "maria-s" });
    const again = (await go("GET", "/api/state")).body.held.find((h: any) => h.id === p.id);
    expect(again.candidates).toEqual(["maria-k"]);
  });
  it("a safety report can only be closed as read, never sent as thanks", async () => {
    const go = visitor();
    const p = (await go("GET", "/api/state")).body.safety[0];
    expect((await go("POST", `/api/pieces/${p.id}/decide`, { action: "send", caregiverIds: ["priya"] })).status).toBe(409);
    expect((await go("POST", `/api/pieces/${p.id}/decide`, { action: "read" })).status).toBe(201);
  });
});

describe("visitors and wrong input", () => {
  it("keeps two visitors apart", async () => {
    const [a, b] = [visitor(), visitor()];
    await a("GET", "/api/state");
    await a("POST", "/api/comments", send(randomUUID(), "Priya was wonderful."));
    expect(points((await a("GET", "/api/state")).body, "Priya Raman")).toBe(10);
    expect(points((await b("GET", "/api/state")).body, "Priya Raman")).toBe(0);
    const held = (await a("GET", "/api/state")).body.held[0];
    expect((await b("POST", `/api/pieces/${held.id}/decide`, { action: "drop" })).status).toBe(404);
  });
  it("two first requests of one visitor make one sample", async () => {
    const go = visitor();
    const [x, y] = await Promise.all([go("GET", "/api/state"), go("GET", "/api/state")]);
    expect([x.status, y.status]).toEqual([200, 200]);
    expect((await go("GET", "/api/state")).body.comments).toHaveLength(1);
  });
  it.each([
    [{ key: "x", visitId: "v1", text: "hi there" }, 422],
    [{ key: randomUUID(), visitId: "nope", text: "hi there" }, 422],
    [{ key: randomUUID(), visitId: "v1", text: "   " }, 422],
    [{ key: randomUUID(), visitId: "v1", text: "x".repeat(3001) }, 422],
  ])("refuses %#", async (body, status) => {
    const r = await visitor()("POST", "/api/comments", body);
    expect(r.status).toBe(status);
    expect(r.body.message).toBeTruthy();
  });
  it("adds a caregiver, who can then be thanked", async () => {
    const go = visitor();
    const r = await go("POST", "/api/caregivers", { visitId: "v1", name: "Bettina Marsh", goesBy: "", role: "Nurse", shift: "day" });
    expect(r.status).toBe(201);
    await go("POST", "/api/comments", send(randomUUID(), "Bettina was wonderful."));
    expect(points((await go("GET", "/api/state")).body, "Bettina Marsh")).toBe(10);
  });
  it("checks an edited answer without saving it", async () => {
    const go = visitor();
    const s = (await go("GET", "/api/state")).body;
    const r = await go("POST", "/api/check", { commentId: s.comments[0].id, answer: JSON.stringify({ pieces: [] }) });
    expect(r.status).toBe(201);
    expect(r.body.pieces.every((p: any) => p.leftOut)).toBe(true);
    expect((await go("GET", "/api/state")).body.comments).toEqual(s.comments);
    expect((await go("POST", "/api/check", { commentId: s.comments[0].id, answer: "not json" })).status).toBe(422);
  });
  it("keeps text as text in the database", async () => {
    const go = visitor();
    const text = "Danny was wonderful'); DROP TABLE pieces; -- <b>x</b>";
    expect((await go("POST", "/api/comments", send(randomUUID(), text))).status).toBe(201);
    expect((await go("GET", "/api/state")).body.comments[0].text).toBe(text);
  });
  it("leads an address that does not exist to the page, and keeps errors of the interface as errors", async () => {
    const web = await createApp("web");
    await web.listen(0, "127.0.0.1");
    try {
      const at = `http://127.0.0.1:${(web.getHttpServer().address() as { port: number }).port}`;
      const r = await fetch(`${at}/no/such/page`, { redirect: "manual" });
      expect([r.status, r.headers.get("location")]).toEqual([302, "/"]);
      expect((await fetch(`${at}/api/nothing`)).status).toBe(404);
      expect((await fetch(`${at}/health`)).status).toBe(200);
    } finally {
      await web.close();
    }
  });
  it("reset brings the sample back", async () => {
    const go = visitor();
    await go("POST", "/api/comments", send(randomUUID(), "Priya was wonderful."));
    await go("POST", "/api/reset");
    expect((await go("GET", "/api/state")).body.comments).toHaveLength(1);
  });
});

describe("the model's answer", () => {
  const roster = new Set(["daniel", "priya"]);
  it("is read from a code fence", () =>
    expect(parseAnswer('```json\n{"pieces":[{"quote":"a","kind":"thanks","caregiverIds":["daniel"]}]}\n```', roster)).toHaveLength(1));
  it.each(["", "sorry", '{"pieces":3}', '{"pieces":[{"quote":1}]}', '{"pieces":[{"quote":"a","kind":"party","caregiverIds":[]}]}'])(
    "is refused when it is %s", (t) => expect(() => parseAnswer(t, roster)).toThrow());
  it("cannot bring in a person who is not on the roster", () =>
    expect(parseAnswer('{"pieces":[{"quote":"a","kind":"thanks","caregiverIds":["ghost","priya"]}]}', roster)[0].caregiverIds).toEqual(["priya"]));
  it("falls back to plain rules when the address is dead", async () => {
    process.env.LLM_GATEWAY_URL = "http://127.0.0.1:9";
    try {
      const go = visitor();
      const r = await go("POST", "/api/comments", send(randomUUID(), "Danny was wonderful."));
      expect(r.status).toBe(201);
      expect((await go("GET", "/api/state")).body.comments[0].source).toBe("Plain rules, the model gave no usable answer");
    } finally {
      delete process.env.LLM_GATEWAY_URL;
    }
  });
});
