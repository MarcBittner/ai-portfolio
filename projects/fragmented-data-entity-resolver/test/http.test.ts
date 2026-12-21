import { emptyState } from "../lib/engine/types";
import { Unavailable } from "../lib/errors";
import { handle } from "../lib/http";
import { ensureVisitor, touchVisitor } from "../lib/state";
import { supabaseStore } from "../lib/supabase-store";
import { getWorld } from "../lib/world";

jest.mock("../lib/world", () => ({ getWorld: jest.fn() }));
jest.mock("../lib/state", () => ({ ensureVisitor: jest.fn(), touchVisitor: jest.fn() }));
jest.mock("../lib/supabase-store", () => ({ supabaseStore: { load: jest.fn() } }));

const world = getWorld as jest.Mock, ensure = ensureVisitor as jest.Mock, touch = touchVisitor as jest.Mock, load = supabaseStore.load as jest.Mock;
const VID = "11111111-2222-3333-4444-555555555555";
const req = (method: string, headers: Record<string, string> = {}, path = "/api/run") =>
  new Request(`http://x${path}`, { method, headers: { ...headers, "content-type": "application/json" }, body: method === "POST" ? "{}" : undefined });

beforeEach(() => {
  jest.resetAllMocks();
  world.mockResolvedValue({});
  touch.mockResolvedValue(undefined);
  load.mockResolvedValue(emptyState());
  jest.spyOn(console, "error").mockImplementation(() => {});
});

describe("api handler", () => {
  it("serves a read with no session from an empty state and creates no visitor", async () => {
    const seen: unknown[] = [];
    const res = await handle(req("GET"), async (c) => { seen.push(await c.state()); return { ok: true }; });
    expect(res.status).toBe(200);
    expect(seen[0]).toEqual(emptyState());
    expect(load).not.toHaveBeenCalled();
    expect(ensure).not.toHaveBeenCalled();
  });

  it("loads the visitor's own state on a read with a session", async () => {
    await handle(req("GET", { "x-vid": VID }), (c) => c.state());
    expect(load).toHaveBeenCalledWith("sports");
    expect(ensure).not.toHaveBeenCalled();
  });

  it("refuses a write with no session", async () => {
    const res = await handle(req("POST"), () => ({}));
    expect(res.status).toBe(401);
    expect(ensure).not.toHaveBeenCalled();
  });

  it("creates the visitor on the first write", async () => {
    const res = await handle(req("POST", { "x-vid": VID, "x-client-ip": "1.2.3.4" }), (c) => ({ ip: c.ip }));
    expect(ensure).toHaveBeenCalledWith(VID);
    expect(await res.json()).toEqual({ ip: "1.2.3.4" });
  });

  it("answers 503 when the database is unavailable and 500 for any other fault", async () => {
    world.mockRejectedValueOnce(new Unavailable("data is not loaded yet"));
    const down = await handle(req("GET"), () => ({}));
    expect(down.status).toBe(503);
    expect(down.headers.get("retry-after")).toBe("3");
    world.mockRejectedValueOnce(new Error("rs_state: permission denied"));
    const bug = await handle(req("GET"), () => ({}));
    expect(bug.status).toBe(500);
    expect(bug.headers.get("retry-after")).toBeNull();
  });
});
