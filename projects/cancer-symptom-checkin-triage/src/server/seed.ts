import type { Checkin, Patient, Store } from "./store.js";
import { SYMPTOMS, triage, type Grades } from "./triage.js";

export const grades = (g: Partial<Grades> = {}): Grades =>
  Object.fromEntries(SYMPTOMS.map((s) => [s, g[s] ?? 0])) as Grades;

/** Every person, clinic and reading here is invented. */
export function seedData(now = Date.now()): { patients: Patient[]; checkins: Omit<Checkin, "id">[] } {
  const ago = (hours: number) => new Date(now - hours * 3_600_000).toISOString();
  const ahead = (days: number) => new Date(Math.floor(now / 86_400_000 + days) * 86_400_000 + 14 * 3_600_000).toISOString();
  const p = (id: string, name: string, region: "US" | "UK", treatment: string, caregiver: string, shareSymptoms = true): Patient => ({
    id, name, region, treatment, caregiver, shareSymptoms, shareAppointments: true,
    clinic: region === "US" ? "Gulf Coast Infusion Center, Florida" : "Riverside Oncology Unit, England",
    nextAppointment: ahead(2 + Number(id.slice(1))),
  });
  const patients = [
    p("P1", "Maria Ellison", "US", "Chemotherapy, cycle 3, day 9", "Jon Ellison (husband)"),
    p("P2", "Harold Nwosu", "US", "Chemotherapy, cycle 1, day 4", "Ada Nwosu (daughter)"),
    p("P3", "Celeste Moreau", "US", "Immunotherapy, cycle 5, day 12", "Luc Moreau (brother)", false),
    p("P4", "Owen Pritchard", "UK", "Chemotherapy, cycle 2, day 8", "Bethan Pritchard (wife)"),
    p("P5", "Farida Haque", "UK", "Radiotherapy, week 4", "Sami Haque (son)"),
  ];
  const checkins: Omit<Checkin, "id">[] = [];
  const add = (patientId: string, hours: number, temperature: number, g: Partial<Grades>, reviewedBy?: string) => {
    const previous = checkins.filter((c) => c.patientId === patientId).at(-1)?.grades;
    const full = grades(g);
    checkins.push({
      patientId, createdAt: ago(hours), temperature, grades: full, ...triage(temperature, full, previous),
      reviewedAt: reviewedBy ? ago(hours - 0.5) : null,
      reviewedBy: reviewedBy ?? null,
      reviewNote: reviewedBy ? "Seen. No change to the plan." : null,
    });
  };
  add("P1", 170, 36.7, { fatigue: 1 }, "Dana Ruiz");
  add("P1", 3, 38.4, { fatigue: 2, nausea: 1 });
  add("P2", 48, 36.6, { nausea: 1 }, "Dana Ruiz");
  add("P2", 5, 36.9, { nausea: 2, diarrhoea: 1 });
  add("P3", 96, 36.5, {}, "Dana Ruiz");
  add("P3", 20, 36.8, { fatigue: 1 });
  add("P4", 72, 36.6, { tingling: 1 }, "Priya Shah");
  add("P4", 0.4, 37.0, { breathlessness: 2, pain: 1 });
  add("P5", 30, 36.4, { mouthSores: 1 }, "Priya Shah");
  add("P5", 7, 36.6, { mouthSores: 2, pain: 2 });
  checkins.sort((a, b) => a.createdAt.localeCompare(b.createdAt));
  return { patients, checkins };
}

export async function seed(store: Store, now = Date.now()) {
  const data = seedData(now);
  await store.reset(data.patients, data.checkins);
}
