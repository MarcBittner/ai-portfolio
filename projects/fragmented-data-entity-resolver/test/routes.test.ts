import { GET as audit } from "../app/api/audit/route";
import { POST as decide } from "../app/api/decide/route";
import { GET as entities } from "../app/api/entities/route";
import { GET as evalRoute } from "../app/api/eval/route";
import { POST as propose } from "../app/api/propose/route";
import { GET as queue } from "../app/api/queue/route";
import { GET as records } from "../app/api/records/route";
import { POST as reset } from "../app/api/reset/route";
import { GET as run } from "../app/api/run/route";
import { GET as transfers } from "../app/api/transfers/route";
import type { Kind } from "../lib/engine/types";
import { worldFromSeed } from "../lib/seed";
import { supabaseStore } from "../lib/supabase-store";

jest.mock("../lib/world", () => ({ getWorld: (kind: Kind) => Promise.resolve(jest.requireActual("../lib/seed").worldFromSeed(kind)) }));
jest.mock("../lib/state", () => ({ ensureVisitor: jest.fn(), touchVisitor: jest.fn() }));
jest.mock("../lib/supabase-store", () => ({ supabaseStore: { load: jest.fn(), reset: jest.fn() } }));

const get = (path: string) => new Request(`http://x${path}`);
const post = (path: string) => new Request(`http://x${path}`, { method: "POST", body: "{}", headers: { "content-type": "application/json" } });

describe("api routes without a session", () => {
  it.each([["run", run], ["queue", queue], ["entities", entities], ["eval", evalRoute], ["audit", audit], ["records", records], ["transfers", transfers]] as const)(
    "%s answers from an empty state and never reads a visitor's rows",
    async (name, route) => {
      for (const d of ["sports", "customer"] as Kind[]) {
        if (name === "transfers" && d === "customer") continue;
        const res = await route(get(`/api/${name}?d=${d}`));
        expect(res.status).toBe(200);
        await res.json();
      }
      expect(supabaseStore.load).not.toHaveBeenCalled();
    },
  );

  it("transfers lists every portal entry as still open", async () => {
    const rows = await (await transfers(get("/api/transfers"))).json();
    expect(rows.length).toBe(worldFromSeed("sports").records.filter((r) => r.source === "portal").length);
  });

  it.each([["decide", decide], ["propose", propose], ["reset", reset]] as const)("%s needs a session", async (name, route) => {
    expect((await route(post(`/api/${name}`))).status).toBe(401);
  });
});
