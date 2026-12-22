export type LineId = "assessment" | "courses" | "instruction";

export interface ScopeItem {
  id: string;
  name: string;
  points: number;
  mvp: boolean;
}

export interface Milestone {
  id: string;
  line: LineId;
  name: string;
  value: string;
  dueWeek: number;
  dueLabel: string;
  scope: ScopeItem[];
}

export interface Team {
  id: string;
  line: LineId;
  name: string;
  employees: number;
  partners: number;
  aiShare: number;
  aiShareBefore: number;
  velocity: number;
  quality: number;
}

export interface Change {
  team: string;
  quarter: number;
  cycleDays: number;
  aiAssisted: boolean;
  failed: boolean;
}

export interface Sprint {
  team: string;
  quarter: number;
  committed: number;
  delivered: number;
}

export interface Defect {
  team: string;
  quarter: number;
  escaped: boolean;
}

export const lines: { id: LineId; name: string; users: string }[] = [
  { id: "assessment", name: "Assessment and intervention", users: "Teachers screen students and assign follow-up work" },
  { id: "courses", name: "Courses and career", users: "Students take online courses for credit" },
  { id: "instruction", name: "Instructional services", users: "Schools book live teachers and tutors" },
];

export const QUARTER_WEEKS = 13;
export const EMPLOYEE_COST_PER_WEEK = 3900;
export const PARTNER_COST_PER_WEEK = 2700;
export const PARTNER_RAMP_WEEKS = 3;
export const BORROW_RAMP_WEEKS = 2;
export const BUDGET_PER_QUARTER = 3_150_000;

export const teams: Team[] = [
  { id: "screeners", line: "assessment", name: "Screeners", employees: 9, partners: 3, aiShare: 0.58, aiShareBefore: 0.2, velocity: 2.3, quality: 0.13 },
  { id: "intervention", line: "assessment", name: "Intervention paths", employees: 8, partners: 2, aiShare: 0.34, aiShareBefore: 0.15, velocity: 2.1, quality: 0.09 },
  { id: "player", line: "courses", name: "Course player", employees: 11, partners: 4, aiShare: 0.47, aiShareBefore: 0.18, velocity: 2.4, quality: 0.07 },
  { id: "career", line: "courses", name: "Career pathways", employees: 7, partners: 2, aiShare: 0.21, aiShareBefore: 0.1, velocity: 2.0, quality: 0.08 },
  { id: "rostering", line: "instruction", name: "Scheduling and rosters", employees: 8, partners: 1, aiShare: 0.41, aiShareBefore: 0.12, velocity: 2.2, quality: 0.1 },
  { id: "tutoring", line: "instruction", name: "Live sessions", employees: 6, partners: 2, aiShare: 0.29, aiShareBefore: 0.12, velocity: 2.1, quality: 0.08 },
];

const item = (id: string, name: string, points: number, mvp: boolean): ScopeItem => ({ id, name, points, mvp });

export const milestones: Milestone[] = [
  {
    id: "winter-screener",
    line: "assessment",
    name: "Winter benchmark screener",
    value: "Schools screen every student before the winter testing window",
    dueWeek: 8,
    dueLabel: "winter testing window",
    scope: [
      item("ws-core", "Adaptive item delivery for grades K to 8", 90, true),
      item("ws-report", "Class and school risk report", 60, true),
      item("ws-a11y", "WCAG 2.2 AA fixes for the student test screen", 30, true),
      item("ws-spanish", "Spanish item bank", 55, false),
      item("ws-export", "District data warehouse export", 35, false),
    ],
  },
  {
    id: "spring-courses",
    line: "courses",
    name: "Spring credit recovery courses",
    value: "Students who failed a fall course can retake it in spring term",
    dueWeek: 10,
    dueLabel: "spring term start",
    scope: [
      item("sc-player", "Resume where you left off on any device", 85, true),
      item("sc-grade", "Gradebook sync to the school system", 75, true),
      item("sc-proctor", "Unit test lockdown", 55, true),
      item("sc-badges", "Career badges on the transcript", 40, false),
      item("sc-theme", "New course home design", 45, false),
    ],
  },
  {
    id: "fall-booking",
    line: "instruction",
    name: "Self-serve tutor booking",
    value: "School coordinators book tutoring without emailing support",
    dueWeek: 9,
    dueLabel: "spring intervention block",
    scope: [
      item("fb-book", "Booking and calendar", 55, true),
      item("fb-roster", "Roster import", 35, true),
      item("fb-consent", "Family consent and student privacy records", 30, true),
      item("fb-recur", "Recurring session series", 22, false),
      item("fb-chat", "In-session chat history", 18, false),
    ],
  },
];

function rng(seed: number): () => number {
  let s = seed >>> 0;
  return () => {
    s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

export function history(): { changes: Change[]; sprints: Sprint[]; defects: Defect[] } {
  const next = rng(20260112);
  const changes: Change[] = [];
  const sprints: Sprint[] = [];
  const defects: Defect[] = [];
  for (const t of teams) {
    for (let quarter = 1; quarter <= 4; quarter++) {
      const progress = (quarter - 1) / 3;
      const aiShare = t.aiShareBefore + (t.aiShare - t.aiShareBefore) * progress;
      const count = 90 + Math.floor(next() * 30);
      for (let i = 0; i < count; i++) {
        const aiAssisted = next() < aiShare;
        // Screeners ships AI-assisted changes with weaker review: the case the coaching flag exists for.
        const risk = t.quality * (1 - 0.25 * progress) + (aiAssisted && t.id === "screeners" ? 0.11 : 0);
        const cycle = (8.5 - 2.5 * progress) * (aiAssisted ? 0.75 : 1) * (0.5 + next());
        changes.push({ team: t.id, quarter, cycleDays: Math.round(cycle * 10) / 10, aiAssisted, failed: next() < risk });
      }
      for (let s = 0; s < 6; s++) {
        const committed = 34 + Math.floor(next() * 14);
        const rate = 0.66 + 0.18 * progress + next() * 0.14;
        sprints.push({ team: t.id, quarter, committed, delivered: Math.min(committed, Math.round(committed * rate)) });
      }
      const found = 30 + Math.floor(next() * 12);
      for (let d = 0; d < found; d++) {
        const escaped = next() < t.quality * (2.6 - progress) + (t.id === "screeners" ? 0.08 * progress : 0);
        defects.push({ team: t.id, quarter, escaped });
      }
    }
  }
  return { changes, sprints, defects };
}
