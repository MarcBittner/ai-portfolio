import type { Grades, Level } from "./triage.js";

export type Region = "US" | "UK";

export interface Patient {
  id: string;
  name: string;
  region: Region;
  clinic: string;
  treatment: string;
  caregiver: string;
  shareSymptoms: boolean;
  shareAppointments: boolean;
  nextAppointment: string;
}

export interface Checkin {
  id: number;
  patientId: string;
  createdAt: string;
  temperature: number;
  grades: Grades;
  level: Level;
  reasons: string[];
  reviewedAt: string | null;
  reviewedBy: string | null;
  reviewNote: string | null;
}

export interface AuditRow {
  id: number;
  at: string;
  actor: string;
  location: Region;
  patientId: string;
  action: string;
  allowed: boolean;
}

export interface Store {
  patients(): Promise<Patient[]>;
  patient(id: string): Promise<Patient | undefined>;
  checkins(patientId?: string): Promise<Checkin[]>;
  checkin(id: number): Promise<Checkin | undefined>;
  addCheckin(c: Omit<Checkin, "id">): Promise<Checkin>;
  markReviewed(id: number, by: string, note: string, at: string): Promise<boolean>;
  setSharing(id: string, symptoms: boolean, appointments: boolean): Promise<void>;
  audit(limit: number): Promise<AuditRow[]>;
  addAudit(row: Omit<AuditRow, "id">): Promise<void>;
  reset(patients: Patient[], checkins: Omit<Checkin, "id">[]): Promise<void>;
}

export class MemoryStore implements Store {
  private p: Patient[] = [];
  private c: Checkin[] = [];
  private a: AuditRow[] = [];
  private next = 1;

  async patients() {
    return this.p.map((x) => ({ ...x }));
  }
  async patient(id: string) {
    return (await this.patients()).find((x) => x.id === id);
  }
  async checkins(patientId?: string) {
    return this.c.filter((x) => !patientId || x.patientId === patientId).map((x) => ({ ...x }));
  }
  async checkin(id: number) {
    return (await this.checkins()).find((x) => x.id === id);
  }
  async addCheckin(c: Omit<Checkin, "id">) {
    const row = { ...c, id: this.next++ };
    this.c.push(row);
    return { ...row };
  }
  async markReviewed(id: number, by: string, note: string, at: string) {
    const row = this.c.find((x) => x.id === id && !x.reviewedAt);
    if (!row) return false;
    Object.assign(row, { reviewedAt: at, reviewedBy: by, reviewNote: note });
    return true;
  }
  async setSharing(id: string, symptoms: boolean, appointments: boolean) {
    Object.assign(this.p.find((x) => x.id === id) ?? {}, { shareSymptoms: symptoms, shareAppointments: appointments });
  }
  async audit(limit: number) {
    return this.a.slice(-limit).reverse();
  }
  async addAudit(row: Omit<AuditRow, "id">) {
    this.a.push({ ...row, id: this.a.length + 1 });
  }
  async reset(patients: Patient[], checkins: Omit<Checkin, "id">[]) {
    this.p = patients.map((x) => ({ ...x }));
    this.c = [];
    this.a = [];
    this.next = 1;
    for (const c of checkins) await this.addCheckin(c);
  }
}
