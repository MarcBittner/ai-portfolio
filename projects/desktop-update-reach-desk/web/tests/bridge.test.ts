import { describe, expect, it } from "vitest";
import { planMove, rehearse, withAppUpdate } from "../src/core/bridge.ts";
import { DAY, group, installed, sample } from "./helpers.ts";

const OLD = "https://updates.cuebird.example/win";
// The 508 copies the new certificate cannot reach: 412 opened 62% a week, 96 opened 35% a week.
const locked = installed.filter((g) => g.platform === "win" && g.trusts.length);
const inputs = { day: DAY, oldCertUntil: "2026-04-30", secondAddress: true, maxLeft: 10 };

describe("choosing the way out", () => {
  it("moves to a second address when there is one: nobody is left and nobody waits", () => {
    const plan = planMove(locked, "1.9.0", inputs);
    expect(plan.pick).toBe("address");
    expect(plan.bridgeVersion).toBe("1.8.5");
    expect(plan.routes.map((r) => [r.id, r.left])).toEqual([["now", 508], ["wait", 10], ["address", 0]]);
  });

  it("with one address only, waits the shortest time that meets the limit", () => {
    // 412 * 0.38^(40/7) + 96 * 0.65^(40/7) = 1.6 + 8.2 = 9.8. At 39 days it is 10.6.
    const plan = planMove(locked, "1.9.0", { ...inputs, secondAddress: false });
    expect(plan.pick).toBe("wait");
    expect(plan.routes.find((r) => r.id === "wait")!.days).toBe(40);
    // 412 * 0.38^2 + 96 * 0.65^2 = 59.5 + 40.6 = 100.1
    const looser = planMove(locked, "1.9.0", { ...inputs, secondAddress: false, maxLeft: 101 });
    expect(looser.routes.find((r) => r.id === "wait")).toMatchObject({ days: 14, left: 100 });
  });

  it("once the old certificate cannot sign, no bridge exists", () => {
    const plan = planMove(locked, "1.9.0", { ...inputs, day: "2026-05-01" });
    expect(plan.pick).toBe("now");
    expect(plan.routes.filter((r) => r.possible).map((r) => r.id)).toEqual(["now"]);
    expect(planMove(locked, "1.9.0", { ...inputs, day: "2026-04-30" }).pick).toBe("address");
  });

  it("ships now when the loss is within the limit", () => {
    expect(planMove(locked, "1.9.0", { ...inputs, maxLeft: 508 }).pick).toBe("now");
  });

  it("does not promise a wait that never ends", () => {
    const plan = planMove([group({ weeklyOpen: 0 })], "1.9.0", { ...inputs, secondAddress: false });
    expect(plan.routes.find((r) => r.id === "wait")!.possible).toBe(false);
    expect(plan.pick).toBe("now");
  });

  it("asks for a higher release number when no version fits in between", () => {
    const plan = planMove([group({ version: "1.8.9" })], "1.8.10", inputs);
    expect(plan.bridgeVersion).toBe("1.8.10");
    expect(plan.releaseVersion).toBe("1.8.11");
  });
});

describe("rehearsing the bridge on the real files", () => {
  it("brings all 539 Windows copies to 1.9.0 in two steps", async () => {
    const r = rehearse((await sample("bridge")).win!, (await sample("rebuilt")).win!, installed, DAY, OLD, 40);
    expect(r.arrive).toBe(539);
    expect(r.go).toBe(true);
  });

  it("fails when the bridge names only the old publisher", async () => {
    const bridge = (await sample("bridge")).win!;
    const text = bridge.appUpdateText!.replace("  - Cuebird Inc\n", "");
    const r = rehearse(withAppUpdate(bridge, text), (await sample("rebuilt")).win!, installed, DAY, OLD, 40);
    expect(r.arrive).toBe(0);
    expect(r.groups[0]!.second!.kind).toBe("locked");
  });

  it("fails when the bridge was signed with the new certificate", async () => {
    const wrong = (await sample("rebuilt")).win!;
    const r = rehearse(wrong, (await sample("rebuilt")).win!, installed, DAY, OLD, 40);
    expect(r.groups[0]!.first.kind).toBe("locked");
    expect(r.go).toBe(false);
  });

  it("fails when 1.9.0 still points at the frozen address", async () => {
    const release = (await sample("rebuilt")).win!;
    const stale = withAppUpdate(release, release.appUpdateText!.replace("/win-2", "/win"));
    const r = rehearse((await sample("bridge")).win!, stale, installed, DAY, OLD, 40);
    expect(r.go).toBe(false);
    expect(r.problem).toMatch(/win-2/);
  });

  it("on one address it counts the copies that sleep through the wait", async () => {
    const same = (b: Awaited<ReturnType<typeof sample>>) =>
      withAppUpdate(b.win!, b.win!.appUpdateText!.replace("/win-2", "/win"));
    const r = rehearse(same(await sample("bridge")), same(await sample("rebuilt")), installed, DAY, OLD, 14);
    // 508 pinned copies minus the 100 not opened in 14 days, plus the 31 that check no name.
    expect(r.arrive).toBe(439);
    expect(r.go).toBe(true);
  });
});
