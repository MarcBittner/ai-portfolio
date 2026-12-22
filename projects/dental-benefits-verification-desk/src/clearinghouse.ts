import type { Scenario } from "./scenarios.js";

export class ClearinghouseError extends Error {
  constructor(message: string, readonly retryable: boolean) {
    super(message);
  }
}

/** Simulated clearinghouse. `round` is above 1 once a person asks for a resend, by when the outage has cleared. */
export function send270(s: Scenario, request: string, attempt: number, round: number): string {
  if (s.fault === "timeout-once" && attempt === 1) throw new ClearinghouseError("Payer did not answer within 10 s", true);
  if (s.fault === "outage" && round === 1) throw new ClearinghouseError("Payer gateway returned 503", true);
  const trace = /BHT\*0022\*13\*([^~]+)/.exec(request)?.[1] ?? "";
  const body = ["ST*271*0001*005010X279A1", `BHT*0022*11*${trace}`, `NM1*PR*2*${s.payer.name}*****PI*${s.payer.id}`, ...s.response];
  return [...body, `SE*${body.length + 1}*0001`].join("~\n") + "~";
}
