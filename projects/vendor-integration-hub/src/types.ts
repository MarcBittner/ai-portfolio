export const KINDS = ["kyb", "kyc", "aml", "fraud", "bank"] as const;
export type Kind = (typeof KINDS)[number];

export interface Subject {
  name: string;
  country: string;
  type: "business" | "person";
}

export type Decision = "pass" | "review" | "fail";

export interface Verification {
  kind: Kind;
  vendor: string;
  decision: Decision;
  score: number;
  reasons: string[];
  evidence: { field: string; value: string }[];
  vendorRef: string;
}

export interface VerificationV1 {
  contract: "verification.v1";
  kind: Kind;
  vendor: string;
  decision: Decision;
  score: number;
  reasons: string[];
  vendorRef: string;
}

export interface VerificationV2 extends Omit<VerificationV1, "contract"> {
  contract: "verification.v2";
  band: "low" | "medium" | "high";
  evidence: { field: string; value: string }[];
}

export class RetryableError extends Error {
  readonly retryable = true;
  constructor(message: string, readonly status = 503) {
    super(message);
  }
}

export class PermanentError extends Error {
  readonly retryable = false;
  constructor(message: string, readonly status = 422) {
    super(message);
  }
}

export class BackpressureError extends Error {
  constructor(readonly lag: number, readonly retryAfterMs: number) {
    super(`event bus lag ${lag} is at the high watermark`);
  }
}
