import { describe, expect, it } from "vitest";
import { fridaysUntilBelow, readApps, readFeatures } from "./tables";
import { brief, check, decide, faulty, type Input } from "./plan";
import { SAMPLE } from "./sample";

const run = (change: Partial<Input> = {}) => decide({ ...SAMPLE, ...change });

describe("the sample release, worked out by hand", () => {
  const d = run();
  it("shipping it all fails old apps on Friday", () => {
    // Live game: half of the sessions of 5.2, 4.8, 5.2, 4.9, tv 3.1, tv 2.6 and web ask for the removed address.
    const watch = (48000 + 4608 + 35000 + 4913 + 19000 + 7888 + 55000) * 0.5;
    const scan = 2200;
    // Ticket choice: a fifth of phone and web sessions cannot read the new price.
    const pick = (48000 + 4608 + 35000 + 4913 + 55000) * 0.2;
    // each version is rounded to whole people
    expect(Math.abs(d.all.cost - (watch * 7 + pick * 14 + scan * 2))).toBeLessThan(50);
    expect(d.all.failing.map((f) => f.operation)).toEqual(expect.arrayContaining(["Watch", "Scan", "TicketPicker", "TvSchedule"]));
  });
  it("counts what query validation lets through", () => {
    // price, a missing opponent and the new status pass the validator
    expect(d.slipped.sort()).toEqual(["Event.awayTeam", "EventStatus.DELAYED", "TicketTier.price"]);
  });
  it("spends 24 hours where they are worth most", () => {
    // 10 + 8 + 6 = 24 h keeps 32,000 a week. Weather delays (5 h) and gate numbers (4 h) do not fit beside them.
    expect(Object.fromEntries(d.features.map((f) => [f.name, f.action]))).toEqual({
      "Season passes": "bridge", "Multi-camera streams": "bridge", "Tournaments without an opponent": "bridge",
      "Weather delays": "hold", "Gate numbers in scan reports": "hold", "Schema cleanup": "hold",
    });
    expect(d.hoursUsed).toBe(24);
    expect(d.mixed.heldPerWeek).toBe(7000);
  });
  it("proves the bridge: no installed app breaks on the schema it writes", () => {
    expect(d.mixed.failing).toEqual([]);
    expect(d.bridge).toMatch(/playbackUrl: String! @deprecated/);
    expect(d.bridge).toMatch(/priceV2: Decimal!/);
    expect(d.bridge).not.toMatch(/DELAYED/);
  });
  it("with fewer hours the plan changes", () => {
    // 14 h: passes and gate numbers, 21,000
    expect(run({ hours: 14 }).features.filter((f) => f.action === "bridge").map((f) => f.name)).toEqual(["Season passes", "Gate numbers in scan reports"]);
    expect(run({ hours: 0 }).mixed.heldPerWeek).toBe(39000);
    // too few hours is another reason than hours better spent
    expect(run({ hours: 0 }).features[0]!.reason).toBe("A bridge takes 10 h. You have 0 h.");
    expect(run().features[3]!.reason).toMatch(/worth more elsewhere/);
  });
  it("a feature whose break only hits apps you force to update needs no bridge", () => {
    const all = ["fan-ios 5.2", "fan-ios 4.8", "fan-android 5.2", "fan-android 4.9", "web 118"];
    const f = run({ forced: all }).features.find((x) => x.name === "Season passes")!;
    expect(f.action).toBe("ship");
    expect(run({ forced: all }).mustUpdate).toBe(48000 + 4608 + 35000 + 4913 + 55000);
  });
  it("ignores a forced update where the app cannot be forced", () => {
    expect(run({ forced: ["fan-tv 2.6"] }).mustUpdate).toBe(0);
  });
  it("tells the unreleased app what to ask for", () => {
    // 5.3 is built but not in the stores. It was written for the new price and would get the old one.
    expect(d.newApps).toEqual([{ app: "fan-ios 5.3", operation: "TicketPicker", at: "TicketTier.price", ask: "priceV2" }]);
    // with multi-camera streams held back, its new screen has nothing to ask for
    expect(run({ choices: { "Multi-camera streams": "hold" } }).newApps).toContainEqual({ app: "fan-ios 5.3", operation: "WatchCameras", at: "Stream.cameras", ask: null });
  });
  it("your own choice is kept and its price is shown", () => {
    const p = run({ choices: { "Weather delays": "ship" } });
    expect(p.features.find((f) => f.name === "Weather delays")!.action).toBe("ship");
    expect(p.mixed.failing.length).toBeGreaterThan(0);
  });
});

describe("what a coding agent hands back", () => {
  const d = run();
  it("passes when it is the bridge", () => {
    expect(check(SAMPLE, d.bridge)).toMatchObject({ failing: [], missing: [] });
  });
  it("is not done when it is safe but leaves the work out", () => {
    // the schema of today breaks nobody and brings nothing
    const c = check(SAMPLE, SAMPLE.current);
    expect(c.failing).toEqual([]);
    expect(c.missing).toEqual(expect.arrayContaining(["TicketTier.priceV2 is not there", "Query.passes is not there", "Stream.cameras is not there"]));
    expect(check(SAMPLE, d.bridge.replace("priceV2: Decimal!", "priceV2: Decimal")).missing).toEqual(["TicketTier.priceV2 is Decimal, asked for Decimal!"]);
  });
  it("is refused with the faults named: a removed field and one that can now be missing", () => {
    const c = check(SAMPLE, faulty(d.bridge)!);
    expect([...new Set(c.failing.flatMap((f) => f.breaks.map((b) => `${b.kind} ${b.at}`)))].sort()).toEqual(["may Stream.playbackUrl", "refused Event.venueName"]);
    expect(() => check(SAMPLE, "type Query {")).toThrow(/Returned schema, line 1/);
  });
  it("gets a task that names each held and bridged change", () => {
    const text = brief(SAMPLE, d);
    for (const x of ["priceV2", "awayTeamV2", "Weather delays: leave", "`Watch` from", "fan-tv 2.6"]) expect(text).toContain(x);
  });
});

describe("the faulty example", () => {
  it("is there and is caught whatever the reader set before", () => {
    for (const change of [{ forced: ["fan-ios 4.8", "fan-android 4.9"] }, { hours: 0 }, { hours: 14 }] as Partial<Input>[]) {
      const text = faulty(run(change).bridge);
      expect(text).not.toBeNull();
      const kinds = new Set(check({ ...SAMPLE, ...change }, text!).failing.flatMap((f) => f.breaks.map((b) => b.kind)));
      expect([...kinds].sort()).toEqual(["may", "refused"]);
    }
  });
});

describe("what the page cannot judge", () => {
  it("names an installed app without a query, instead of calling it safe", () => {
    const d = run({ apps: SAMPLE.apps + "kiosk,1.0,10,10,10,10,no\n" });
    expect(d.blind).toEqual(["kiosk 1.0"]);
    expect(d.warnings.join()).toMatch(/kiosk 1.0/);
    expect(check({ ...SAMPLE, apps: SAMPLE.apps + "kiosk,1.0,10,10,10,10,no\n" }, d.bridge).blind).toEqual(["kiosk 1.0"]);
    expect(run().blind).toEqual([]);
  });
  it("names the apps whose query does not work today", () => {
    expect(run({ operations: SAMPLE.operations.replace("admitted reason", "admitted colour") }).blind).toEqual(["gate-scan 1.9"]);
  });
  it("names a change that is in neither schema", () => {
    expect(run({ features: SAMPLE.features.replace("Event.awayTeam", "Event.awayTeem") }).warnings.join()).toMatch(/Event.awayTeem/);
    expect(run().warnings).toEqual([]);
  });
});

describe("each mix of choices", () => {
  it("gives a valid schema, and none breaks an app unless a breaking change is shipped", () => {
    const names = run().features.map((f) => f.name);
    for (let n = 0; n < 2 ** names.length; n++) {
      const choices = Object.fromEntries(names.map((x, i) => [x, n & (1 << i) ? "bridge" : "hold"])) as Input["choices"];
      expect(run({ choices }).mixed.failing).toEqual([]);
    }
  });
});

describe("a bridge for a value that can now be missing", () => {
  it("tells the server to fill the old field", () => {
    expect(run().notes["Event.awayTeam"]).toMatch(/awayTeamV2.*stand-in/);
    expect(brief(SAMPLE, run())).toMatch(/stand-in/);
    expect(run().notes["TicketTier.price"]).not.toMatch(/stand-in/);
  });
});

describe("other shapes of change", () => {
  it("bridges a new enum value with a second field", () => {
    const e = run({ choices: { "Weather delays": "bridge" } });
    expect(e.bridge).toMatch(/statusV2: EventStatusV2!/);
    expect(e.mixed.failing).toEqual([]);
    // 24 - 5 leaves 19 h: passes and cameras take 18
    expect([e.hoursUsed, e.over]).toEqual([23, false]);
    expect(run({ hours: 4, choices: { "Weather delays": "bridge" } }).over).toBe(true);
  });
  it("bridges a new required argument by making it optional", () => {
    const e = run({ choices: { "Gate numbers in scan reports": "bridge" } });
    expect(e.bridge).toMatch(/scanTicket\(code: String!, gateId: ID\)/);
    expect(e.mixed.failing).toEqual([]);
  });
  it("holds a break that no feature claims", () => {
    const e = run({ features: "feature,worth_per_week,bridge_hours,changes\nSeason passes,18000,10,TicketTier.price Query.passes SeasonPass" });
    expect(e.features.at(-1)).toMatchObject({ name: "Not in the feature list", action: "hold" });
    expect(e.mixed.failing).toEqual([]);
  });
});

describe("how long an old field has to stay", () => {
  it("follows the fall of the last four Fridays", () => {
    // 1000, 500, 250, 125 halves each week: 62.5, 31.25, 15.6 -> below 20 after three more Fridays
    expect(fridaysUntilBelow([[1000, 500, 250, 125]], 20)).toBe(3);
    expect(fridaysUntilBelow([[100, 100, 100, 100]], 20)).toBe(null);
    expect(fridaysUntilBelow([[10, 10, 10, 10]], 20)).toBe(0);
    expect(fridaysUntilBelow([[1000, 500, 250, 125], [30, 30, 30, 30]], 20)).toBe(null);
  });
});

describe("the old venue name", () => {
  const venue = (c: Partial<Input> = {}) => run(c).retire.find((r) => r.at === "Event.venueName");
  it("is needed by two shrinking versions for 19 more Fridays", () => {
    // 4,608 x 0.6 falls by a fifth a week, 4,913 x 0.6 by 15 %. After 18: 50 + 158 = 208. After 19: 40 + 134 = 174.
    expect(venue()).toMatchObject({ users: ["fan-ios 4.8", "fan-android 4.9"], fridays: 19 });
  });
  it("can go on Friday when both must update", () => {
    const d = run({ forced: ["fan-ios 4.8", "fan-android 4.9"] });
    expect(d.features.find((f) => f.name === "Schema cleanup")!.action).toBe("ship");
    expect(d.bridge).not.toMatch(/venueName/);
    expect(d.mixed.failing).toEqual([]);
    expect(d.mustUpdate).toBe(9521);
  });
});

describe("tables", () => {
  it("name the line that is wrong", () => {
    expect(() => readApps("app,version,fri_1,fri_2,fri_3,fri_4,can_force\nx,1,a,1,1,1,yes")).toThrow(/Apps, line 2/);
    expect(() => readApps("app,version\nx,1")).toThrow(/fri_1/);
    expect(() => readFeatures("feature,worth_per_week,bridge_hours,changes\nA,1,2,B.c\nA,1,2,B.d")).toThrow(/twice/);
  });
});
