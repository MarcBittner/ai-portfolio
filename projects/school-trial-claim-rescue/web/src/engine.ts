import { attrition, type Attrition, type Boundary } from "./attrition";
import { icc, mdes, power, standardError, type SchoolSize } from "./stats";

export type SchoolStatus = "in" | "left" | "gone";
export interface Student {
  school: string; district: string; tool: boolean; student: string; schoolStatus: SchoolStatus; enrolled: boolean;
  learner: boolean; pretest: number; minutesNamed: number; minutesUpdated: number; chatbot: boolean;
}

export interface Settings {
  budget: number; boundary: Boundary; plannedEffect: number; plannedContrast: number; chatbotStrength: number;
  useBar: number; coachReach: number; updateWeek: number; nowWeek: number; testWeek: number;
  r2School: number; r2Student: number; r2SchoolRecords: number; r2StudentRecords: number;
  costWinBack: number; costRecords: number; costCoach: number; costHold: number; costSplit: number;
}
export const DEFAULTS: Settings = {
  budget: 60000, boundary: "cautious", plannedEffect: 0.23, plannedContrast: 0.75, chatbotStrength: 0.5,
  useBar: 30, coachReach: 0.5, updateWeek: 9, nowWeek: 14, testWeek: 32,
  r2School: 0.6, r2Student: 0.5, r2SchoolRecords: 0.8, r2StudentRecords: 0.6,
  costWinBack: 9000, costRecords: 6000, costCoach: 5000, costHold: 18000, costSplit: 30000,
};

export interface Plan {
  winBackTool: number; winBackComparison: number; lowUse: "leave" | "coach" | "drop"; chatbotSchools: "keep" | "drop";
  records: boolean; version: "run" | "hold" | "split";
}
export const NO_REPAIR: Plan = { winBackTool: 0, winBackComparison: 0, lowUse: "leave", chatbotSchools: "keep", records: false, version: "run" };

/** A tool school counts as low use, and a comparison school as a chatbot school, from these shares of its students. */
export const LOW_USE = 0.25;
export const CHATBOT_SCHOOL = 0.4;
/** A claim stands from the first power and may be kept with limits from the second. */
export const POWER_FULL = 0.8;
export const POWER_FLOOR = 0.5;
export const VERSION_FULL = 0.9;
export const VERSION_FLOOR = 0.6;
export const CHATBOT_FULL = 0.05;
export const CHATBOT_FLOOR = 0.5;
/** Gap in fall scores, in standard deviations, past which a sample that lost its random assignment is not comparable. */
export const MAX_GAP = 0.25;

export type Status = "stands" | "limits" | "lost";
export type Rating = "full" | "limited" | "fails";
export type ClaimId = "main" | "learners" | "version" | "contrast";
export interface Claim { id: ClaimId; status: Status; why: string; say: string }

interface School {
  id: string; district: string; tool: boolean; status: SchoolStatus; assigned: number; stayed: number; learners: number;
  sum: number; squares: number; users: number; chatbots: number; named: number; updated: number; scores: number[];
}

const cache = new WeakMap<Student[], Map<string, { schools: School[]; icc: number }>>();

function summarise(rows: Student[], s: Settings) {
  const key = `${s.useBar}|${s.nowWeek}`;
  const known = cache.get(rows) ?? new Map<string, { schools: School[]; icc: number }>();
  cache.set(rows, known);
  if (!known.has(key)) {
    const map = new Map<string, School>();
    for (const r of rows) {
      let k = map.get(r.school);
      if (!k) {
        k = { id: r.school, district: r.district, tool: r.tool, status: r.schoolStatus, assigned: 0, stayed: 0, learners: 0, sum: 0, squares: 0, users: 0, chatbots: 0, named: 0, updated: 0, scores: [] };
        map.set(r.school, k);
      }
      k.assigned++;
      k.scores.push(r.pretest);
      if (!r.enrolled) continue;
      k.stayed++;
      k.learners += +r.learner;
      k.sum += r.pretest;
      k.squares += r.pretest ** 2;
      k.users += +((r.minutesNamed + r.minutesUpdated) / s.nowWeek >= s.useBar);
      k.chatbots += +r.chatbot;
      k.named += r.minutesNamed;
      k.updated += r.minutesUpdated;
    }
    const schools = [...map.values()].sort((a, b) => a.id.localeCompare(b.id));
    known.set(key, { schools, icc: icc(schools.map((k) => ({ block: k.district, scores: k.scores }))) });
  }
  return known.get(key)!;
}

const total = (list: School[], f: (s: School) => number) => list.reduce((a, s) => a + f(s), 0);
const isLowUse = (s: School) => s.tool && s.status === "in" && s.stayed > 0 && s.users / s.stayed < LOW_USE;
const isChatbotSchool = (s: School) => !s.tool && s.status === "in" && s.stayed > 0 && s.chatbots / s.stayed >= CHATBOT_SCHOOL;

/** What the file offers to repair. */
export function openings(rows: Student[], s: Settings) {
  const { schools } = summarise(rows, s);
  return {
    districts: new Set(schools.map((k) => k.district)).size,
    leftTool: schools.filter((k) => k.tool && k.status === "left").length,
    leftComparison: schools.filter((k) => !k.tool && k.status === "left").length,
    gone: schools.filter((k) => k.status === "gone").length,
    lowUse: schools.filter(isLowUse).map((k) => k.id),
    chatbot: schools.filter(isChatbotSchool).map((k) => k.id),
  };
}

/** Hedges' g of the fall scores, tool minus comparison, over the students who will be analysed. */
function gap(tool: School[], comparison: School[]): number {
  const side = (list: School[]) => {
    const n = total(list, (s) => s.stayed), mean = total(list, (s) => s.sum) / n;
    return { n, mean, ss: total(list, (s) => s.squares) - n * mean * mean };
  };
  const t = side(tool), c = side(comparison), df = t.n + c.n - 2;
  if (!t.n || !c.n) return Infinity;
  const spread = Math.sqrt(Math.max(0, t.ss + c.ss) / df);
  return spread > 1e-9 ? ((t.mean - c.mean) / spread) * (1 - 3 / (4 * df - 1)) : Math.abs(t.mean - c.mean) < 1e-9 ? 0 : Infinity;
}

/** Splits tool schools at random inside each district; the fixed seed lets anyone repeat the draw. */
export function drawHalves(schools: { id: string; district: string }[], seed = 2027): { named: string[]; updated: string[] } {
  let x = seed;
  const next = () => (x = (x * 48271) % 2147483647) / 2147483647;
  const named: string[] = [], updated: string[] = [];
  for (const d of [...new Set(schools.map((s) => s.district))].sort()) {
    const ids = schools.filter((s) => s.district === d).map((s) => s.id).sort();
    for (let i = ids.length - 1; i > 0; i--) {
      const j = Math.floor(next() * (i + 1));
      [ids[i], ids[j]] = [ids[j], ids[i]];
    }
    for (const id of ids) (named.length <= updated.length ? named : updated).push(id);
  }
  return { named: named.sort(), updated: updated.sort() };
}

const worst = (...s: Status[]): Status => (s.includes("lost") ? "lost" : s.includes("limits") ? "limits" : "stands");
const byPower = (p: number): Status => (p >= POWER_FULL ? "stands" : p >= POWER_FLOOR ? "limits" : "lost");
/** A gap in standard deviations; without a second group or any spread there is none to give. */
export const sd = (v: number) => (Number.isFinite(v) ? `${v.toFixed(2)} SD` : "too far");
export const pct = (v: number) => `${Math.round(100 * v)}%`;

export interface Result {
  schools: Attrition; students: Attrition; assignmentBroken: boolean; droppedSchools: number; rating: Rating; baselineGap: number;
  icc: number; use: number; chatbotShare: number; contrast: number; expectedEffect: number; detectable: number | null; power: number;
  learners: { students: number; power: number; detectable: number | null };
  namedShare: number; split: { named: string[]; updated: string[]; detectable: number | null; power: number } | null;
  planned: { power: number; detectable: number | null }; room: { tool: number; comparison: number };
  analysed: { schools: number; students: number }; cost: number; costs: Record<"winBack" | "coach" | "records" | "version", number>;
  claims: Claim[];
}

export function evaluate(rows: Student[], s: Settings, plan: Plan): Result {
  const { schools, icc: rawIcc } = summarise(rows, s);
  const rho = Math.min(0.95, Math.max(0.01, rawIcc));
  const open = openings(rows, s);

  const back = new Set<string>();
  for (const [tool, wanted] of [[true, plan.winBackTool], [false, plan.winBackComparison]] as const)
    schools.filter((k) => k.tool === tool && k.status === "left").sort((a, b) => b.stayed - a.stayed || a.id.localeCompare(b.id))
      .slice(0, wanted).forEach((k) => back.add(k.id));
  const dropped = new Set([...(plan.lowUse === "drop" ? open.lowUse : []), ...(plan.chatbotSchools === "drop" ? open.chatbot : [])]);
  const kept = schools.filter((k) => (k.status === "in" || back.has(k.id)) && !dropped.has(k.id));
  const tool = kept.filter((k) => k.tool), comparison = kept.filter((k) => !k.tool);

  const count = (isTool: boolean) => schools.filter((k) => k.tool === isTool).length;
  const lost = attrition(count(true), count(true) - tool.length, count(false), count(false) - comparison.length, s.boundary);
  const assignedT = total(tool, (k) => k.assigned), assignedC = total(comparison, (k) => k.assigned);
  const students = attrition(Math.max(1, assignedT), assignedT - total(tool, (k) => k.stayed), Math.max(1, assignedC), assignedC - total(comparison, (k) => k.stayed), s.boundary);
  const assignmentBroken = dropped.size > 0;
  const baselineGap = gap(tool, comparison);
  const rating: Rating = lost.low && students.low && !assignmentBroken ? "full" : Math.abs(baselineGap) <= MAX_GAP ? "limited" : "fails";

  // Use and chatbot habits to date are carried forward to the spring test.
  const coached = new Set(plan.lowUse === "coach" ? open.lowUse : []);
  const stayedT = total(tool, (k) => k.stayed), stayedC = total(comparison, (k) => k.stayed);
  const use = stayedT ? total(tool, (k) => k.users + (coached.has(k.id) ? (k.stayed - k.users) * s.coachReach : 0)) / stayedT : 0;
  const chatbotShare = stayedC ? total(comparison, (k) => k.chatbots) / stayedC : 0;
  const contrast = use - chatbotShare * s.chatbotStrength;
  const expectedEffect = Math.max(0, (s.plannedEffect * contrast) / s.plannedContrast);

  const r2 = plan.records ? [s.r2SchoolRecords, s.r2StudentRecords] : [s.r2School, s.r2Student];
  const size = (list: School[], f: (k: School) => number): SchoolSize[] => list.map((k) => ({ block: k.district, tool: k.tool, n: f(k) }));
  const main = standardError(size(kept, (k) => k.stayed), rho, r2[0], r2[1]);
  const mainPower = power(expectedEffect, main.se, main.df);
  const el = standardError(size(kept, (k) => k.learners), rho, r2[0], r2[1]);
  const learnerPower = power(expectedEffect, el.se, el.df);
  const before = standardError(size(schools, (k) => k.assigned), rho, s.r2School, s.r2Student);

  const named = total(tool, (k) => k.named), updated = total(tool, (k) => k.updated);
  const toCome = (Math.max(0, s.testWeek - s.nowWeek) * updated) / Math.max(1, s.nowWeek - s.updateWeek);
  const all = named + updated + toCome;
  const namedShare = all ? (named + (plan.version === "run" ? 0 : toCome)) / all : 0;
  let split: Result["split"] = null;
  if (plan.version === "split") {
    const halves = drawHalves(tool);
    const old = new Set(halves.named);
    const against = standardError(size(kept.filter((k) => !k.tool || old.has(k.id)), (k) => k.stayed), rho, r2[0], r2[1]);
    const between = standardError(tool.map((k) => ({ block: k.district, tool: old.has(k.id), n: k.stayed })), rho, r2[0], r2[1]);
    split = { ...halves, detectable: mdes(between.se, between.df), power: power(expectedEffect, against.se, against.df) };
  }

  const costs = {
    winBack: back.size * s.costWinBack,
    coach: coached.size * s.costCoach,
    records: plan.records ? open.districts * s.costRecords : 0,
    version: { run: 0, hold: s.costHold, split: s.costSplit }[plan.version],
  };
  const room = (isTool: boolean) => {
    let n = 0;
    if (!lost.low) return 0;
    const left = isTool ? tool.length : comparison.length;
    while (n < left && attrition(lost.tool, lost.lostTool + (isTool ? n + 1 : 0), lost.comparison, lost.lostComparison + (isTool ? 0 : n + 1), s.boundary).low) n++;
    return n;
  };

  const cap: Status = { full: "stands", limited: "limits", fails: "lost" }[rating] as Status;
  const evidence =
    rating === "full" ? "" :
    !tool.length || !comparison.length ? "One group has no school left. " :
    rating === "fails" ? `The groups can no longer be compared: their fall scores are ${sd(Math.abs(baselineGap))} apart, past the ${MAX_GAP} limit. ` :
    assignmentBroken ? "Schools were left out for what they did after assignment, so chance no longer decides who is compared. " :
    `Too many ${lost.low ? "students" : "schools"} are lost for a clean comparison. `;
  const lostSay = "We can report use, cost and what teachers told us, but not what the tool caused.";
  const powerSay = "A result that is not significant will not show that the tool failed.";
  const coachSay = coached.size ? ` Teachers in ${coached.size} tool schools get extra coaching.` : "";

  const mainStatus = worst(cap, byPower(mainPower));
  const claims: Claim[] = [
    {
      id: "main", status: mainStatus,
      why: `${evidence}The chance of finding the expected effect is ${pct(mainPower)}; the bar is ${pct(POWER_FULL)}, and below ${pct(POWER_FLOOR)} it is worse than a coin toss.`,
      say:
        mainStatus === "stands" ? `Schools offered the tool for a year are compared with schools that were not, as chance assigned them.${coachSay}` :
        mainStatus === "lost" ? (rating === "fails" ? lostSay : `The trial is too small now to test the tool. ${powerSay}`) :
        [rating === "limited" ? "Part of any difference may come from which schools stayed in the study." : "", mainPower < POWER_FULL ? powerSay : "", coachSay].filter(Boolean).join(" ").trim(),
    },
  ];
  const learnerStatus = worst(cap, byPower(learnerPower));
  const learnerCount = total(kept, (k) => k.learners);
  claims.push({
    id: "learners", status: learnerStatus,
    why: `${evidence}The file has ${learnerCount.toLocaleString("en-US")} English learners still in the study. The chance of finding the expected effect among them is ${pct(learnerPower)}.`,
    say:
      learnerStatus === "stands" ? "The effect for English learners is tested in its own right." :
      learnerStatus === "limits" ? "We will report the English learner result as exploratory, with its margin of error." :
      rating === "fails" ? lostSay : "We can describe how English learners used the tool, not whether it worked for them.",
  });
  const versionOwn: Status = worst(
    namedShare >= VERSION_FULL ? "stands" : namedShare >= VERSION_FLOOR ? "limits" : "lost",
    split ? byPower(split.power) : "stands",
  );
  const versionStatus = worst(cap, versionOwn);
  const splitWhy = split ? ` Only the schools held on that version test it, which gives a ${pct(split.power)} chance of finding the expected effect.` : "";
  claims.push({
    id: "version", status: versionStatus,
    why: `${evidence}By the spring test ${pct(namedShare)} of ${split ? "their " : ""}tool minutes will be on the version the proposal names.${splitWhy}`,
    say:
      versionStatus === "stands" ? "The result belongs to the version named in the proposal." :
      versionStatus === "limits" ? `The result belongs mostly to the version named in the proposal: ${pct(namedShare)} of minutes.` :
      rating === "fails" ? lostSay : "The result belongs to the tool as schools got it, vendor updates included. We will give the date of each update.",
  });
  const contrastStatus = worst(cap, chatbotShare <= CHATBOT_FULL ? "stands" : chatbotShare <= CHATBOT_FLOOR ? "limits" : "lost");
  claims.push({
    id: "contrast", status: contrastStatus,
    why: `${evidence}${pct(chatbotShare)} of comparison students use another chatbot for schoolwork each week.`,
    say:
      contrastStatus === "stands" ? "Comparison classes worked without AI." :
      rating === "fails" ? lostSay :
      `The tool is compared with classes as they are today, where ${pct(chatbotShare)} of students already use a chatbot each week.`,
  });

  return {
    schools: lost, students, assignmentBroken, droppedSchools: dropped.size, rating, baselineGap, icc: rho, use, chatbotShare, contrast,
    expectedEffect, detectable: mdes(main.se, main.df), power: mainPower,
    learners: { students: learnerCount, power: learnerPower, detectable: mdes(el.se, el.df) }, namedShare, split,
    planned: { power: power(s.plannedEffect, before.se, before.df), detectable: mdes(before.se, before.df) },
    room: { tool: room(true), comparison: room(false) },
    analysed: { schools: kept.length, students: stayedT + stayedC },
    cost: costs.winBack + costs.coach + costs.records + costs.version, costs, claims,
  };
}
