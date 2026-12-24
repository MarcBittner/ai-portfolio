import type { Kind, Policy, Role, Src } from "./types";

export const DEFAULT_POLICY: Policy = {
  asOf: "2026-03-09",
  payDate: "2026-03-19",
  owners: { name: "payroll", division: "sheet", type: "sheet", start: "payroll", pay: "payroll" },
  payTolerance: 500,
  startTolerance: 7,
  superRate: 12,
  holdPercent: 10,
  peopleMinutes: 150,
  payrollMinutes: 120,
  partnerMinutes: {},
  minutes: { SAME: 15, TWICE: 40, LEFT: 10, GHOST: 30, NOPAY: 25, TYPE: 45, PAY: 30, START: 20, DIVISION: 5 },
  holdMinutes: 20,
};

export const ANSWERS_BY: Record<Kind, Role> = {
  SAME: "people", TWICE: "payroll", LEFT: "partner", GHOST: "people", NOPAY: "people", TYPE: "people", PAY: "payroll", START: "people", DIVISION: "partner",
};
/** Until these are answered nobody knows whether the person works here, so paying them by hand is no way round the question. */
export const WORKS_HERE: ReadonlySet<string> = new Set<Kind>(["LEFT", "GHOST", "NOPAY"]);
export const ROLE_NAME: Record<Role, string> = { people: "People coordinator", payroll: "Payroll officer", partner: "Ops partner" };
export const SRC_NAME: Record<Src, string> = { sheet: "HR sheet", payroll: "Payroll", ledger: "Contractor ledger", logins: "Logins" };

export const KIND_NAME: Record<Kind, string> = {
  SAME: "One person or two?", TWICE: "Paid twice", LEFT: "Left, or still here?", GHOST: "Paid, unknown to HR", NOPAY: "Nobody pays them",
  TYPE: "Employee or contractor?", PAY: "Pay differs", START: "Start date differs", DIVISION: "No division",
};

/** The broken hand-over behind each kind of question, and the change that stops new ones. */
export const CAUSE: Record<Kind, { broken: string; fix: string }> = {
  SAME: { broken: "No shared person number, so systems are matched by name", fix: "Issue one person number from the HRIS and store it in payroll, the ledger and the login directory" },
  TWICE: { broken: "Joining payroll does not close the contractor's purchase order", fix: "An HRIS change from contractor to employee closes the purchase order" },
  LEFT: { broken: "A leaver is told to one team, not to all of them", fix: "One leaver form in the HRIS ends pay, purchase order and login on the same date" },
  GHOST: { broken: "Payroll can add someone HR has never seen", fix: "Payroll accepts new people from the HRIS only" },
  NOPAY: { broken: "A new starter reaches the HR sheet and not payroll", fix: "A signed contract in the HRIS creates the payroll record" },
  TYPE: { broken: "The contract type is typed by hand in each system", fix: "The HRIS holds the contract type and the others read it" },
  PAY: { broken: "Pay changes are agreed by email and typed in twice", fix: "A pay change is approved once in the HRIS and sent to payroll" },
  START: { broken: "Start dates are typed again from the contract", fix: "Payroll reads the start date from the HRIS" },
  DIVISION: { broken: "Someone is set up without a division", fix: "The division is a required field when a person is added" },
};
