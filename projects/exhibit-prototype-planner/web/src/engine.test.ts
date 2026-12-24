import { describe, expect, it } from "vitest";
import { parseDay } from "./calendar";
import { type Call, CALLS, type Part, type Person, type Project } from "./types";
import { lastDays, solve } from "./engine";

// January 2027 starts on a Friday, so Monday 4 January is the first Monday and 1 February is a Monday.
const d = (day: string) => parseDay(`2027-${day}`)!;

const install: Part = { name: "Install", exhibit: "Site", needs: ["Eye"], drawn: { label: "Fit", lead: 0, work: 5, cost: 0 } };
const eye = (over: Partial<Part> = {}, unknown = {}): Part => ({
  name: "Eye",
  exhibit: "Wall",
  needs: [],
  drawn: { label: "Camera", lead: 0, work: 10, cost: 10_000 },
  unknown: {
    question: "Does it see?",
    odds: 60,
    fallback: { label: "Buttons", lead: 7, work: 2, cost: 6_000 },
    ideaValue: 20_000,
    skill: "vision",
    testDays: 3,
    testLead: 0,
    testCost: 500,
    pass: { atMost: true, limit: 90, unit: "ms", share: 95, runsPerDay: 20 },
    ...unknown,
  },
  ...over,
});
const dev = (over: Partial<Person> = {}): Person => ({
  name: "Dev", skills: ["vision"], rate: 500, from: d("01-04"), until: d("12-31"), onProject: true, ...over,
});
const project = (over: Partial<Project> = {}): Project => ({
  name: "P", today: d("01-04"), opening: d("02-01"), slipPerDay: 5_000, budget: 0, holidays: [], parts: [eye(), install], people: [dev()], ...over,
});

describe("last days, counted back from the opening", () => {
  it("counts hands-on time in working days and lead time in calendar days", () => {
    // Install 25-29 Jan. Camera 11-22 Jan. Buttons made 21-22 Jan, so ordered 14 Jan.
    const last = lastDays(project()).get("Eye")!;
    expect([last.drawn, last.fallback, last.bothOpen]).toEqual([d("01-11"), d("01-14"), d("01-11")]);
  });
  it("moves earlier for a holiday", () => {
    const last = lastDays(project({ holidays: [d("01-18")] })).get("Eye")!;
    expect([last.drawn, last.fallback]).toEqual([d("01-08"), d("01-14")]);
  });
  it("lets a Saturday opening use the Friday before", () => {
    const only = { ...install, needs: [] };
    expect(lastDays(project({ opening: d("01-30"), parts: [only] })).get("Install")!.drawn).toBe(d("01-25"));
  });
  it("uses the longer route of a later part that is still undecided", () => {
    const rig = eye({ name: "Rig", needs: ["Eye"] });
    // Rig as drawn starts 11 Jan at the latest, so the camera's ten days are 28 Dec to 8 Jan.
    const parts = [eye(), rig, { ...install, needs: ["Rig"] }];
    expect(lastDays(project({ today: d("01-04") - 40, parts })).get("Eye")!.drawn).toBe(d("01-11") - 14);
  });
});

describe("price of each call", () => {
  it("matches the four sums worked out by hand", () => {
    const price = solve(project()).options.get("Eye")!;
    // Test: 3 days x 500 + 500 + 0.6 x 10,000 + 0.4 x (6,000 + 20,000)
    expect(price.test.total).toBeCloseTo(18_400);
    // Build: 10,000 + 0.4 x (6,000 + 20,000 + 2 days late x 5,000)
    expect(price.build.total).toBeCloseTo(24_400);
    expect(price.both.total).toBeCloseTo(24_000);
    expect(price.fallback.total).toBeCloseTo(26_000);
  });
  it("books the test and leaves the opening safe", () => {
    const plan = solve(project());
    expect(plan.calls.get("Eye")).toBe("test");
    expect(plan.tests).toEqual([{ part: "Eye", person: "Dev", start: d("01-04"), end: d("01-07") }]);
    expect(plan.onTime).toBeCloseTo(1);
  });
  it("finds the failure only when the finished part is tried, and opens late", () => {
    // Camera done 15 Jan, buttons ordered 18, held 25, made 25-26, install 27 Jan - 2 Feb: two days late.
    const plan = solve(project({ parts: [eye({ lock: "build" }), install] }));
    expect(plan.onTime).toBeCloseTo(0.6);
    expect(plan.worstSlip).toBe(2);
    expect(plan.worstCash).toBeCloseTo(26_000);
  });
  it("prefers building as drawn over carrying both once a late day is cheap", () => {
    const nobody = { people: [] };
    expect(solve(project(nobody)).calls.get("Eye")).toBe("both");
    expect(solve(project({ ...nobody, slipPerDay: 4_000 })).calls.get("Eye")).toBe("build");
  });
});

describe("a test only counts if the answer comes in time", () => {
  it("fits five working days before 11 January, not six", () => {
    expect(solve(project({ parts: [eye({}, { testDays: 5 }), install] })).calls.get("Eye")).toBe("test");
    const late = solve(project({ parts: [eye({}, { testDays: 6 }), install] }));
    expect(late.calls.get("Eye")).toBe("both");
    expect(late.options.get("Eye")!.test).toMatchObject({ total: Infinity, blocked: "late", earliest: d("01-12") });
  });
  it("waits for test parts and for the person", () => {
    expect(solve(project({ parts: [eye({}, { testLead: 3, testDays: 2 }), install] })).tests[0].start).toBe(d("01-07"));
    expect(solve(project({ people: [dev({ from: d("01-07") })] })).options.get("Eye")!.test.blocked).toBe("late");
    expect(solve(project({ people: [dev({ until: d("01-05") })] })).options.get("Eye")!.test.blocked).toBe("late");
  });
  it("says when nobody on the project has the skill", () => {
    expect(solve(project({ people: [dev({ skills: ["sound"] })] })).options.get("Eye")!.test.blocked).toBe("skill");
    expect(solve(project({ people: [dev({ onProject: false })] })).options.get("Eye")!.test.blocked).toBe("skill");
  });
  it("gives one person's days to the question worth most", () => {
    const ear = eye({ name: "Ear" }, { ideaValue: 40_000 });
    const plan = solve(project({ parts: [eye(), ear, { ...install, needs: ["Eye", "Ear"] }] }));
    expect(plan.calls.get("Ear")).toBe("test");
    expect(plan.calls.get("Eye")).toBe("both");
    expect(plan.options.get("Eye")!.test.calls.get("Ear")).toBe("both");
  });
  it("puts the tighter date first when both fit", () => {
    const ear = eye({ name: "Ear", drawn: { label: "Mic", lead: 0, work: 8, cost: 10_000 } }, { testDays: 2 });
    const plan = solve(project({ parts: [ear, eye(), { ...install, needs: ["Eye", "Ear"] }] }));
    expect(plan.tests.map((t) => t.part)).toEqual(["Eye", "Ear"]);
  });
});

describe("after a result, and against the reader's own call", () => {
  it("follows a failed test into the fallback and still opens on time", () => {
    const parts = [eye({ settled: "fails", notBefore: d("01-07"), spent: 2_000 }), install];
    const plan = solve(project({ parts }));
    expect(plan.calls.size).toBe(0);
    expect(plan.onTime).toBe(1);
    expect(plan.cash).toBeCloseTo(8_000);
    expect(plan.lostIdeas).toBeCloseTo(20_000);
  });
  it("keeps a lock and shows what it costs, and drops one that cannot be done", () => {
    const locked = solve(project({ parts: [eye({ lock: "fallback" }), install] }));
    expect(locked.calls.get("Eye")).toBe("fallback");
    expect(locked.options.get("Eye")!.test.total).toBeCloseTo(18_400);
    const broken = solve(project({ parts: [eye({ lock: "test" }), install], people: [] }));
    expect(broken.brokenLocks).toEqual(["Eye"]);
    expect(broken.calls.get("Eye")).toBe("both");
  });
  it("reports a project that is late whatever is chosen", () => {
    const plan = solve(project({ today: d("01-25"), people: [] }));
    expect(plan.onTime).toBe(0);
    expect(plan.worstSlip).toBeGreaterThan(0);
  });
});

describe("the solver against a plain search of every order", () => {
  it("never misses a cheaper plan on 40 random projects", () => {
    let seed = 7;
    const rnd = (lo: number, hi: number) => {
      seed = (seed * 48271) % 2147483647;
      return lo + (seed % (hi - lo + 1));
    };
    for (let round = 0; round < 40; round++) {
      const parts = Array.from({ length: 4 }, (_, i) =>
        eye(
          { name: `U${i}`, drawn: { label: "a", lead: 0, work: rnd(2, 11), cost: rnd(1, 20) * 1000 } },
          { odds: rnd(10, 95), ideaValue: rnd(0, 40) * 1000, testDays: rnd(1, 4), testLead: rnd(0, 3), skill: rnd(0, 1) ? "vision" : "sound" },
        ),
      );
      const people = [dev({ rate: rnd(3, 9) * 100 }), dev({ name: "Two", skills: ["vision", "sound"], rate: rnd(3, 9) * 100 })];
      const p = project({ parts: [...parts, { ...install, needs: parts.map((x) => x.name) }], people });
      expect(solve(p).total).toBeCloseTo(bruteForce(p), 4);
    }
  });
});

it("answers quickly at the largest size the page accepts", () => {
  const open = Array.from({ length: 8 }, (_, i) => eye({ name: `U${i}`, needs: i % 2 ? [`U${i - 1}`] : [] }, { odds: 50 + i * 5, ideaValue: 9_000 * i }));
  const known = Array.from({ length: 32 }, (_, i) => ({ ...install, name: `K${i}`, needs: i ? [`K${i - 1}`] : open.map((x) => x.name) }));
  const people = Array.from({ length: 8 }, (_, i) => dev({ name: `D${i}`, onProject: i < 3 }));
  const t = performance.now();
  const plan = solve(project({ opening: d("12-20"), parts: [...open, ...known], people }));
  console.info(`largest project: ${Math.round(performance.now() - t)} ms`);
  expect(plan.total).toBeLessThan(plan.untested.total);
}, 20_000);

/** Every set of calls, every person for every test, every order, day by day. */
function bruteForce(p: Project): number {
  const names = p.parts.filter((x) => x.unknown).map((x) => x.name);
  const last = lastDays(p);
  const workday = (x: number) => ![0, 6].includes(new Date(x * 86_400_000).getUTCDay());
  const testCost = (left: string[], free: number[]): number => {
    if (!left.length) return 0;
    let best = Infinity;
    for (const name of left) {
      const u = p.parts.find((x) => x.name === name)!.unknown!;
      p.people.forEach((who, i) => {
        if (!who.skills.includes(u.skill)) return;
        let day = Math.max(free[i], p.today + u.testLead);
        for (let done = 0; done < u.testDays; day++) if (workday(day)) done++;
        if (day > last.get(name)!.bothOpen) return;
        const next = free.slice();
        next[i] = day;
        best = Math.min(best, u.testDays * who.rate + u.testCost + testCost(left.filter((n) => n !== name), next));
      });
    }
    return best;
  };
  let best = Infinity;
  for (let code = 0; code < 4 ** names.length; code++) {
    const calls = names.map((_, i) => CALLS[Math.floor(code / 4 ** i) % 4]) as Call[];
    let total = testCost(names.filter((_, i) => calls[i] === "test"), p.people.map((x) => x.from));
    if (total === Infinity) continue;
    names.forEach((name, i) => {
      const part = p.parts.find((x) => x.name === name)!;
      const u = part.unknown!;
      const bad = 1 - u.odds / 100;
      const lose = u.fallback.cost + u.ideaValue;
      if (calls[i] === "test") total += (1 - bad) * part.drawn.cost + bad * lose;
      if (calls[i] === "build") total += part.drawn.cost + bad * lose;
      if (calls[i] === "both") total += part.drawn.cost + u.fallback.cost + bad * u.ideaValue;
      if (calls[i] === "fallback") total += lose;
    });
    const blind = names.filter((_, i) => calls[i] === "build");
    for (let f = 0; f < 2 ** blind.length; f++) {
      let chance = 1;
      let ready = 0;
      const span = (start: number, lead: number, work: number) => {
        while (!workday(start)) start++;
        let day = start + lead;
        for (let done = 0; done < work; day++) if (workday(day)) done++;
        return day;
      };
      names.forEach((name, i) => {
        const part = p.parts.find((x) => x.name === name)!;
        const u = part.unknown!;
        let end = 0;
        if (calls[i] === "build") {
          const failed = (f >> blind.indexOf(name)) & 1;
          chance *= failed ? 1 - u.odds / 100 : u.odds / 100;
          end = span(p.today, part.drawn.lead, part.drawn.work);
          if (failed) end = span(end, u.fallback.lead, u.fallback.work);
        } else if (calls[i] === "both") {
          end = Math.max(span(p.today, part.drawn.lead, part.drawn.work), span(p.today, u.fallback.lead, u.fallback.work));
        } else if (calls[i] === "fallback") end = span(p.today, u.fallback.lead, u.fallback.work);
        ready = Math.max(ready, end);
      });
      total += chance * Math.max(0, span(ready, 0, 5) - p.opening) * p.slipPerDay;
    }
    best = Math.min(best, total);
  }
  return best;
}
