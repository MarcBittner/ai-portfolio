import type { Event, Permission, Person, World } from "./model.js";

const permissions: Permission[] = [
  { id: "db.read", system: "database", label: "Read customer records", impact: 2 },
  { id: "db.bank", system: "database", label: "Read bank account numbers", impact: 4 },
  { id: "db.write", system: "database", label: "Change ledger rows", impact: 5 },
  { id: "db.export", system: "database", label: "Export whole tables", impact: 4 },
  { id: "cloud.logs", system: "cloud", label: "Read server logs", impact: 1 },
  { id: "cloud.deploy", system: "cloud", label: "Deploy services", impact: 3 },
  { id: "cloud.secrets", system: "cloud", label: "Read production secrets", impact: 5 },
  { id: "cloud.iam", system: "cloud", label: "Change who has access", impact: 5 },
  { id: "admin.view", system: "admin", label: "Look up a customer", impact: 1 },
  { id: "admin.reset", system: "admin", label: "Reset a customer login", impact: 4 },
  { id: "admin.payout", system: "admin", label: "Change a payout bank account", impact: 5 },
  { id: "pay.view", system: "payments", label: "View payments", impact: 1 },
  { id: "pay.refund", system: "payments", label: "Send a refund", impact: 3 },
  { id: "pay.release", system: "payments", label: "Release a held transfer", impact: 5 },
];

const people: Person[] = [
  { id: "ada", name: "Ada Okafor", role: "Backend engineer" },
  { id: "ben", name: "Ben Ruiz", role: "Backend engineer" },
  { id: "cy", name: "Cy Lindgren", role: "Product engineer" },
  { id: "dee", name: "Dee Park", role: "Platform engineer" },
  { id: "eli", name: "Eli Moss", role: "Support" },
  { id: "fay", name: "Fay Nwosu", role: "Support" },
  { id: "gus", name: "Gus Varga", role: "Finance operations" },
  { id: "hal", name: "Hal Ito", role: "Fraud review" },
  { id: "kit", name: "Kit Doyle", role: "Contractor, left on day 48", left: 48 },
  { id: "shared", name: "dbadmin (shared login)", role: "Shared password", shared: true },
];

const eng = ["db.read", "db.bank", "db.write", "db.export", "cloud.logs", "cloud.deploy", "cloud.secrets", "cloud.iam", "admin.view", "admin.reset", "admin.payout"];
const support = ["db.read", "db.bank", "db.export", "admin.view", "admin.reset", "admin.payout", "pay.view", "pay.refund", "pay.release"];

const grants: Record<string, string[]> = {
  ada: eng,
  ben: eng,
  cy: eng,
  dee: [...eng, "pay.view"],
  eli: support,
  fay: support,
  gus: ["db.read", "db.bank", "db.write", "db.export", "admin.view", "admin.payout", "pay.view", "pay.refund", "pay.release"],
  hal: ["db.read", "db.bank", "db.export", "admin.view", "admin.reset", "pay.view", "pay.release"],
  kit: ["db.read", "db.bank", "db.export", "cloud.logs", "cloud.secrets"],
  shared: ["db.read", "db.bank", "db.write", "db.export"],
};

// [person, permission, every N days, hour, description]
const routines: [string, string, number, number, string][] = [
  ["ada", "cloud.logs", 1, 10, "Read API error logs"],
  ["ada", "cloud.deploy", 3, 14, "Deployed the ledger service"],
  ["ada", "db.read", 2, 11, "Looked up a failed invoice sync"],
  ["ben", "cloud.logs", 2, 9, "Read job worker logs"],
  ["ben", "cloud.deploy", 4, 15, "Deployed the bank feed importer"],
  ["ben", "db.read", 3, 16, "Checked a duplicate transaction"],
  ["cy", "cloud.logs", 3, 13, "Read web app logs"],
  ["cy", "cloud.deploy", 2, 11, "Deployed the web app"],
  ["cy", "admin.view", 5, 10, "Reproduced a customer bug report"],
  ["dee", "cloud.logs", 1, 8, "Reviewed platform alerts"],
  ["dee", "cloud.deploy", 5, 10, "Deployed infrastructure changes"],
  ["dee", "cloud.iam", 12, 11, "Added access for a new hire"],
  ["dee", "cloud.secrets", 15, 15, "Rotated an API key"],
  ["eli", "admin.view", 1, 9, "Opened a support ticket's account"],
  ["eli", "admin.reset", 4, 11, "Reset a locked-out rancher's login"],
  ["eli", "pay.view", 2, 14, "Checked where a payment was"],
  ["fay", "admin.view", 1, 13, "Opened a support ticket's account"],
  ["fay", "admin.reset", 6, 10, "Reset a locked-out grower's login"],
  ["fay", "pay.refund", 9, 15, "Refunded a duplicate card charge"],
  ["gus", "pay.view", 1, 9, "Matched the day's settlements"],
  ["gus", "db.read", 3, 10, "Reconciled ledger totals"],
  ["gus", "admin.payout", 11, 14, "Updated a verified payout account"],
  ["gus", "pay.refund", 14, 16, "Refunded a returned deposit"],
  ["hal", "admin.view", 1, 10, "Reviewed a flagged signup"],
  ["hal", "db.bank", 2, 11, "Compared bank details on a flagged transfer"],
  ["hal", "pay.release", 3, 15, "Released a held transfer after review"],
  ["kit", "db.read", 4, 12, "Migration check"],
  ["hal", "db.export", 35, 14, "Pulled the fraud loss report"],
];

const oneOffs: Event[] = [
  { day: 16, hour: 3, person: "ben", perm: "db.write", what: "Repaired stuck ledger entries during an outage", ticket: "INC-12" },
  { day: 43, hour: 11, person: "eli", perm: "pay.release", what: "Covered fraud review during leave", ticket: "OPS-88" },
  { day: 52, hour: 2, person: "kit", perm: "db.export", what: "Exported the bank accounts table", rows: 18400 },
  { day: 57, hour: 23, person: "shared", perm: "db.write", what: "Edited ledger rows from the shared login" },
  { day: 68, hour: 2, person: "ada", perm: "db.write", what: "Reversed a double-posted batch during an outage", ticket: "INC-19" },
  { day: 74, hour: 14, person: "gus", perm: "db.export", what: "Quarter-end export for the accountants", rows: 9200, ticket: "FIN-31" },
  { day: 77, hour: 1, person: "fay", perm: "admin.payout", what: "Changed a payout account at 1 am" },
  { day: 81, hour: 3, person: "kit", perm: "cloud.secrets", what: "Read the payments API key" },
  { day: 86, hour: 10, person: "cy", perm: "cloud.secrets", what: "Checked a webhook signing secret", ticket: "ENG-402" },
];

export function buildWorld(days = 90): World {
  const events: Event[] = [...oneOffs];
  routines.forEach(([person, perm, every, hour, what], i) => {
    const left = people.find((p) => p.id === person)?.left ?? days;
    for (let day = 1 + (i % every); day <= Math.min(days, left); day += every) {
      events.push({ day, hour, person, perm, what });
    }
  });
  events.sort((a, b) => a.day - b.day || a.hour - b.hour || a.person.localeCompare(b.person));
  return {
    systems: [
      { id: "database", label: "Production database" },
      { id: "cloud", label: "Cloud console" },
      { id: "admin", label: "Support admin tool" },
      { id: "payments", label: "Payments dashboard" },
    ],
    permissions,
    people,
    grants,
    events,
  };
}
