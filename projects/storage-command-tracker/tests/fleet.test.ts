import { describe, expect, it } from "vitest";
import { advance, ApiError, checkUnit, seed, send, setLink, siteTotals, type SendRequest } from "@/lib/fleet";
import { explain } from "@/lib/explain";
import type { Fleet, Mode } from "@/lib/types";

let n = 0;
const cmd = (f: Fleet, unitId: string, mode: Mode = "discharge", kw = 100) => {
  const expectedVersion = f.units.find((u) => u.id === unitId)!.desired.version;
  return send(f, { unitId, mode, kw, expectedVersion }, `k${++n}`).command;
};
const unit = (f: Fleet, id: string) => f.units.find((u) => u.id === id)!;
const status = (e: unknown) => (e as ApiError).status;
const thrown = (fn: () => unknown) => {
  try {
    fn();
  } catch (e) {
    return status(e);
  }
  return 0;
};

describe("command lifecycle", () => {
  it("is applied only once the unit confirms, and lowers grid draw", () => {
    const f = seed();
    const c = cmd(f, "BAT-1", "discharge", 200);
    advance(f, 2);
    expect(c.status).toBe("waiting");
    advance(f, 2);
    expect(c.status).toBe("applied");
    expect(siteTotals(f, "north")).toMatchObject({ meterKw: 1140, confirmedKw: 200, overKw: 140 });
  });

  it("with lost replies runs once, gives up, then reads the unit", () => {
    const f = seed();
    setLink(f, "FW-1", "replies_lost");
    const c = cmd(f, "FW-1", "discharge", 150);
    advance(f, 50);
    expect(c).toMatchObject({ status: "no_answer", attempts: 3 });
    expect(c.log.filter((l) => l.text.includes("is now running"))).toHaveLength(1);
    expect(c.log.filter((l) => l.text.includes("not run again"))).toHaveLength(2);
    expect(siteTotals(f, "north")).toMatchObject({ actualKw: 150, confirmedKw: 0 });
    checkUnit(f, c.id);
    expect(c.status).toBe("applied");
    expect(siteTotals(f, "north").confirmedKw).toBe(150);
  });

  it("does not let a late older command undo a newer one", () => {
    const f = seed();
    setLink(f, "BAT-1", "slow");
    const old = cmd(f, "BAT-1", "discharge", 250);
    setLink(f, "BAT-1", "healthy");
    cmd(f, "BAT-1", "standby", 0);
    advance(f, 30);
    expect(old.status).toBe("superseded");
    expect(unit(f, "BAT-1").actual.mode).toBe("standby");
    expect(old.log.at(-1)!.text).toContain("ignored it");
  });

  it("gives a reconnecting unit only the latest wanted state", () => {
    const f = seed();
    setLink(f, "BAT-1", "offline");
    const first = cmd(f, "BAT-1", "discharge", 200);
    const second = cmd(f, "BAT-1", "discharge", 50);
    advance(f, 10);
    setLink(f, "BAT-1", "healthy");
    advance(f, 5);
    expect([first.status, second.status]).toEqual(["superseded", "applied"]);
    expect(unit(f, "BAT-1").actual.kw).toBe(50);
  });

  it("never runs a command that expired while the unit was offline", () => {
    const f = seed();
    setLink(f, "BAT-1", "offline");
    const c = cmd(f, "BAT-1");
    advance(f, 70);
    expect(c.status).toBe("no_answer");
    setLink(f, "BAT-1", "healthy");
    advance(f, 10);
    expect(c.status).toBe("expired");
    expect(unit(f, "BAT-1").actual.mode).toBe("standby");
  });

  it("closes a silent command that the unit turns out to have run", () => {
    const f = seed();
    setLink(f, "FW-1", "replies_lost");
    const c = cmd(f, "FW-1", "discharge", 150);
    advance(f, 90);
    checkUnit(f, c.id);
    expect(c.status).toBe("applied");
  });

  it("lets the unit refuse below its charge reserve", () => {
    const f = seed();
    const c = cmd(f, "BAT-2");
    advance(f, 5);
    expect(c.status).toBe("rejected");
    expect(c.reason).toContain("reserve");
  });
});

describe("API rules", () => {
  const req: SendRequest = { unitId: "BAT-1", mode: "discharge", kw: 100, expectedVersion: 0 };

  it("replays the same key and refuses it for a different command", () => {
    const f = seed();
    const a = send(f, req, "same");
    const b = send(f, req, "same");
    expect(b).toMatchObject({ replayed: true, command: a.command });
    expect(f.commands).toHaveLength(1);
    expect(thrown(() => send(f, { ...req, kw: 120 }, "same"))).toBe(409);
  });

  it("refuses a write made from a stale screen", () => {
    const f = seed();
    send(f, req, "a");
    expect(thrown(() => send(f, req, "b"))).toBe(409);
  });

  it("validates before anything is sent", () => {
    const f = seed();
    expect(thrown(() => send(f, { ...req, kw: 900 }, "a"))).toBe(422);
    expect(thrown(() => send(f, { ...req, kw: 0 }, "b"))).toBe(422);
    expect(thrown(() => send(f, { ...req, unitId: "NOPE" }, "c"))).toBe(404);
    expect(thrown(() => send(f, req, ""))).toBe(400);
    expect(f.inFlight).toHaveLength(0);
  });
});

describe("site note", () => {
  const model = (text: string) => async () => ({ text, label: "test model" });

  it("shows a note that sticks to the log and replaces one that does not", async () => {
    const f = seed();
    const c = cmd(f, "BAT-1");
    expect((await explain(c, model("BAT-1 has not confirmed CMD-1 yet."))).source).toBe("test model");
    const wrong = await explain(c, model("BAT-1 is now discharging."));
    expect(wrong.checked).toContain("not confirmed");
    expect((await explain(c, model("BAT-1 will reply within 45 minutes."))).checked).toContain("45");
    expect((await explain(c, model("Unit: BAT-1\nStatus: waiting"))).checked).toContain("repeated the log");
    expect((await explain(c, null)).source).toContain("template");
  });

  it("drops any note that states an effect for an unconfirmed command", async () => {
    const f = seed();
    const c = cmd(f, "FW-1", "discharge", 150);
    for (const text of [
      "FW-1 is currently running at 150 kW.",
      "FW-1 now delivers 150 kW.",
      "FW-1 has started discharging.",
      "FW-1 was asked to discharge at 150 kW and is doing so.",
      "FW-1 has not replied yet. Output stands at 150 kW.",
    ]) {
      const note = await explain(c, model(text));
      expect(note.source, text).toContain("template");
      expect(note.checked, text).toContain("not confirmed");
    }
    const ok = "FW-1 was asked to discharge at 150 kW (CMD-1). The unit has not replied yet.";
    expect((await explain(c, model(ok))).source).toBe("test model");
  });
});
