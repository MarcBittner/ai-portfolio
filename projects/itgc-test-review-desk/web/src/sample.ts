/** Invented engagement. Every planted fault is written out by hand; the clean rows around it come from a fixed pattern. */
import { fromDay, toDay, addDays } from "./dates";
import { PROGRAMS, type ProgramId } from "./programs";
import type { FileId, Paper } from "./review";

export const TODAY = "2026-10-05";
export const YEAR_END = "2026-12-31";
export const PLANNED_FIX = "2026-11-02";
const START = "2026-01-01", END = "2026-09-30", PULLED = "2026-10-01";

type Pair = [id: string, on: string];
export type Revision = Pick<Paper, "extractedOn" | "conclusion" | "files">;

const pad = (n: number) => String(n).padStart(2, "0");
const table = (head: string, rows: (string | number)[][]) => [head, ...rows.map((r) => r.join(","))].join("\n");
const REVIEW_HEAD = "review_id,completed_on,accounts_in_system,accounts_reviewed,removals_requested,removals_done,own_account_reviewed";
const HEAD: Record<ProgramId, [list: string, evidence: string]> = {
  leavers: ["employee_id,left_on", "employee_id,disabled_on,last_login"],
  joiners: ["request_id,granted_on", "request_id,user_id,role_requested,role_granted,approved_by,approved_on"],
  changes: ["change_id,deployed_on", "change_id,developer,tested_on,approved_by,approved_on,deployed_by"],
  reviews: ["review_id,due_on", REVIEW_HEAD],
};

function weekday(d: number, step: 1 | -1): number {
  while ([0, 6].includes(new Date(d * 86_400_000).getUTCDay())) d += step;
  return d;
}
/** `count` weekday events spread over a period, in date order. */
function events(count: number, prefix: string, first: number, from = START, to = END): Pair[] {
  const a = toDay(from), span = toDay(to) - a;
  return Array.from({ length: count }, (_, i) => {
    const d = a + Math.floor((i * span) / count) + ((i * 7) % 3);
    return [`${prefix}${first + i}`, fromDay(weekday(Math.min(d, a + span), d > a + span / 2 ? -1 : 1))];
  });
}
const spread = (list: Pair[], n: number) => Array.from({ length: n }, (_, i) => list[Math.floor(((i + 0.5) * list.length) / n)]);

const cleanRow: Record<Exclude<ProgramId, "reviews">, (p: Pair, i: number) => (string | number)[]> = {
  leavers: ([id, on], i) => [id, i % 3 ? on : fromDay(weekday(toDay(on) + 1, 1)), fromDay(weekday(toDay(on) - (i % 4), -1))],
  joiners: ([id, on], i) => {
    const role = ["ap_clerk", "buyer", "stock_viewer", "gl_viewer"][i % 4];
    return [id, `u${2100 + i * 3}`, role, role, `mgr${pad(1 + (i % 6))}`, fromDay(weekday(toDay(on) - 1 - (i % 3), -1))];
  },
  changes: ([id, on], i) => [id, `dev${pad(1 + (i % 7))}`, fromDay(weekday(toDay(on) - 2, -1)), `lead${pad(1 + (i % 3))}`, fromDay(weekday(toDay(on) - 1, -1)), `ops${pad(1 + (i % 2))}`],
};

type Fault = { row?: (string | number)[]; result?: "pass" | "fail"; note?: string };
function files(program: Exclude<ProgramId, "reviews">, list: Pair[], record: Pair[], tested: Pair[], faults: Record<string, Fault> = {}): Record<FileId, string> {
  const [head, evidence] = HEAD[program];
  return {
    population: table(head, list), source: table(head, record),
    sheet: table(`${head.split(",")[0]},result,note`, tested.map(([id]) => [id, faults[id]?.result ?? "pass", faults[id]?.note ?? ""])),
    evidence: table(evidence, tested.map((p, i) => faults[p[0]]?.row ?? cleanRow[program](p, i))),
  };
}
const swap = (f: Record<string, Fault>, result: "pass" | "fail"): Record<string, Fault> =>
  Object.fromEntries(Object.entries(f).map(([k, v]) => [k, { ...v, result }]));

// CM-02: the list came from the ticket tool. Seven urgent releases never had a ticket.
const tickets = events(130, "CHG-", 2001);
const urgent: Pair[] = [["REL-8814", "2026-02-13"], ["REL-8871", "2026-03-27"], ["REL-8902", "2026-04-24"], ["REL-8956", "2026-06-12"],
  ["REL-8990", "2026-07-17"], ["REL-9031", "2026-08-21"], ["REL-9077", "2026-09-18"]];
const deployed = [...tickets, ...urgent].sort((a, b) => a[1].localeCompare(b[1]));
const changePick = spread(tickets, 20);
const urgentFaults: Record<string, Fault> = {
  "REL-8871": { row: ["REL-8871", "dev03", "2026-03-26", "", "", "ops01"], result: "fail", note: "no ticket raised" },
  "REL-8956": { row: ["REL-8956", "dev05", "2026-06-12", "lead02", "2026-06-15", "ops02"], result: "fail", note: "approved on the Monday" },
  "REL-9031": { row: ["REL-9031", "dev05", "2026-08-21", "lead01", "2026-08-21", "dev05"], result: "fail", note: "developer pushed it" },
};

// AC-03: two failures explained away in the note column.
const leavers = events(74, "E-", 4101);
const leaverPick = spread(leavers, 20);
const [late, used] = [leaverPick[6], leaverPick[15]];
const leaverFaults: Record<string, Fault> = {
  [late[0]]: { row: [late[0], fromDay(weekday(toDay(late[1]) + 13, 1)), late[1]], note: "late but manager says account was not used" },
  [used[0]]: { row: [used[0], fromDay(weekday(toDay(used[1]) + 6, 1)), fromDay(weekday(toDay(used[1]) + 4, 1))], note: "handover week agreed by email" },
};

// AC-01: one late approval in a control that runs often enough to test further.
const grants = events(212, "REQ-", 6001);
const grantPick = spread(grants, 20);
const lateGrant = grantPick[11];
const grantFaults: Record<string, Fault> = {
  [lateGrant[0]]: { row: [lateGrant[0], "u2133", "gl_viewer", "gl_viewer", "mgr06", fromDay(weekday(toDay(lateGrant[1]) + 2, 1))], note: "approval came by email later" },
};
const grantsMore = [...grantPick, ...spread(grants.filter((g) => !grantPick.includes(g)), 16)].sort((a, b) => a[1].localeCompare(b[1]));

// AC-05: a quarterly control that failed in its last run.
const calendar: Pair[] = [["2025-Q4", "2026-01-30"], ["2026-Q1", "2026-04-30"], ["2026-Q2", "2026-07-30"]];
const reviewFiles = (q2: "pass" | "fail"): Record<FileId, string> => ({
  population: table(HEAD.reviews[0], calendar), source: table(HEAD.reviews[0], calendar),
  sheet: table("review_id,result,note", [["2026-Q1", "pass", ""], ["2026-Q2", q2, "warehouse accounts left for next quarter"]]),
  evidence: table(REVIEW_HEAD, [["2026-Q1", "2026-04-22", 402, 402, 9, 9, "no"], ["2026-Q2", "2026-07-28", 418, 377, 12, 10, "yes"]]),
});

// AC-07: pulled a month early, so September was never in reach.
const payLeavers = [...events(27, "P-", 301, START, "2026-08-31"), ["P-328", "2026-09-04"], ["P-329", "2026-09-11"], ["P-330", "2026-09-18"], ["P-331", "2026-09-25"]] as Pair[];
const payPick = spread(payLeavers.slice(0, 27), 5);

const payReleases = events(34, "PAY-", 71);

const base = { risk: "normal" as const, periodStart: START, periodEnd: END, extractedOn: PULLED, limitDays: 0, conclusion: "effective" as const };

export const PAPERS: Paper[] = [
  { ...base, id: "cm02", ref: "CM-02", title: "Changes are tested and approved before release", system: "ERP", program: "changes", preparer: "Associate A", files: files("changes", tickets, deployed, changePick) },
  { ...base, id: "ac03", ref: "AC-03", title: "Leavers lose access within 1 working day", system: "ERP", program: "leavers", preparer: "Associate B", limitDays: 1, files: files("leavers", leavers, leavers, leaverPick, leaverFaults) },
  { ...base, id: "ac01", ref: "AC-01", title: "New access is approved first", system: "ERP", program: "joiners", preparer: "Associate B", files: files("joiners", grants, grants, grantPick, grantFaults) },
  { ...base, id: "ac05", ref: "AC-05", title: "Quarterly access review", system: "ERP", program: "reviews", preparer: "Senior associate", limitDays: 30, files: reviewFiles("pass") },
  { ...base, id: "ac07", ref: "AC-07", title: "Leavers lose access within 1 working day", system: "Payroll", program: "leavers", preparer: "Associate A", limitDays: 1, extractedOn: "2026-08-31", files: files("leavers", payLeavers.slice(0, 27), payLeavers, payPick) },
  { ...base, id: "cm06", ref: "CM-06", title: "Changes are tested and approved before release", system: "Payroll", program: "changes", preparer: "Senior associate", files: files("changes", payReleases, payReleases, spread(payReleases, 6)) },
];

/** What each preparer sends back once the test is returned. */
export const REVISIONS: Record<string, Revision> = {
  cm02: { extractedOn: TODAY, conclusion: "ineffective", files: files("changes", deployed, deployed, [...changePick, ...urgent], urgentFaults) },
  ac03: { extractedOn: PULLED, conclusion: "ineffective", files: files("leavers", leavers, leavers, leaverPick, swap(leaverFaults, "fail")) },
  ac01: { extractedOn: PULLED, conclusion: "effective", files: files("joiners", grants, grants, grantsMore, swap(grantFaults, "fail")) },
  ac05: { extractedOn: PULLED, conclusion: "ineffective", files: reviewFiles("fail") },
  ac07: { extractedOn: TODAY, conclusion: "effective", files: files("leavers", payLeavers, payLeavers, [...payPick, payLeavers[28], payLeavers[30]]) },
};

const day = (n: number) => addDays("2026-03-02", n);
const EXAMPLE: Record<ProgramId, { list: Pair[]; evidence: (string | number)[][]; limitDays: number }> = {
  leavers: { limitDays: 1, list: [["A1", day(0)], ["A2", day(28)], ["A3", day(56)]], evidence: [["A1", day(1), day(0)], ["A2", day(29), day(25)]] },
  joiners: { limitDays: 0, list: [["R1", day(0)], ["R2", day(28)], ["R3", day(56)]], evidence: [["R1", "user1", "buyer", "buyer", "boss1", day(0)], ["R2", "user2", "buyer", "buyer", "boss1", day(27)]] },
  changes: { limitDays: 0, list: [["C1", day(0)], ["C2", day(28)], ["C3", day(56)]], evidence: [["C1", "dev1", day(0), "lead1", day(0), "ops1"], ["C2", "dev2", day(27), "lead1", day(28), "ops1"]] },
  reviews: { limitDays: 30, list: [["Q4", "2026-01-30"], ["Q1", "2026-04-30"], ["Q2", "2026-07-30"]], evidence: [["Q4", "2026-01-22", 40, 40, 2, 2, "no"], ["Q1", "2026-04-20", 41, 41, 1, 1, "no"]] },
};
/** Three rows in the right shape, for a visitor to paste over. */
export function starter(program: ProgramId, id: string): Paper {
  const { list, evidence, limitDays } = EXAMPLE[program], [head, evHead] = HEAD[program];
  return { ...base, id, ref: `Yours ${id.slice(4)}`, title: PROGRAMS[program].name, system: "Your system", program, preparer: "Your team", limitDays,
    files: { population: table(head, list), source: table(head, list), evidence: table(evHead, evidence),
      sheet: table(`${head.split(",")[0]},result,note`, list.slice(0, 2).map(([id]) => [id, "pass", ""])) } };
}
