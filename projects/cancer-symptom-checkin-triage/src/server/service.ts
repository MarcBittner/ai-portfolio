import type { Checkin, Patient, Region, Store } from "./store.js";
import { assertReading, TARGET_HOURS, triage, type Grades } from "./triage.js";

export interface Actor {
  id: string;
  name: string;
  role: "nurse" | "engineer";
  location: Region;
  where: string;
}

/** Stand-ins for signed-in staff. The demo has no login, so the caller picks one. */
export const ACTORS: Actor[] = [
  { id: "nurse-us", name: "Dana Ruiz", role: "nurse", location: "US", where: "Florida" },
  { id: "nurse-uk", name: "Priya Shah", role: "nurse", location: "UK", where: "England" },
  { id: "eng-us", name: "Engineer in US hours", role: "engineer", location: "US", where: "Virginia" },
  { id: "eng-uk", name: "Engineer on the UK team", role: "engineer", location: "UK", where: "London" },
];

export function actor(id: string): Actor {
  const a = ACTORS.find((x) => x.id === id);
  if (!a) throw new Error("Unknown staff member.");
  return a;
}

export function decide(a: Actor, region: Region): { allowed: boolean; why: string } {
  if (region === "US" && a.location !== "US") return { allowed: false, why: "US patient data is opened only from inside the US." };
  if (a.role === "nurse" && a.location !== region) return { allowed: false, why: "Nurses see patients of their own clinic." };
  return { allowed: true, why: a.role === "nurse" ? "Own clinic." : "Support access, logged." };
}

const hoursBetween = (from: string, to: number) => (to - Date.parse(from)) / 3_600_000;

export function withClock(c: Checkin, now: number) {
  const target = TARGET_HOURS[c.level];
  const dueAt = target === null ? null : new Date(Date.parse(c.createdAt) + target * 3_600_000).toISOString();
  const missed = Boolean(dueAt && (c.reviewedAt ? Date.parse(c.reviewedAt) : now) > Date.parse(dueAt));
  return { ...c, dueAt, missed, overdue: missed && !c.reviewedAt };
}

const RANK = { red: 0, amber: 1, green: 2 } as const;

export class CareService {
  constructor(private store: Store, private now: () => number = Date.now) {}

  private iso() {
    return new Date(this.now()).toISOString();
  }

  private async need(id: string): Promise<Patient> {
    const p = await this.store.patient(id);
    if (!p) throw new Error("Unknown patient.");
    return p;
  }

  private async open(actorId: string, patientId: string, action: string) {
    const a = actor(actorId);
    const p = await this.need(patientId);
    const d = decide(a, p.region);
    await this.store.addAudit({ at: this.iso(), actor: a.name, location: a.location, patientId, action, allowed: d.allowed });
    if (!d.allowed) throw new Error(`Refused: ${d.why}`);
    return { a, p };
  }

  async worklist(actorId: string) {
    const a = actor(actorId);
    const patients = await this.store.patients();
    const visible = new Map(patients.filter((p) => decide(a, p.region).allowed).map((p) => [p.id, p]));
    const rows = (await this.store.checkins())
      .filter((c) => !c.reviewedAt && visible.has(c.patientId))
      .map((c) => ({ ...withClock(c, this.now()), patient: visible.get(c.patientId)! }))
      .sort((x, y) => RANK[x.level] - RANK[y.level] || x.createdAt.localeCompare(y.createdAt));
    return { rows, hidden: patients.length - visible.size };
  }

  async record(actorId: string, patientId: string) {
    const { p } = await this.open(actorId, patientId, "open record");
    const checkins = (await this.store.checkins(patientId)).map((c) => withClock(c, this.now())).reverse();
    return { patient: p, checkins };
  }

  async review(actorId: string, checkinId: number, note: string) {
    const c = await this.store.checkin(checkinId);
    if (!c) throw new Error("Unknown check-in.");
    const { a } = await this.open(actorId, c.patientId, "review check-in");
    if (a.role !== "nurse") throw new Error("Only a nurse can close a check-in.");
    const text = note.trim();
    if (text.length > 300) throw new Error("Keep the note under 300 characters.");
    if (c.level === "red" && text.length < 10) throw new Error("A red check-in needs a note saying what was done.");
    if (!(await this.store.markReviewed(checkinId, a.name, text, this.iso()))) throw new Error("This check-in was already reviewed.");
    return true;
  }

  /** A note for colleagues who may not see the record: references and timings only. */
  async handover(actorId: string, patientId: string) {
    const { a, p } = await this.open(actorId, patientId, "write handover");
    const rows = await this.store.checkins(patientId);
    const last = rows.at(-1);
    if (!last) throw new Error("No check-ins to hand over.");
    const c = withClock(last, this.now());
    const waited = hoursBetween(c.createdAt, c.reviewedAt ? Date.parse(c.reviewedAt) : this.now());
    return [
      `Handover from ${a.name} (${a.where})`,
      `Record: ${p.region} patient ${p.id}, check-in #${c.id}`,
      `Triage level: ${c.level}`,
      c.reviewedAt ? `Reviewed after ${waited.toFixed(1)} h` : `Not reviewed, waiting ${waited.toFixed(1)} h`,
      `Review target: ${c.missed ? "missed" : c.dueAt ? (c.reviewedAt ? "met" : "still open") : "none"}`,
      `No name, symptom or reading is in this note. Open the record${p.region === "US" ? " from inside the US" : ""} to see them.`,
    ].join("\n");
  }

  async patientView(patientId: string) {
    const patient = await this.need(patientId);
    const checkins = (await this.store.checkins(patientId)).map((c) => withClock(c, this.now())).reverse();
    return { patient, checkins: checkins.slice(0, 5) };
  }

  async caregiverView(patientId: string) {
    const p = await this.need(patientId);
    const last = (await this.store.checkins(patientId)).at(-1);
    return {
      caregiver: p.caregiver,
      patientName: p.name,
      symptoms: p.shareSymptoms && last ? { level: last.level, reasons: last.reasons, createdAt: last.createdAt } : null,
      nextAppointment: p.shareAppointments ? p.nextAppointment : null,
    };
  }

  async submit(patientId: string, temperature: number, grades: Grades) {
    await this.need(patientId);
    assertReading(temperature, grades);
    const previous = (await this.store.checkins(patientId)).at(-1)?.grades;
    const temp = Math.round(temperature * 10) / 10;
    const row = await this.store.addCheckin({
      patientId, createdAt: this.iso(), temperature: temp, grades, ...triage(temp, grades, previous),
      reviewedAt: null, reviewedBy: null, reviewNote: null,
    });
    return withClock(row, this.now());
  }

  async setSharing(patientId: string, symptoms: boolean, appointments: boolean) {
    await this.need(patientId);
    await this.store.setSharing(patientId, symptoms, appointments);
    return true;
  }

  async roster() {
    return (await this.store.patients()).map((p) => ({ id: p.id, name: p.name, region: p.region }));
  }

  audit() {
    return this.store.audit(25);
  }
}
