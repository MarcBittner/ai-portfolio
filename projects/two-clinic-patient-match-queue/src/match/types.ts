export interface PatientRecord {
  source: string;
  localId: string;
  given: string;
  middle?: string;
  family: string;
  /** ISO day, YYYY-MM-DD */
  born: string;
  phone?: string;
  street?: string;
  member?: string;
}

export interface VisitRecord {
  source: string;
  visitId: string;
  patientLocalId: string;
  day: string;
  reason: string;
}

export type Canonical =
  | { kind: 'patient'; messageId: string; patient: PatientRecord }
  | { kind: 'visit'; messageId: string; visit: VisitRecord };

/** A message that no retry can fix. */
export class Unreadable extends Error {}
