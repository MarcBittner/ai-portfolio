// Invented records. Nothing here describes a real team or product.
import type { Bug, Deploy, Milestone, Sprint, Ticket } from "./types.js";

export const AS_OF = "2027-01-11";
export const DECIDE_BY = "2027-01-15";

export function addDays(date: string, days: number): string {
  return new Date(Date.parse(date) + days * 86_400_000).toISOString().slice(0, 10);
}

/** One list of ticket sizes per week, oldest first, ending the week before AS_OF. */
function tickets(prefix: string, weeks: number[][], cycle: number[]): Ticket[] {
  const out: Ticket[] = [];
  weeks.forEach((sizes, w) => sizes.forEach((points, i) => {
    const done = addDays(AS_OF, (w - weeks.length) * 7 + 1 + (i % 4));
    out.push({ id: `${prefix}-${101 + out.length}`, points, done, started: addDays(done, -cycle[out.length % cycle.length]) });
  }));
  return out;
}

const deploys = (rows: [string, string, boolean?][]): Deploy[] =>
  rows.map(([date, what, failed]) => ({ date, what, failed: failed === true }));
const bugs = (rows: [string, Bug["where"], string][]): Bug[] => rows.map(([date, where, title]) => ({ date, where, title }));
/** A sprint is two of the weeks above, so its delivered points are the points of those weeks' tickets. */
const sprints = (weeks: number[][], committed: number[]): Sprint[] =>
  committed.map((points, i) => ({
    name: `Sprint ${i + 21}`, committed: points, delivered: [...weeks[2 * i], ...weeks[2 * i + 1]].reduce((a, b) => a + b, 0),
  }));

const assessmentWeeks = [[3, 3, 2, 2, 2], [2, 1, 1], [3, 2, 2, 2], [1, 1, 1], [3, 3, 2, 2, 1], [2, 2, 1], [3, 3, 2, 2], [2, 1, 1]];
const coursesWeeks = [[3, 3, 2], [5, 2, 2], [3, 2, 1, 1], [5, 3], [3, 3, 2, 1], [5, 2, 1], [3, 3, 2], [5, 3, 1]];
const tutoringWeeks = [[3, 2, 1], [2, 2, 1], [5, 2], [2, 1, 1], [3, 3, 1], [2, 2], [5, 1, 1], [3, 2]];

export const milestones: Milestone[] = [
  {
    id: "assessment",
    team: "Assessment",
    name: "Spring testing window opens",
    date: "2027-03-08",
    reported: { status: "green", said: "80% done, platform dependency confirmed, on track for the window.",
      claims: { progress: "80% done", platform: "Platform dependency confirmed", date: "On track for the window" } },
    platform: { service: "Platform scoring service", promised: "2027-02-08", slipped: "2027-02-22" },
    items: [
      { id: "adaptive", name: "Adaptive question selection", points: 13, value: 9, kind: "core", needs: [], platform: true,
        lean: { name: "Fixed-form test for opening week", points: 5, value: 4 } },
      { id: "score-report", name: "Student score report", points: 8, value: 9, kind: "core", needs: ["adaptive"] },
      { id: "screen-reader", name: "Screen reader support in the test player", points: 8, value: 8, kind: "compliance", needs: [] },
      { id: "consent", name: "Consent check on student data export", points: 5, value: 8, kind: "compliance", needs: [] },
      { id: "district-report", name: "District comparison report", points: 13, value: 4, kind: "optional", needs: [], addedAfterCommit: true },
      { id: "report-export", name: "Spreadsheet export of district report", points: 8, value: 2, kind: "optional", needs: ["district-report"] },
      { id: "print-sheets", name: "Printable score sheets", points: 8, value: 3, kind: "optional", needs: [] },
    ],
    tickets: tickets("AS", assessmentWeeks, [6, 9, 12, 8, 15, 7]),
    deploys: deploys([
      ["2026-11-18", "Item bank import"], ["2026-11-25", "Test player timer", true], ["2026-12-02", "Proctor view"],
      ["2026-12-09", "Scoring queue", true], ["2026-12-11", "Scoring queue fix"], ["2026-12-16", "Roster filter"],
      ["2026-12-18", "Answer autosave", true], ["2026-12-21", "Answer autosave rollback"], ["2027-01-06", "Test player layout", true],
      ["2027-01-08", "Layout hotfix"],
    ]),
    bugs: bugs([
      ["2026-11-26", "production", "Timer reset on page reload"], ["2026-12-10", "production", "Scores delayed for one grade"],
      ["2026-12-14", "test", "Proctor list sort order"], ["2026-12-19", "production", "Answers lost on weak network"],
      ["2027-01-07", "production", "Buttons hidden on small tablets"], ["2027-01-08", "test", "Wrong time zone on schedule"],
    ]),
    sprints: sprints(assessmentWeeks, [21, 20, 22, 20]),
  },
  {
    id: "courses",
    team: "Courses",
    name: "Credit recovery course refresh",
    date: "2027-04-05",
    reported: { status: "green", said: "On track for the April release.", claims: { date: "On track for the April release" } },
    items: [
      { id: "algebra", name: "Algebra unit rebuild", points: 13, value: 8, kind: "core", needs: [] },
      { id: "captions", name: "Captions on course video", points: 8, value: 8, kind: "compliance", needs: [] },
      { id: "gradebook", name: "Gradebook sync", points: 13, value: 7, kind: "core", needs: [] },
      { id: "badges", name: "Progress badges", points: 5, value: 2, kind: "optional", needs: [] },
    ],
    tickets: tickets("CO", coursesWeeks, [4, 6, 5, 8]),
    deploys: deploys([
      ["2026-11-19", "Lesson editor"], ["2026-11-30", "Video player"], ["2026-12-07", "Quiz builder"], ["2026-12-10", "Gradebook columns", true],
      ["2026-12-14", "Gradebook fix"], ["2026-12-17", "Course search"], ["2027-01-05", "Unit navigation"], ["2027-01-08", "Teacher notes"],
    ]),
    bugs: bugs([["2026-12-11", "production", "Gradebook column order"], ["2026-12-15", "test", "Caption file rejected"]]),
    sprints: sprints(coursesWeeks, [18, 17, 18, 17]),
  },
  {
    id: "tutoring",
    team: "Tutoring",
    name: "Tutoring roster sync for new term",
    date: "2027-02-22",
    reported: { status: "yellow", said: "Tight. Partner team is catching up.", claims: { date: "Tight", pace: "Partner team is catching up" } },
    items: [
      { id: "sync", name: "Nightly roster sync", points: 13, value: 9, kind: "core", needs: [] },
      { id: "privacy", name: "Parent consent record for under-13s", points: 8, value: 8, kind: "compliance", needs: [] },
      { id: "schedule", name: "Tutor scheduling rules", points: 8, value: 6, kind: "core", needs: ["sync"] },
      { id: "dashboard", name: "Session summary page", points: 5, value: 3, kind: "optional", needs: [] },
    ],
    tickets: tickets("TU", tutoringWeeks, [9, 11, 7, 13]),
    deploys: deploys([
      ["2026-11-20", "Session notes"], ["2026-12-03", "Calendar links"], ["2026-12-15", "Roster upload", true],
      ["2026-12-17", "Roster upload fix"], ["2027-01-07", "Tutor profiles"],
    ]),
    bugs: bugs([["2026-12-16", "production", "Duplicate students after upload"], ["2027-01-04", "test", "Calendar link expiry"]]),
    sprints: sprints(tutoringWeeks, [14, 14, 13, 14]),
  },
];
