import { describe, expect, it } from "vitest";
import { acceptedLoss, planMove, rehearse, withAppUpdate } from "../src/core/bridge.ts";
import { correctFeed, withFeed } from "../src/core/feed.ts";
import { judge } from "../src/core/judge.ts";
import { winSteps } from "../src/core/runbook.ts";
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
    // Giving up all 100 is not better than a bridge that comes too late for some.
    expect(plan.pick).toBeNull();
    expect(plan.because).toMatch(/raise the limit to 100/i);
    // A limit of 0 is met once less than half a copy is left, as the table shows it.
    const none = planMove(locked, "1.9.0", { ...inputs, secondAddress: false, maxLeft: 0 });
    expect(none.routes.find((r) => r.id === "wait")).toMatchObject({ possible: true, left: 0 });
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
    expect(r.reason).toMatch(/^412 copies on 1\.8\.4 reach 1\.8\.5 and stop there/);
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

describe("the loaded bridge and the answers above it must agree", () => {
  const builds = async () => ({ bridge: (await sample("bridge")).win!, release: (await sample("rebuilt")).win! });
  const run = async (over: Partial<typeof inputs>) => {
    const { bridge, release } = await builds();
    return rehearse(bridge, release, installed, DAY, OLD, 40, { ...inputs, ...over });
  };

  it("fails when the bridge needs a second address and there is none", async () => {
    expect((await run({})).go).toBe(true);
    const r = await run({ secondAddress: false });
    expect(r.go).toBe(false);
    expect(r.problem).toMatch(/second address/);
  });

  it("a bridge signed in time stays possible after the certificate ends", async () => {
    const { bridge } = await builds();
    const late = { ...inputs, day: "2026-05-01" };
    expect(planMove(locked, "1.9.0", late).pick).toBe("now");
    expect(planMove(locked, "1.9.0", late, bridge).pick).toBe("address");
  });

  it("does not accept a signature from after the day the certificate ended", async () => {
    const { bridge } = await builds();
    const ended = { ...inputs, oldCertUntil: "2026-03-15" };
    expect(planMove(locked, "1.9.0", ended, bridge).pick).toBe("now");
    expect((await run(ended)).problem).toMatch(/2026-03-16.*2026-03-15/);
  });

  it("stops a bridge whose installer reports another version than its feed", async () => {
    const { bridge, release } = await builds();
    const wrong = withFeed(bridge, bridge.feedText!.replace("version: 1.8.5", "version: 1.8.6"));
    const r = rehearse(wrong, release, installed, DAY, OLD, 40, inputs);
    expect(r.go).toBe(false);
    expect(r.problem).toMatch(/reports 1\.8\.5/);
  });

  it("is not stopped by copies that already run the release", async () => {
    const { bridge, release } = await builds();
    const done = group({ version: "1.9.0", trusts: ["Cuebird Inc"], users: 3 });
    expect(rehearse(bridge, release, [...installed, done], DAY, OLD, 40, inputs).go).toBe(true);
    const between = group({ version: "1.8.7", trusts: ["Cuebird Inc"] });
    expect(rehearse(bridge, release, [...installed, between], DAY, OLD, 40, inputs).go).toBe(false);
  });
});

describe("the steps follow the advice", () => {
  const state = async (over: Partial<typeof inputs>, corrected = true) => {
    const read = (await sample("signed-by-hand")).win!;
    const win = corrected ? withFeed(read, correctFeed(read).text) : read;
    const j = judge(win, installed, DAY);
    const plan = planMove(locked, "1.9.0", { ...inputs, ...over });
    return { win, j, plan, steps: winSteps(win, j, null, plan) };
  };

  it("publishes without the locked-out copies when that is the advice", async () => {
    const { j, plan, steps } = await state({ oldCertUntil: "2026-03-15" });
    expect(acceptedLoss(j, plan)).toBe(508);
    expect(steps.title).toMatch(/publish without 508/);
    expect(steps.steps[0]).toMatch(/1\.8\.4.*1\.7\.2/);
  });

  it("still holds while the feed is wrong, or while a bridge is the better way", async () => {
    const wrongFeed = await state({ oldCertUntil: "2026-03-15" }, false);
    expect(acceptedLoss(wrongFeed.j, wrongFeed.plan)).toBe(0);
    expect(wrongFeed.steps.title).toMatch(/do not publish/);
    const bridgeFirst = await state({});
    expect(bridgeFirst.steps.title).toMatch(/do not publish/);
    expect(bridgeFirst.steps.steps.at(-1)).toMatch(/bridge 1\.8\.5/);
  });

  it("a good bridge does not hide another fault in the release", async () => {
    const bridge = (await sample("bridge")).win!;
    const release = (await sample("rebuilt")).win!;
    const text = release.appUpdateText!.replace("- Cuebird Inc", "- Somebody Else");
    const broken = withAppUpdate(release, text);
    const rehearsal = rehearse(bridge, broken, installed, DAY, OLD, 40, inputs);
    const steps = winSteps(broken, judge(broken, installed, DAY), { build: bridge, rehearsal, oldAddress: OLD }, planMove(locked, "1.9.0", inputs));
    expect(steps.title).toMatch(/do not publish/);
    expect(steps.steps.join()).toMatch(/refuse its own successor/);
    expect(steps.steps.join()).not.toMatch(/refuse this signer/);
  });
});
