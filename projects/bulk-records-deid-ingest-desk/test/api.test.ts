import { GET as health } from "@/app/health/route";

test("health is 200", async () => {
  const r = health();
  expect(r.status).toBe(200);
});
