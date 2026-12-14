import type { PayerResponse } from "./domain.js";

export class PayerError extends Error {
  constructor(message: string, readonly retryable: boolean, readonly retryAfterMs = 0) {
    super(message);
  }
}

/** The worker process dying mid-check: nothing is written, the lease has to expire. */
export class WorkerCrash extends Error {}

type Fault = "none" | "timeout-twice" | "rate-limit-once" | "outage" | "bad-member-id" | "crash-once";

export type Visit = {
  ref: string;
  patient: string;
  payer: string;
  hoursAway: number;
  fault: Fault;
  response: PayerResponse;
};

const ok = (note: string, over: Partial<PayerResponse> = {}): PayerResponse => ({
  active: true,
  dentalCovered: true,
  visitsUsed: 1,
  visitLimit: null,
  referralOnFile: false,
  priorAuthOnFile: false,
  note,
  ...over,
});

// All patients and payers are invented.
export const VISITS: Visit[] = [
  { ref: "V-1001", patient: "A. Rivera", payer: "Northwind Health", hoursAway: 18, fault: "none",
    response: ok("Preventive cleaning and exam are covered at 100%. No referral required.") },
  { ref: "V-1002", patient: "B. Okafor", payer: "Cascade Mutual", hoursAway: 19, fault: "timeout-twice",
    response: ok("Covered at 80% in network. Up to 12 visits per calendar year.", { visitLimit: 12, visitsUsed: 3 }) },
  { ref: "V-1003", patient: "C. Haddad", payer: "Blue Harbor", hoursAway: 20, fault: "none",
    response: ok("Periodontal scaling is covered. A referral from the general dentist is required before the first visit. Limit of 6 visits per plan year.", { visitLimit: 6 }) },
  { ref: "V-1004", patient: "D. Lindqvist", payer: "Prairie Care", hoursAway: 21, fault: "outage",
    response: ok("Basic restorative is covered. No prior authorization needed.") },
  { ref: "V-1005", patient: "E. Moreau", payer: "Northwind Health", hoursAway: 22, fault: "crash-once",
    response: ok("Covered preventive service. No referral or prior authorization needed.") },
  { ref: "V-1006", patient: "F. Tanaka", payer: "Summit Plan", hoursAway: 23, fault: "none",
    response: ok("Plan terminated at the end of last month.", { active: false }) },
  { ref: "V-1007", patient: "G. Alvarez", payer: "Cascade Mutual", hoursAway: 24, fault: "rate-limit-once",
    response: ok("Orthodontic consult has a specialist copay. Referral is not required.") },
  { ref: "V-1008", patient: "H. Brennan", payer: "Blue Harbor", hoursAway: 25, fault: "none",
    response: ok("Members are limited to six visits per calendar year for periodontal care.", { visitsUsed: 6, visitLimit: 6 }) },
  { ref: "V-1009", patient: "I. Novak", payer: "Summit Plan", hoursAway: 26, fault: "bad-member-id",
    response: ok("") },
  { ref: "V-1010", patient: "J. Osei", payer: "Prairie Care", hoursAway: 27, fault: "none",
    response: ok("Crowns need prior authorization after the third visit; submit before scheduling.", { visitsUsed: 3 }) },
];

/** Simulated clearinghouse. `round` is above 1 after a person asks for a retry, by when the outage has cleared. */
export function callPayer(ref: string, attempt: number, round: number): PayerResponse {
  const v = VISITS.find((x) => x.ref === ref);
  if (!v) throw new PayerError("Unknown visit", false);
  if (v.fault === "timeout-twice" && attempt <= 2) throw new PayerError("Payer timed out after 10 s", true);
  if (v.fault === "rate-limit-once" && attempt === 1) throw new PayerError("Payer returned 429, retry after 3 s", true, 3000);
  if (v.fault === "outage" && round === 1) throw new PayerError("Payer returned 503", true);
  if (v.fault === "bad-member-id") throw new PayerError("Payer rejected the member ID (AAA 72)", false);
  if (v.fault === "crash-once" && attempt === 1) throw new WorkerCrash("worker killed mid-check");
  return v.response;
}
