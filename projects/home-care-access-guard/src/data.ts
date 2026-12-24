export type Agency = { id: string; name: string };
export type Person = { id: string; agencyId: string; name: string; role: "caregiver" | "scheduler"; phone: string };
export type Client = { id: string; agencyId: string; name: string; address: string; doorCode: string; careNote: string };
export type Visit = { id: string; agencyId: string; clientId: string; caregiverId: string; time: string; status: "scheduled" | "called off" };
export type Tables = { agencies: Agency[]; people: Person[]; clients: Client[]; visits: Visit[] };

// Everything here is invented. A fresh copy per request keeps one visitor's call-off away from the next.
export function seed(): Tables {
  const person = (id: string, agencyId: string, name: string, role: Person["role"], phone: string): Person => ({ id, agencyId, name, role, phone });
  const client = (id: string, agencyId: string, name: string, address: string, doorCode: string, careNote: string): Client => ({ id, agencyId, name, address, doorCode, careNote });
  const visit = (id: string, agencyId: string, clientId: string, caregiverId: string, time: string): Visit => ({ id, agencyId, clientId, caregiverId, time, status: "scheduled" });
  return {
    agencies: [
      { id: "maple", name: "Maple Street Home Care" },
      { id: "harbor", name: "Harbor Lights Home Care" },
    ],
    people: [
      person("dana", "maple", "Dana Reyes", "caregiver", "555-0101"),
      person("priya", "maple", "Priya Shah", "caregiver", "555-0102"),
      person("sam", "maple", "Sam Whitfield", "scheduler", "555-0103"),
      person("lee", "harbor", "Lee Moreau", "caregiver", "555-0201"),
    ],
    clients: [
      client("okafor", "maple", "Mr. Okafor", "14 Alder Way", "4821", "Uses a walker. Insulin at lunch."),
      client("lindqvist", "maple", "Mrs. Lindqvist", "9 Birch Court", "7306", "Memory loss. Do not leave the stove on."),
      client("baptiste", "harbor", "Mr. Baptiste", "3 Quay Street", "5599", "Oxygen at night."),
    ],
    visits: [
      visit("v1", "maple", "okafor", "dana", "2:00 pm"),
      visit("v2", "maple", "lindqvist", "priya", "3:30 pm"),
      visit("v3", "harbor", "baptiste", "lee", "1:00 pm"),
    ],
  };
}
