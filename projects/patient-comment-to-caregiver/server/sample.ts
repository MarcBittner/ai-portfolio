import type { Caregiver, Visit } from "./people.js";

export const sampleVisits: (Visit & { comment: string })[] = [
  {
    id: "v1", unit: "4 West", patient: "Ruth Calloway", room: "412", from: "2027-03-02", to: "2027-03-05",
    comment:
      "Danny made me laugh every single morning, even when I did not want to get up. Maria sat with me until I stopped being scared, and I will never forget her kindness. On Wednesday I was handed the wrong pills, but Priya caught it before I took them. Nobody answered the call bell for almost an hour on Thursday. The physical therapist was so patient after my bypass. I was in room 412, Ruth.",
  },
  {
    id: "v2", unit: "2 East", patient: "Owen Tarrant", room: "207", from: "2027-03-03", to: "2027-03-04",
    comment:
      "Helen was wonderful on the night shift. She explained every step before she did it. My aide was rude to my wife. Thank you to the whole team!",
  },
];

const c = (id: string, name: string, goesBy: string, role: string, ...shifts: [string, "day" | "night"][]): Caregiver => ({
  id, name, goesBy, role, shifts: shifts.map(([visit, shift]) => ({ visit, shift })),
});

export const sampleCaregivers: Caregiver[] = [
  c("daniel", "Daniel Osei", "Danny", "Nursing assistant", ["v1", "day"]),
  c("maria-s", "Maria Santos", "", "Nurse", ["v1", "night"]),
  c("maria-k", "Maria Keane", "", "Nurse", ["v1", "day"], ["v2", "day"]),
  c("priya", "Priya Raman", "", "Nurse", ["v1", "day"]),
  c("tomas", "Tomas Vale", "Tom", "Physical therapist", ["v1", "day"]),
  c("helen", "Helen Brandt", "", "Nurse", ["v2", "night"]),
  c("joel", "Joel Whitcomb", "", "Nursing assistant", ["v2", "day"]),
];
