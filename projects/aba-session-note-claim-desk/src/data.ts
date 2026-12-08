import { Client, Code, Cred, Scenario } from "./types";

export const CODES: Code[] = ["97153", "97155", "97156", "97151"];
export const CODE_INFO: Record<Code, { name: string; rateCents: number }> = {
  "97153": { name: "Direct therapy by a technician", rateCents: 1450 },
  "97155": { name: "Supervisor adjusts the program with the child", rateCents: 2400 },
  "97156": { name: "Caregiver guidance", rateCents: 2100 },
  "97151": { name: "Assessment", rateCents: 2900 },
};
export const ALLOWED: Record<Cred, Code[]> = { RBT: ["97153"], BCBA: ["97153", "97155", "97156", "97151"] };

export const CLIENTS: Client[] = [
  { id: "c-orion", name: "Orion (age 6)", authPeriod: "Oct 1 - Dec 31", limits: { "97153": 480, "97155": 40, "97156": 24, "97151": 8 }, used: { "97153": 100, "97155": 6, "97156": 4, "97151": 0 } },
  { id: "c-juniper", name: "Juniper (age 4)", authPeriod: "Oct 1 - Dec 31", limits: { "97153": 240, "97155": 20, "97156": 12, "97151": 0 }, used: { "97153": 228, "97155": 10, "97156": 3, "97151": 0 } },
  { id: "c-wren", name: "Wren (age 3)", authPeriod: "Nov 15 - Feb 14", limits: { "97153": 100, "97155": 10, "97156": 8, "97151": 0 }, used: { "97153": 0, "97155": 0, "97156": 0, "97151": 0 } },
];

export const SCENARIOS: Scenario[] = [
  { id: "clean-day", title: "Technician day, clean notes", clientId: "c-orion", provider: { name: "Technician A", cred: "RBT" }, date: "2026-11-03",
    story: "Every line uses a phrase the rules know. Lunch, driving and note-writing are not billable; the rest is direct therapy, summed per code before units are counted.",
    note: "08:30-08:45 Drive to client home\n08:45-11:45 DTT and natural environment teaching, 1:1 session on mands and imitation\n11:45-12:15 Lunch break\n12:15-14:00 Social skills group with peers, behavior reduction plan followed\n14:00-14:20 Session notes and data entry" },
  { id: "messy-day", title: "Technician day, messy notes, near the limit", clientId: "c-juniper", provider: { name: "Technician B", cred: "RBT" }, date: "2026-11-04",
    story: "Two lines are written the way people really write them. Rules hold them, the model proposes a code, you confirm. One line is parent guidance, which a technician cannot bill, and the child has only 12 direct units left in this authorization.",
    note: "09:00-10:00 Skill acquisition targets, DTT\n10:00-10:45 Worked on mands and tacts with tablet reinforcers\n10:45-11:00 Snack break\n11:00-11:30 Went over sleep schedule with mom, gave handout\n11:30-14:00 Behavior reduction, ABA session, 1:1" },
  { id: "overlap", title: "Two lines claim the same hour", clientId: "c-wren", provider: { name: "Supervisor C", cred: "BCBA" }, date: "2026-11-05",
    story: "Parent training and direct therapy overlap by 15 minutes. Code finds it and refuses to submit until the times are fixed. Edit a time in the note box and run again.",
    note: "09:00-10:00 Parent training on reinforcement schedules\n09:45-10:30 Direct therapy with the child\n10:30-11:15 Protocol modification with client, feeding program" },
  { id: "bcba-day", title: "Supervisor day with an assessment nobody authorized", clientId: "c-wren", provider: { name: "Supervisor C", cred: "BCBA" }, date: "2026-11-06",
    story: "A parent-training line written over lunch is ambiguous. The assessment line is coded correctly but the authorization has no assessment units, so code denies the units instead of the claim bouncing later.",
    note: "09:00-10:00 Parent training on reinforcement schedules\n10:00-10:45 Protocol modification with client, feeding program\n10:45-11:30 Functional behavior assessment, caregiver interview\n12:00-12:30 Parent training over lunch, goals for next month" },
];
