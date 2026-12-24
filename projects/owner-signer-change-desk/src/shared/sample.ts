import { applyEdit, describeChange, type Edit } from "./edits";
import { blankPerson, BUSINESS, type Application, type Party, type State } from "./model";
import type { Partner } from "./partners";
import { consequences, planFor, proofOf } from "./plan";

const person = (id: string, name: string, more: Partial<Party> = {}): Party => ({ ...blankPerson, id, name, kind: "person", ...more });

const before: Application = {
  business: { legalName: "Larkfield Robotics LLC", type: "LLC", ein: "00-4815162", state: "DE" },
  parties: [
    person("p1", "Ines Falk", { dob: "1984-03-11", tax4: "4410", address: "18 Orchard Lane, Dover, DE", email: "ines@example.com", title: "Managing member" }),
    person("p2", "Tomas Reyd", { dob: "1979-09-02", tax4: "9001", address: "7 Mill Street, Newark, DE", email: "tomas@example.com" }),
    person("p3", "Ben Achter"),
    person("p4", "Dele Marsh", { dob: "1990-12-20", tax4: "2208", address: "52 Harbour Road, Lewes, DE", email: "dele@example.com", title: "Finance lead" }),
    { ...person("p5", "Northlight Holdings"), kind: "company" },
    person("p6", "Priya Vance"),
  ],
  holdings: [
    { owner: "p1", of: BUSINESS, bps: 7000 },
    { owner: "p2", of: BUSINESS, bps: 2400 },
    { owner: "p3", of: BUSINESS, bps: 600 },
    { owner: "p6", of: "p5", bps: 7000 },
    { owner: "p3", of: "p5", bps: 2000 },
    { owner: "p2", of: "p5", bps: 1000 },
  ],
  controlPerson: "p1",
  signers: ["p1", "p4"],
  spread: {},
};

/** The late change: a holding company buys 30% from the majority owner. */
const change: Edit = {
  kind: "holdings",
  of: BUSINESS,
  rows: [{ owner: "p1", bps: 4000 }, { owner: "p5", bps: 3000 }, { owner: "p2", bps: 2400 }, { owner: "p3", bps: 600 }],
  spread: false,
  was: null,
};

export function sampleState(partner: Partner, epoch = "sample", now = Date.now()): State {
  const day = (ago: number) => new Date(now - ago * 86_400_000).toISOString();
  const start: State = { epoch, rev: 1, app: before, proofs: [], attempts: {}, lastChange: null, log: [], submitted: null };
  start.proofs = planFor(start, partner)
    .tasks.filter((t) => t.missing.length === 0)
    .map((t, i) => proofOf(t, day(3), `sample-${i + 1}`));
  const app = applyEdit(before, change);
  const what = describeChange(before, app);
  return {
    ...start,
    app,
    lastChange: { by: "Customer", what, result: consequences(start, app, partner) },
    log: [
      { at: day(1), by: "Customer", text: what.join(". ") },
      { at: day(3), by: "Everyone", text: "All checks passed and all documents were signed" },
    ],
  };
}
