export type Line = { n: number; kind: "add" | "del" | "ctx"; text: string };
export type FileDiff = { path: string; lines: Line[] };
export type Comment = { id: number; file: string; line: number; body: string; rule?: string };
export type Pr = {
  id: number; title: string; author: string; level: "junior" | "mid";
  designDoc: string | null; description: string; files: FileDiff[]; comments: Comment[];
};
export type Doc = { id: string; title: string; status: "draft" | "accepted"; context: string; decision: string; tradeoffs: string[]; prs: number[] };

const d = (path: string, rows: string[]): FileDiff => ({
  path,
  lines: rows.map((r, i) => ({ n: i + 1, kind: r[0] === "+" ? "add" : r[0] === "-" ? "del" : "ctx", text: r.slice(1) })),
});

export const seedPrs = (): Pr[] => [
  {
    id: 101, title: "Add appointment reminder endpoint", author: "sam", level: "junior", designDoc: "DD-7",
    description: "Adds POST /api/reminders so the front end can schedule a reminder. Closes the reminder card in DD-7.",
    files: [
      d("server/routes/reminders.ts", [
        " import { Router } from 'express';",
        "+const router = Router();",
        "+router.post('/api/reminders', async (req, res) => {",
        "+  const { memberId, at } = req.body;",
        "+  const rows = await db.query(`SELECT * FROM members WHERE id = ${memberId}`);",
        "+  console.log('reminder for', rows[0].email);",
        "+  // TODO handle missing member",
        "+  await queue.add({ memberId, at });",
        "+  res.json({ ok: true });",
        "+});",
      ]),
      d("web/ReminderCard.tsx", [
        " export function ReminderCard() {",
        "+  const [at, setAt] = useState('');",
        "+  fetch('/api/reminders', { method: 'POST', body: JSON.stringify({ at }) });",
        "+  return <div>{at}</div>;",
        " }",
      ]),
    ],
    comments: [],
  },
  {
    id: 102, title: "Rename session store keys", author: "priya", level: "mid", designDoc: null,
    description: "Moves session keys from `sess:` to `s1:`. Needs a migration.",
    files: [
      d("server/session.ts", [
        "-const PREFIX = 'sess:';",
        "+const PREFIX = 's1:';",
        " export const key = (id: string) => PREFIX + id;",
      ]),
    ],
    comments: [],
  },
  {
    id: 103, title: "Validate and test the intake form payload", author: "alex", level: "mid", designDoc: "DD-9",
    description: "Adds schema validation to POST /api/intake with tests for the happy path and two bad payloads.",
    files: [
      d("server/routes/intake.ts", [
        "+router.post('/api/intake', validate(IntakeSchema), async (req, res) => {",
        "+  const saved = await intake.save(req.body);",
        "+  res.status(201).json(saved);",
        "+});",
      ]),
      d("server/routes/intake.test.ts", [
        "+it('rejects a missing consent flag', async () => {",
        "+  expect((await post({})).status).toBe(400);",
        "+});",
      ]),
    ],
    comments: [],
  },
];

export const seedDocs = (): Doc[] => [
  {
    id: "DD-7", title: "Appointment reminders", status: "accepted",
    context: "Members miss sessions. The product needs a reminder that survives a restart.",
    decision: "Reminders go through the existing job queue, not a timer in the web process. The API only validates and enqueues.",
    tradeoffs: ["Queue adds a hop, but reminders survive deploys", "Delivery time is best effort, within one minute"], prs: [101],
  },
  {
    id: "DD-9", title: "Intake form validation", status: "accepted",
    context: "Bad intake payloads reached the database and broke the clinician view.",
    decision: "Every write endpoint validates its body against a shared schema before any handler code runs.",
    tradeoffs: ["One schema file to keep in step with the form", "Errors are uniform 400s"], prs: [103],
  },
  {
    id: "DD-11", title: "Session key versioning", status: "draft",
    context: "Session keys have no version, so a format change logs everyone out.",
    decision: "Not decided yet. Candidate: versioned prefix with a dual-read window.",
    tradeoffs: ["Dual read doubles lookups during the window"], prs: [],
  },
];
