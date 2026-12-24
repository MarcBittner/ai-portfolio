import type { Person, Plan, Rules, Work } from "./types";

export const person = (id: string, over: Partial<Person> = {}): Person => ({
  id, team: "Certs", writes: ["pki"], approves: [], onCall: [], away: [], ...over,
});

export const work = (id: string, over: Partial<Work> = {}): Work => ({
  id, title: `Work ${id}`, team: "Certs", area: "pki", kind: "feature", owner: "writer", days: 1, review: 1,
  service: "", after: "", customer: "Bank", delivery: "cloud", importDays: 0, due: "2027-02-10", fixed: false, ...over,
});

export const rules = (over: Partial<Rules> = {}): Rules => ({
  today: "2027-01-11", cuts: ["2027-01-28", "2027-02-25", "2027-03-25"], holidays: [], soakDays: 5, coachingDays: 2,
  handoverDays: 1, floor: 0, services: [{ name: "reads", target: 99.99 }], outages: [], ...over,
});

export const plan = (people: Person[], items: Work[], over: Partial<Rules> = {}): Plan => ({
  people, work: items, rules: rules(over), coaching: [], stopped: [],
});

export const writer = (over: Partial<Person> = {}) => person("writer", over);
export const lead = (over: Partial<Person> = {}) => person("lead", { approves: ["pki"], ...over });
