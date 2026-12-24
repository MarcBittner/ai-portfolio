/** A small export in the accepted format: one change delivered twice, one overwritten by an older one, one old phone. */
export const EXAMPLE = {
  asOf: "2027-05-03",
  weddings: [
    {
      id: "w1", couple: "Ames & Birk", date: "2027-06-19",
      parties: [{ id: "p1", updateTime: "2027-04-30T10:05:00.000000Z", name: "Dunn party", rsvp: "yes", seats: 3, meal: "Fish" }],
      phones: [{ owner: "Phone of a parent", app: "5.8", lastSeen: "2027-03-01" }],
    },
    {
      id: "w2", couple: "Cato & Dole", date: "2027-05-22",
      parties: [{ id: "p1", updateTime: "2027-04-30T11:09:00.000000Z", name: "Eze party", rsvp: "no", seats: 0, meal: "Beef" }],
      phones: [],
    },
  ],
  events: [
    { id: "e1", wedding: "w1", party: "p1", op: "set", updateTime: "2027-04-30T10:00:00.000000Z", before: null, after: { name: "Dunn party", rsvp: "yes", seats: 2, meal: "Fish" } },
    { id: "e2", wedding: "w1", party: "p1", op: "set", updateTime: "2027-04-30T10:05:00.000000Z", before: { name: "Dunn party", rsvp: "yes", seats: 2, meal: "Fish" }, after: { name: "Dunn party", rsvp: "yes", seats: 3, meal: "Fish" } },
    { id: "e2", wedding: "w1", party: "p1", op: "set", updateTime: "2027-04-30T10:05:00.000000Z", before: { name: "Dunn party", rsvp: "yes", seats: 2, meal: "Fish" }, after: { name: "Dunn party", rsvp: "yes", seats: 3, meal: "Fish" } },
    { id: "e3", wedding: "w2", party: "p1", op: "set", updateTime: "2027-04-30T11:09:00.000000Z", before: { name: "Eze party", rsvp: "yes", seats: 2, meal: "Beef" }, after: { name: "Eze party", rsvp: "no", seats: 0, meal: "Beef" } },
    { id: "e4", wedding: "w2", party: "p1", op: "set", updateTime: "2027-04-30T11:02:00.000000Z", before: null, after: { name: "Eze party", rsvp: "yes", seats: 2, meal: "Beef" } },
  ],
};
