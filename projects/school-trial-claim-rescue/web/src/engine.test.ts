import { expect, test } from "vitest";
import { attrition, CAUTIOUS, OPTIMISTIC } from "./attrition";
import { DEFAULTS, evaluate, NO_REPAIR, type Student } from "./engine";
import { icc, mdes, power, standardError, tCdf, tQuantile } from "./stats";

// A standard normal quantile and density, only to check the boundary table against the bias model behind it.
const pdf = (z: number) => Math.exp((-z * z) / 2) / Math.sqrt(2 * Math.PI);
function normInv(p: number) {
  let lo = -8, hi = 8;
  for (let i = 0; i < 80; i++) { const m = (lo + hi) / 2; if (tCdf(m, 1e7) < p) lo = m; else hi = m; }
  return (lo + hi) / 2;
}
const bias = (o: number, d: number, at: number, ac: number) => {
  const f = (p: number) => pdf(normInv(p)) / (1 - p);
  return at * f((o + d / 2) / 100) - ac * f((o - d / 2) / 100);
};

test("t distribution agrees with printed tables", () => {
  expect(tQuantile(0.975, 20)).toBeCloseTo(2.086, 3);
  expect(tQuantile(0.8, 20)).toBeCloseTo(0.86, 3);
  expect(tQuantile(0.975, 38)).toBeCloseTo(2.0244, 3);
  expect(tCdf(0, 7)).toBeCloseTo(0.5, 9);
});

test("each row of the boundary tables implies the same bias in the published attrition model", () => {
  for (let o = 4; o < CAUTIOUS.length; o++) expect(Math.abs(bias(o, CAUTIOUS[o], 0.45, 0.39) - 0.055)).toBeLessThan(0.002);
  for (let o = 6; o < OPTIMISTIC.length; o++) expect(Math.abs(bias(o, OPTIMISTIC[o], 0.27, 0.22) - 0.055)).toBeLessThan(0.002);
});

test("attrition by hand: 4, 3 and 2 of 22 tool schools lost against 1 of 22", () => {
  const four = attrition(22, 4, 22, 1, "optimistic");
  expect(four.overall).toBeCloseTo(11.36, 2);
  expect(four.differential).toBeCloseTo(13.64, 2);
  expect(four.low).toBe(false);
  expect(attrition(22, 3, 22, 1, "optimistic").low).toBe(true);
  expect(attrition(22, 3, 22, 1, "cautious").low).toBe(false);
  expect(attrition(22, 2, 22, 1, "cautious").low).toBe(true);
});

test("past the end of a table nothing is low", () => {
  expect(attrition(100, 70, 100, 70, "optimistic").low).toBe(false);
  expect(attrition(100, 60, 100, 60, "cautious").low).toBe(false);
});

test("standard error by hand: 4 schools a side, 50 students, ICC 0.2, no covariates", () => {
  // (2/4) x (0.2 + 0.8/50) = 0.108
  const s = Array.from({ length: 8 }, (_, i) => ({ block: "a", tool: i < 4, n: 50 }));
  expect(standardError(s, 0.2, 0, 0).se).toBeCloseTo(Math.sqrt(0.108), 9);
  expect(standardError(s, 0.2, 0, 0).df).toBe(5); // 8 schools - 1 district - arm - pretest
});

test("a district left with one side only adds nothing", () => {
  const s = Array.from({ length: 8 }, (_, i) => ({ block: "a", tool: i < 4, n: 50 }));
  const more = [...s, { block: "b", tool: true, n: 50 }, { block: "b", tool: true, n: 50 }];
  expect(standardError(more, 0.2, 0, 0)).toEqual(standardError(s, 0.2, 0, 0));
});

test("detectable effect and power agree: power at the detectable effect is 80%", () => {
  // (2/22) x (0.12 x 0.4 + 0.88 x 0.5/50) = 0.0051636; x (2.0244 + 0.8512)
  expect(mdes(Math.sqrt(0.0051636), 38)).toBeCloseTo(0.2066, 3);
  expect(power(mdes(0.07, 38)!, 0.07, 38)).toBeCloseTo(0.8, 6);
});

test("ICC by hand: schools {1,3} and {5,7} in one district give 7/9", () => {
  expect(icc([{ block: "a", scores: [1, 3] }, { block: "a", scores: [5, 7] }])).toBeCloseTo(7 / 9, 9);
});

/** Ten schools a side in two districts, 20 students each, all alike. */
function trial(change: (s: Student, school: number, i: number) => void = () => {}): Student[] {
  const out: Student[] = [];
  for (let j = 0; j < 20; j++)
    for (let i = 0; i < 20; i++) {
      const tool = j % 2 === 0;
      const s: Student = {
        student: `${j}-${i}`, school: `S${String(j).padStart(2, "0")}`, district: j < 10 ? "East" : "West", tool,
        schoolStatus: "in", enrolled: true, learner: i < 4, pretest: (i % 2 ? 1 : -1) + (j % 4 < 2 ? 0.3 : -0.3),
        minutesNamed: tool ? 360 : 0, minutesUpdated: tool ? 200 : 0, chatbot: false,
      };
      change(s, j, i);
      out.push(s);
    }
  return out;
}
const claim = (r: ReturnType<typeof evaluate>, id: string) => r.claims.find((c) => c.id === id)!;

test("use, chatbots and the expected effect by hand", () => {
  // Half the tool students meet the bar, a quarter of comparison students use a chatbot worth half the tool:
  // contrast 0.5 - 0.25 x 0.5 = 0.375, so a planned 0.20 at 0.75 becomes 0.10.
  const rows = trial((s, _, i) => {
    if (s.tool && i >= 10) s.minutesNamed = s.minutesUpdated = 0;
    if (!s.tool && i < 5) s.chatbot = true;
  });
  const r = evaluate(rows, { ...DEFAULTS, plannedEffect: 0.2, plannedContrast: 0.75, chatbotStrength: 0.5 }, NO_REPAIR);
  expect(r.use).toBeCloseTo(0.5, 9);
  expect(r.chatbotShare).toBeCloseTo(0.25, 9);
  expect(r.contrast).toBeCloseTo(0.375, 9);
  expect(r.expectedEffect).toBeCloseTo(0.1, 9);
});

test("version share by hand: 40 then 40 minutes a week, update after week 9, now 14, test 32", () => {
  // Named version 9 x 40 = 360, updated 5 x 40 = 200, 18 weeks x 40 = 720 to come.
  expect(evaluate(trial(), DEFAULTS, NO_REPAIR).namedShare).toBeCloseTo(360 / 1280, 9);
  expect(evaluate(trial(), DEFAULTS, { ...NO_REPAIR, version: "hold" }).namedShare).toBeCloseTo(1080 / 1280, 9);
});

test("leaving schools out caps the rating even when the attrition count looks fine", () => {
  const rows = trial((s, j) => {
    if (j === 0 || j === 2) s.schoolStatus = "left";
    if (j === 1 || j === 3) s.chatbot = true;
  });
  const now = evaluate(rows, DEFAULTS, NO_REPAIR);
  const dropped = evaluate(rows, DEFAULTS, { ...NO_REPAIR, chatbotSchools: "drop" });
  expect(now.schools.differential).toBeCloseTo(20, 9);
  expect(now.rating).toBe("limited");
  expect(dropped.schools.differential).toBeCloseTo(0, 9);
  expect(dropped.schools.low).toBe(true);
  expect(dropped.assignmentBroken).toBe(true);
  expect(dropped.rating).toBe("limited");
});

test("a wide gap in fall scores after losing schools costs the whole rating and with it every claim", () => {
  const rows = trial((s, j) => {
    if (s.tool) s.pretest += 0.5;
    if (j === 0 || j === 2) s.schoolStatus = "left";
  });
  const r = evaluate(rows, DEFAULTS, NO_REPAIR);
  expect(Math.abs(r.baselineGap)).toBeGreaterThan(0.25);
  expect(r.rating).toBe("fails");
  expect(r.claims.map((c) => c.status)).toEqual(["lost", "lost", "lost", "lost"]);
});

test("the same gap does not matter while few schools are lost", () => {
  const r = evaluate(trial((s) => { if (s.tool) s.pretest += 0.5; }), DEFAULTS, NO_REPAIR);
  expect(r.rating).toBe("full");
});

test("a clean strong trial keeps its main claim, and the update alone costs the version claim", () => {
  const r = evaluate(trial(), { ...DEFAULTS, plannedEffect: 0.6 }, NO_REPAIR);
  expect(claim(r, "main").status).toBe("stands");
  expect(claim(r, "version").status).toBe("lost");
  expect(claim(r, "contrast").status).toBe("stands");
});

test("winning a school back restores the rating and its non-users lower the expected effect", () => {
  const rows = trial((s, j) => {
    if (j === 0 || j === 2) { s.schoolStatus = "left"; s.minutesNamed = 100; s.minutesUpdated = 0; }
  });
  const now = evaluate(rows, DEFAULTS, NO_REPAIR);
  const back = evaluate(rows, DEFAULTS, { ...NO_REPAIR, winBackTool: 2 });
  expect(back.rating).toBe("full");
  expect(back.expectedEffect).toBeLessThan(now.expectedEffect);
  expect(back.cost).toBe(2 * DEFAULTS.costWinBack);
});

test("a school whose data agreement ended cannot be won back", () => {
  const rows = trial((s, j) => { if (j === 0) s.schoolStatus = "gone"; });
  const r = evaluate(rows, DEFAULTS, { ...NO_REPAIR, winBackTool: 5 });
  expect(r.schools.lostTool).toBe(1);
  expect(r.cost).toBe(0);
});

test("leaving out every comparison school leaves no trial, in words and not in odd numbers", () => {
  const r = evaluate(trial((s) => { if (!s.tool) s.chatbot = true; }), DEFAULTS, { ...NO_REPAIR, chatbotSchools: "drop" });
  expect(r.rating).toBe("fails");
  expect(r.power).toBe(0);
  for (const c of r.claims) expect(c.why + c.say).not.toMatch(/NaN|Infinity/);
});

test("equal fall scores give a gap of zero", () => {
  expect(evaluate(trial((s) => { s.pretest = 50; }), DEFAULTS, NO_REPAIR).baselineGap).toBe(0);
});
