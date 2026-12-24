import { BUSINESS, blankPerson, type Application, type Kind, type Party } from "../src/shared/model";

export const party = (id: string, name: string, kind: Kind = "person", full = false): Party => ({
  ...blankPerson,
  id,
  name,
  kind,
  ...(full ? { dob: "1980-02-03", tax4: "1111", address: `${id} Test Street` } : {}),
});

type Row = [owner: string, of: string, percent: number];
export const app = (parties: Party[], rows: Row[], more: Partial<Application> = {}): Application => ({
  business: { legalName: "Acorn Works LLC", type: "LLC", ein: "00-1234567", state: "DE" },
  parties,
  holdings: rows.map(([owner, of, percent]) => ({ owner, of, bps: Math.round(percent * 100) })),
  controlPerson: null,
  signers: [],
  spread: {},
  ...more,
});
export const B = BUSINESS;
