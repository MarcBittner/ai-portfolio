import { buildSchema } from "graphql";
import { ACTORS, type CareService } from "./service.js";
import type { Grades } from "./triage.js";

export const schema = buildSchema(`
  enum Level { red amber green }
  type Grades { nausea: Int! diarrhoea: Int! fatigue: Int! pain: Int! mouthSores: Int! breathlessness: Int! tingling: Int! }
  input GradesInput { nausea: Int! diarrhoea: Int! fatigue: Int! pain: Int! mouthSores: Int! breathlessness: Int! tingling: Int! }
  type Actor { id: ID! name: String! role: String! location: String! where: String! }
  type PatientRef { id: ID! name: String! region: String! }
  type Patient {
    id: ID! name: String! region: String! clinic: String! treatment: String! caregiver: String!
    shareSymptoms: Boolean! shareAppointments: Boolean! nextAppointment: String!
  }
  type Checkin {
    id: Int! patientId: ID! createdAt: String! temperature: Float! grades: Grades! level: Level! reasons: [String!]!
    reviewedAt: String reviewedBy: String reviewNote: String dueAt: String overdue: Boolean!
  }
  type WorkItem {
    id: Int! createdAt: String! temperature: Float! level: Level! reasons: [String!]! dueAt: String overdue: Boolean!
    patient: Patient!
  }
  type Worklist { rows: [WorkItem!]! hidden: Int! }
  type Record { patient: Patient! checkins: [Checkin!]! }
  type Shared { level: Level! reasons: [String!]! createdAt: String! }
  type CaregiverView { caregiver: String! patientName: String! symptoms: Shared nextAppointment: String }
  type AuditRow { id: Int! at: String! actor: String! location: String! patientId: ID! action: String! allowed: Boolean! }
  type Query {
    actors: [Actor!]!
    roster: [PatientRef!]!
    worklist(actor: ID!): Worklist!
    patientView(patient: ID!): Record!
    caregiverView(patient: ID!): CaregiverView!
    audit: [AuditRow!]!
  }
  type Mutation {
    openRecord(actor: ID!, patient: ID!): Record!
    handover(actor: ID!, patient: ID!): String!
    submitCheckin(patient: ID!, temperature: Float!, grades: GradesInput!): Checkin!
    review(actor: ID!, checkin: Int!, note: String!): Boolean!
    setSharing(patient: ID!, symptoms: Boolean!, appointments: Boolean!): Boolean!
    reset: Boolean!
  }
`);

export const root = (service: CareService, reset: () => Promise<void>) => ({
  actors: () => ACTORS,
  roster: () => service.roster(),
  worklist: ({ actor }: { actor: string }) => service.worklist(actor),
  patientView: ({ patient }: { patient: string }) => service.patientView(patient),
  caregiverView: ({ patient }: { patient: string }) => service.caregiverView(patient),
  audit: () => service.audit(),
  openRecord: ({ actor, patient }: { actor: string; patient: string }) => service.record(actor, patient),
  handover: ({ actor, patient }: { actor: string; patient: string }) => service.handover(actor, patient),
  submitCheckin: ({ patient, temperature, grades }: { patient: string; temperature: number; grades: Grades }) =>
    service.submit(patient, temperature, { ...grades }),
  review: ({ actor, checkin, note }: { actor: string; checkin: number; note: string }) => service.review(actor, checkin, note),
  setSharing: ({ patient, symptoms, appointments }: { patient: string; symptoms: boolean; appointments: boolean }) =>
    service.setSharing(patient, symptoms, appointments),
  reset: async () => {
    await reset();
    return true;
  },
});
