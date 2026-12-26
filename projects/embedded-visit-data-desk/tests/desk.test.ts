import { randomUUID } from "node:crypto";
import { afterAll, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";
import { proxy } from "@/proxy";
import { pool, ready } from "@/lib/db";
import { act, isWorkspaceId, view, type Body, type Carry } from "@/lib/desk";
import { sign, takeMessage, tellHeld } from "@/lib/receiver";

/** Hands the request to the client's code and gives up when the sender does, like a real connection. */
const carry: Carry = async (url, init) => {
  const [, , ws, app, what] = new URL(url).pathname.slice(1).split("/");
  const signal = init.signal as AbortSignal;
  const answer = (what === "inbox" ? takeMessage : tellHeld)(new Request(url, init), ws, app);
  return Promise.race([answer, new Promise<never>((_, no) => signal.addEventListener("abort", () => no(signal.reason)))]);
};

let ws = "";
const go = (b: Body, by: Carry = carry) => act(ws, "sleep", b, by);
const ana = { patient: "sleep-ana" };
const see = async (id = "sleep-ana") => (await view(ws, "sleep")).patients.find((p) => p.id === id)!;
const full = { "program.action": "pause", "tracker.goal": "In bed 23:30, up 06:30", nudge: true };

beforeAll(async () => void (await ready()));
beforeEach(() => void (ws = randomUUID()));
afterAll(async () => void (await pool().end()));

describe("a late request and a withdrawal", () => {
  it("counts the timeout as out, corrects it, and refuses the late request", async () => {
    await go({ do: "safe" });
    expect((await go({ do: "send", ...ana })).status).toBe(424);
    expect(await see()).toMatchObject({ state: "due", client: { data: {}, waiting: 1 } });

    await go({ do: "withdraw", ...ana });
    expect(await see()).toMatchObject({ state: "correction", wrong: ["nudge", "program.action", "tracker.goal"] });

    expect((await go({ do: "send", ...ana })).notice).toMatch(/correction/);
    expect(await see()).toMatchObject({ state: "in_step", client: { number: 2, data: {} } });

    expect((await go({ do: "arrive", ...ana })).notice).toMatch(/refused/);
    const end = await see();
    expect(end).toMatchObject({ state: "in_step", client: { number: 2, data: {}, waiting: 0 } });
    expect(end.client.log.map((l) => `${l.number} ${l.result}`)).toEqual(["2 stored", "1 older"]);
  });

  it("shows the data coming back when the client only skips repeats, and gets it out again", async () => {
    await go({ do: "receiver", receiver: "repeat" });
    await go({ do: "safe" });
    await go({ do: "send", ...ana });
    await go({ do: "withdraw", ...ana });
    await go({ do: "send", ...ana });
    expect((await see()).state).toBe("open_risk");
    await expect(go({ do: "send", ...ana })).rejects.toThrow(/cannot close/);
    await go({ do: "arrive", ...ana });
    expect((await see()).client.data).toEqual(full);
    await go({ do: "check", ...ana });
    expect((await see()).state).toBe("correction");
    await go({ do: "send", ...ana });
    expect(await see()).toMatchObject({ state: "in_step", client: { data: {}, number: 3 } });
  });
});

describe("sending", () => {
  it("retries under the same number, and the client keeps one copy", async () => {
    await go({ do: "safe" });
    await go({ do: "line", line: "lost" });
    expect((await go({ do: "send", ...ana })).status).toBe(424);
    expect((await see()).client.data).toEqual(full);
    expect((await go({ do: "send", ...ana })).notice).toMatch(/same number/);
    expect((await see()).client.log.map((l) => `${l.number} ${l.result}`)).toEqual(["1 stored", "1 repeat"]);
    await expect(go({ do: "send", ...ana })).rejects.toThrow(/Nothing new/);
  });
  it("sends once when the button is pressed twice", async () => {
    await go({ do: "safe" });
    await go({ do: "line", line: "ok" });
    const both = await Promise.allSettled([go({ do: "send", ...ana }), go({ do: "send", ...ana })]);
    expect(both.filter((r) => r.status === "fulfilled")).toHaveLength(1);
    expect((await see()).attempts).toHaveLength(1);
  });
  it("does not lose what is on its way when the permission is withdrawn in that moment", async () => {
    await go({ do: "safe" });
    await go({ do: "line", line: "ok" });
    const slow: Carry = async (u, i) => {
      await go({ do: "withdraw", ...ana });
      expect(await see()).toMatchObject({ state: "correction" });
      return carry(u, i);
    };
    await go({ do: "send", ...ana }, slow);
    expect((await see()).state).toBe("correction");
    await go({ do: "send", ...ana });
    expect((await see()).client.data).toEqual({});
  });
  it("picks up after a sender that was killed", async () => {
    await go({ do: "safe" });
    await pool().query("insert into attempt (ws, app, patient, message_id, number, data, started_at) values ($1, 'sleep', 'sleep-ana', $2, 1, $3, now() - interval '1 minute')", [ws, randomUUID(), JSON.stringify(full)]);
    await go({ do: "line", line: "ok" });
    expect((await go({ do: "send", ...ana })).status).toBe(200);
    expect((await see()).attempts.map((a) => `${a.number} ${a.outcome}`)).toEqual(["1 unknown", "1 delivered"]);
  });
  it("treats a refusal as not arrived", async () => {
    await go({ do: "safe" });
    await go({ do: "line", line: "down" });
    expect((await go({ do: "send", ...ana })).status).toBe(409);
    await go({ do: "withdraw", ...ana });
    expect((await see()).state).toBe("nothing");
  });
  it("sends nothing while a wish goes out unchecked, or for a patient who allowed nothing", async () => {
    await expect(go({ do: "send", ...ana })).rejects.toThrow(/Not sent/);
    await go({ do: "safe" });
    await expect(go({ do: "send", patient: "sleep-dev" })).rejects.toThrow(/Nothing may be sent/);
    expect((await see()).attempts).toHaveLength(0);
  });
  it("writes no patient, field or value into the log", async () => {
    const lines: string[] = [];
    const spy = vi.spyOn(console, "log").mockImplementation((x) => void lines.push(String(x)));
    await go({ do: "safe" });
    await go({ do: "line", line: "ok" });
    await go({ do: "send", ...ana });
    spy.mockRestore();
    expect(lines).toHaveLength(1);
    expect(Object.keys(JSON.parse(lines[0]))).toEqual(["event", "message", "number", "values", "outcome", "ms"]);
    expect(lines[0]).not.toMatch(/ana|pause|goal|23:30/i);
  });
});

describe("the client's door", () => {
  const body = JSON.stringify({ message_id: randomUUID(), number: 1, app_user: "sleep-ana", data: {} });
  const knock = (secret: string, stamp: number, text = body) =>
    takeMessage(new Request("http://x/", { method: "POST", body: text, headers: { "x-timestamp": String(stamp), "x-signature": sign(secret, String(stamp), body) } }), ws, "sleep");
  it("refuses a wrong secret, a changed body and an old signature", async () => {
    await view(ws, "sleep");
    const { secret } = (await pool().query("select secret from workspace where id = $1", [ws])).rows[0];
    expect((await knock("wrong", Date.now())).status).toBe(401);
    expect((await knock(secret, Date.now(), body + " ")).status).toBe(401);
    expect((await knock(secret, Date.now() - 6 * 60_000)).status).toBe(401);
    expect((await knock(secret, Date.now())).status).toBe(200);
  });
});

describe("visitors", () => {
  it("do not see each other's work, and a reset touches one of them", async () => {
    const other = randomUUID();
    await go({ do: "safe" });
    expect((await view(other, "sleep")).asks.every((a) => a.road === "post")).toBe(true);
    await act(other, "sleep", { do: "safe" });
    await go({ do: "reset" });
    expect((await view(ws, "sleep")).asks.every((a) => a.road === "post")).toBe(true);
    expect((await view(other, "sleep")).asks.some((a) => a.road === "post")).toBe(false);
  });
  it("open one new desk from two tabs at once", async () => {
    const [a, b] = await Promise.all([view(ws, "sleep"), view(ws, "sleep")]);
    expect([a.patients.length, b.patients.length]).toEqual([8, 8]);
  });
  it("gets a new desk when the cookie is damaged, and keeps a good one", () => {
    const visit = (value: string) => proxy(new NextRequest("http://x/", { headers: { cookie: `desk=${value}` } })).cookies.get("desk")?.value;
    expect(isWorkspaceId(visit("damaged"))).toBe(true);
    expect(visit(randomUUID())).toBeUndefined();
  });
  it("stores a request with half a character in it", async () => {
    expect((await go({ do: "read", message: "Show the diagnosis on the home screen \ud83d" })).status).toBe(200);
  });
  it("says a restored request was put back, not who read it", async () => {
    await go({ do: "restore", message: "Show the dose.", asks: [{ field: "dose", use: "show", road: "card", quote: "" }] });
    expect((await view(ws, "sleep")).readBy).toBe("restored");
  });
  it("refuses input it does not know with a plain sentence", async () => {
    for (const b of [{ do: "x" }, { do: "read", message: "" }, { do: "read", message: "x".repeat(4001) }, { do: "read", message: "hello" }, { do: "ask", pos: 99 }, { do: "ask", pos: 0, road: "constructor" }, { do: "send", patient: "nobody" }, { do: "restore", asks: [{ field: "ssn" }], message: "x" }])
      await expect(go(b)).rejects.toMatchObject({ status: 422 });
  });
});
