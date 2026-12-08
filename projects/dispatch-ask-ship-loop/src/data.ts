import { Driver, FactKey, Job } from "./types";

function prng(seed: number) {
  let s = seed >>> 0;
  return () => { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; return s / 4294967296; };
}

const EQUIP = ["van", "van", "truck", "flatbed"] as const;

export function makeDrivers(): Driver[] {
  const r = prng(7);
  return Array.from({ length: 9 }, (_, i) => ({
    id: `D${i + 1}`, equipment: EQUIP[i % 4], x: Math.round(r() * 40), y: Math.round(r() * 40),
  }));
}

export function makeJobs(n = 60): Job[] {
  const r = prng(42);
  let minute = 0;
  return Array.from({ length: n }, (_, i) => {
    minute += Math.round(r() * 8);
    return { id: `J${i + 1}`, minute, equipment: EQUIP[Math.floor(r() * 4)], x: Math.round(r() * 40), y: Math.round(r() * 40) };
  });
}

export interface AskSample { id: string; title: string; ask: string; answers: Record<FactKey, string> }

export const ASKS: AskSample[] = [
  {
    id: "flatbed-wait",
    title: "Flatbed jobs sit unassigned",
    ask: "hey, dispatchers keep saying flatbed jobs just sit there before anyone picks them up. can we fix that? thx",
    answers: {
      stakeholder: "Priya, dispatch lead, owns the board and the on-call rota",
      metric: "p90 minutes from job created to driver assigned, flatbed jobs",
      target: "under 10 minutes at p90",
      constraint: "driver must have matching equipment; never double-assign a job",
      deadline: "this Friday's shipping loop",
    },
  },
  {
    id: "eta-alerts",
    title: "Customers want late alerts",
    ask: "Customer success: retailers are asking for a heads-up when a delivery will be late. Probably a text? Not sure what counts as late.",
    answers: {
      stakeholder: "Customer success lead plus two retail accounts",
      metric: "share of late deliveries alerted before the promised window",
      target: "90 percent alerted at least 15 minutes ahead",
      constraint: "one alert per delivery; respect quiet hours",
      deadline: "end of next week",
    },
  },
  {
    id: "vague",
    title: "Make dispatch faster",
    ask: "make the dispatch screen feel faster",
    answers: {
      stakeholder: "unknown",
      metric: "unknown",
      target: "unknown",
      constraint: "unknown",
      deadline: "unknown",
    },
  },
];

export interface LabelledAsk { text: string; present: FactKey[] }

export const LABELLED_ASKS: LabelledAsk[] = [
  { text: "Priya from dispatch wants p90 time-to-assign under 10 minutes for flatbeds by Friday, never double-assign.", present: ["stakeholder", "metric", "target", "constraint", "deadline"] },
  { text: "make the dispatch screen feel faster", present: [] },
  { text: "ops asked for a driver-late text, no idea what late means", present: ["stakeholder"] },
  { text: "Reduce cancellations by 5 percent this quarter, drivers must not be paged after 9pm.", present: ["metric", "target", "constraint", "deadline"] },
  { text: "The ops lead needs the board to load in under 2 seconds before Monday.", present: ["stakeholder", "metric", "target", "deadline"] },
  { text: "can we add a dark mode to the driver app", present: [] },
  { text: "Support lead: cut average time to assign, only for flatbed, must keep equipment match.", present: ["stakeholder", "metric", "constraint"] },
  { text: "Reduce deadhead miles by 10 percent by next sprint.", present: ["metric", "target", "deadline"] },
];

export interface Snippet { id: string; title: string; code: string; flaws: string[] }

export const PATCHES: Snippet[] = [
  {
    id: "assign-consumer",
    title: "AI-written NATS consumer: auto-assign on jobs.created",
    flaws: ["no-idempotency", "unbounded-query", "swallowed-error"],
    code: `nc.subscribe("jobs.created", async (msg) => {
  const job = JSON.parse(msg.data);
  const drivers = await db.query("SELECT * FROM drivers");
  const best = drivers.filter((d) => d.equipment === job.equipment)[0];
  try {
    await db.query("UPDATE jobs SET driver_id = $1 WHERE id = $2", [best.id, job.id]);
    nc.publish("jobs.assigned", JSON.stringify({ jobId: job.id, driverId: best.id }));
  } catch (e) {}
});`,
  },
  {
    id: "assign-fixed",
    title: "Reviewed version of the same consumer",
    flaws: [],
    code: `nc.subscribe("jobs.created", async (msg) => {
  const job = JSON.parse(msg.data);
  const won = await redis.set("assign:" + job.id, "1", { NX: true, EX: 300 });
  if (!won) return msg.ack();
  const drivers = await db.query("SELECT id, equipment, x, y FROM drivers WHERE equipment = $1 AND on_shift LIMIT 50", [job.equipment]);
  const best = nearest(drivers, job);
  if (!best) { logger.warn({ jobId: job.id }, "no driver"); return msg.nak(); }
  await db.query("UPDATE jobs SET driver_id = $1 WHERE id = $2 AND driver_id IS NULL", [best.id, job.id]);
  nc.publish("jobs.assigned", JSON.stringify({ jobId: job.id, driverId: best.id }));
  msg.ack();
});`,
  },
  {
    id: "board-endpoint",
    title: "AI-written dispatcher board endpoint",
    flaws: ["unbounded-query", "n-plus-one"],
    code: `app.get("/board", async (req, res) => {
  const jobs = await db.query("SELECT * FROM jobs WHERE status = 'open'");
  for (const j of jobs) {
    j.driver = await db.query("SELECT name FROM drivers WHERE id = $1", [j.driver_id]);
  }
  res.json(jobs);
});`,
  },
  {
    id: "alert-sender",
    title: "AI-written late-delivery alert sender",
    flaws: ["no-idempotency", "swallowed-error"],
    code: `async function sendLateAlert(delivery) {
  try {
    await sms.send(delivery.phone, "Your delivery is running late");
  } catch (err) {
    // ignore
  }
}`,
  },
  {
    id: "pricing-lookup",
    title: "AI-written quote lookup",
    flaws: ["sql-concat"],
    code: `async function quote(zip) {
  const rows = await db.query("SELECT rate FROM zones WHERE zip = '" + zip + "' LIMIT 1");
  return rows[0].rate;
}`,
  },
  {
    id: "clean-cache",
    title: "Reviewed rate cache",
    flaws: [],
    code: `async function rate(zip) {
  const hit = await redis.get("rate:" + zip);
  if (hit) return Number(hit);
  const rows = await db.query("SELECT rate FROM zones WHERE zip = $1 LIMIT 1", [zip]);
  if (!rows.length) throw new Error("unknown zip " + zip);
  await redis.set("rate:" + zip, String(rows[0].rate), { EX: 3600 });
  return rows[0].rate;
}`,
  },
];
