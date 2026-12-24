import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { until } from "./platform.ts";
import { processes, START_MS } from "./processes.ts";

describe("10. control is stopped", () => {
  let p: Awaited<ReturnType<typeof processes>>;
  beforeAll(async () => { p = await processes([]); }, START_MS);
  afterAll(() => p.stop());

  it("the page works first", async () => { expect((await p.api("/api/state")).status).toBe(200); });

  it("control is stopped: gateways decide on; after 30 seconds changes are refused and reads work", async () => {
    p.running.control!.kill("SIGKILL");
    const read = `{ graph(id: "shop") { environment(name: "prod") { usage { requests } } } }`;
    const change = `mutation { checkPart(graph: "shop", part: "orders", schema: "type A { a: Int }") { ok } }`;
    for (const g of p.gateways) {
      expect((await p.direct(g, "security-ops", read)).body.errors).toBeUndefined();
      expect((await p.direct(g, "security-ops", change)).status).toBe(200);
    }
    const stopped = Date.now();
    await until(async () => (await p.direct(p.gateways[0]!, "security-ops", change)).status === 403, 40_000, "changes are refused");
    expect(Date.now() - stopped).toBeGreaterThan(25_000);
    const no = await p.direct(p.gateways[0]!, "security-ops", change);
    expect(no.body.errors[0].extensions.code).toBe("REVOCATION_LIST_OLD");
    expect((await p.direct(p.gateways[0]!, "security-ops", read)).body.errors).toBeUndefined();
  }, 60_000);
});
