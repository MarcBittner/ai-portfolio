import { afterAll, beforeAll, expect, test } from "bun:test";

let server: ReturnType<typeof Bun.serve>;
let url: string;
beforeAll(async () => {
  delete process.env.LLM_GATEWAY_URL;
  const mod = (await import("../src/server.ts")).default;
  server = Bun.serve({ ...mod, port: 0 });
  url = `localhost:${server.port}`;
});
afterAll(() => server.stop(true));

test("strict CSP on the host page", async () => {
  const csp = (await fetch(`http://${url}/`)).headers.get("content-security-policy")!;
  expect(csp).toContain("default-src 'none'");
  expect(csp).not.toContain("unsafe");
});

test("websocket refuses a foreign origin", async () => {
  const res = await fetch(`http://${url}/ws?key=pk_demo_ledgerly`, { headers: { origin: "https://evil.example" } });
  expect(res.status).toBe(403);
});

test("streams an answer and queues the email only after approval", async () => {
  const ws = new WebSocket(`ws://${url}/ws?key=pk_demo_ledgerly`, { headers: { origin: `http://${url}` } } as any);
  const seen: any[] = [];
  const until = (type: string) => new Promise<any>((resolve) => {
    ws.onmessage = (m) => { const e = JSON.parse(String(m.data)); seen.push(e); if (e.type === type) resolve(e); };
  });
  await new Promise((r) => (ws.onopen = r));
  const done = until("done");
  ws.send(JSON.stringify({ type: "ask", message: "Draft a follow-up email to Northwind", useModel: false }));
  await done;
  expect(seen.filter((e) => e.type === "delta").length).toBeGreaterThan(5);
  expect(seen.some((e) => e.type === "approval")).toBe(true);
  const decided = until("decided");
  ws.send(JSON.stringify({ type: "decide", approve: true }));
  expect((await decided).text).toContain("outbox job #");
  ws.close();
}, 15000);
