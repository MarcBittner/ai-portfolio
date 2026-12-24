// All people, agencies, rates and rules here are invented.
export type Service = "community-habilitation" | "respite" | "supported-living";
export const SERVICES: Record<Service, { code: string; name: string; rateCents: number }> = {
  "community-habilitation": { code: "CH", name: "Community habilitation", rateCents: 912 },
  respite: { code: "RS", name: "Respite", rateCents: 648 },
  "supported-living": { code: "SL", name: "Supported living", rateCents: 781 },
};

export interface Person { id: string; name: string; initials: string; home: string; planSites: string[] }
export interface Staff { id: string; name: string }

export interface Visit {
  id: string; personId: string; staffId: string; date: string;
  service: Service | null; start: string | null; end: string | null;
  location: string | null; milesFromHome: number | null;
  note: string; awayReason?: string;
}

export type RecordKind = "schedule" | "attestation" | "note-saved" | "plan-site" | "authorization";
export interface Evidence { id: string; visitId: string; kind: RecordKind; text: string; value: string }

export const PEOPLE: Person[] = [
  { id: "p1", name: "Dana Whitlock", initials: "D.W.", home: "Home, Alder Street", planSites: ["Millbrook Public Library", "Eastside Rec Center"] },
  { id: "p2", name: "Marcus Hale", initials: "M.H.", home: "Home, Quarry Road", planSites: ["Greenway Food Pantry"] },
  { id: "p3", name: "Priya Raman", initials: "P.R.", home: "Home, Linden Court", planSites: [] },
  { id: "p4", name: "Theo Brandt", initials: "T.B.", home: "Home, Foundry Lane", planSites: ["Millbrook Public Library"] },
  { id: "p5", name: "Ana Sorel", initials: "A.S.", home: "Home, Cedar Way", planSites: [] },
];

export const STAFF: Staff[] = [
  { id: "s1", name: "Jordan Pike" }, { id: "s2", name: "Lena Ortiz" }, { id: "s3", name: "Sam Achterberg" },
];

/** Units of 15 minutes left on each person's authorization before this week's claims. */
export const AUTH_UNITS: Record<string, number> = { p1: 200, p2: 160, p3: 120, p4: 96, p5: 10 };

const v = (id: string, personId: string, staffId: string, date: string, service: Service | null, start: string | null, end: string | null, location: string | null, milesFromHome: number | null, note: string, awayReason?: string): Visit =>
  ({ id, personId, staffId, date, service, start, end, location, milesFromHome, note, awayReason });

export const VISITS: Visit[] = [
  v("V-101", "p1", "s1", "2026-12-14", "community-habilitation", "09:00", "12:00", "Home, Alder Street", 0, "Practiced the bus route and made a shopping list."),
  v("V-102", "p2", "s2", "2026-12-14", "community-habilitation", "09:30", "12:00", "Greenway Food Pantry", 2.1, "Sorted donations with a partner for two hours.", "Community site on the plan"),
  v("V-103", "p3", "s3", "2026-12-14", "supported-living", "08:00", "11:00", "Home, Linden Court", 0, "Breakfast, medication reminder, laundry."),
  v("V-104", "p4", "s1", "2026-12-15", "community-habilitation", "13:00", null, "Home, Foundry Lane", 0, "Cooked dinner together. Left when family arrived."),
  v("V-105", "p1", "s2", "2026-12-15", "community-habilitation", "10:00", "12:30", "Millbrook Public Library", 1.2, "Returned books and used the self checkout."),
  v("V-106", "p2", "s3", "2026-12-15", "supported-living", "14:00", "17:00", null, null, "Budget review and phone bill."),
  v("V-107", "p3", "s1", "2026-12-16", "supported-living", "09:00", "11:30", "Home, Linden Court", 0, "Meal planning."),
  v("V-108", "p4", "s1", "2026-12-16", "community-habilitation", "11:00", "13:00", "Home, Foundry Lane", 0, "Job application practice."),
  v("V-109", "p5", "s2", "2026-12-16", "respite", "16:00", "20:00", "Home, Cedar Way", 0, "Evening respite while family was out."),
  v("V-110", "p2", "s3", "2026-12-17", "respite", "09:00", "11:00", "Greenway Food Pantry", 2.1, "Weekly pantry shift.", "Community site on the plan"),
  v("V-111", "p3", "s2", "2026-12-17", "supported-living", "13:00", null, "Home, Linden Court", 0, "Cleaning routine."),
  v("V-112", "p1", "s1", "2026-12-17", "community-habilitation", "09:00", "10:45", "Eastside Rec Center", 0.8, "Swim class check-in and locker routine.", "Community site on the plan"),
];

const e = (id: string, visitId: string, kind: RecordKind, value: string, text: string): Evidence => ({ id, visitId, kind, value, text });

export const EVIDENCE: Evidence[] = [
  e("E-1", "V-104", "attestation", "16:00", "Signed staff attestation, 2026-12-15: visit ended 16:00, app closed before clock-out."),
  e("E-2", "V-104", "note-saved", "15:58", "Visit note saved on the staff tablet at 15:58."),
  e("E-3", "V-104", "schedule", "community-habilitation", "Schedule: 13:00 to 16:00, community habilitation."),
  e("E-4", "V-105", "plan-site", "Millbrook Public Library", "Service plan lists Millbrook Public Library as an approved community site."),
  e("E-5", "V-106", "schedule", "supported-living", "Schedule: 14:00 to 17:00, supported living. No location was captured."),
  e("E-6", "V-109", "authorization", "10", "Authorization: 10 units of respite remain."),
  e("E-7", "V-110", "schedule", "community-habilitation", "Schedule: 09:00 to 11:00, community habilitation at the pantry."),
  e("E-8", "V-110", "plan-site", "Greenway Food Pantry", "Service plan: pantry shift is a community habilitation goal."),
  e("E-9", "V-111", "schedule", "supported-living", "Schedule: 13:00 to 15:00, supported living."),
];
