import type { Verification, VerificationV1, VerificationV2 } from "./types.ts";

export function toV1(v: Verification): VerificationV1 {
  return { contract: "verification.v1", kind: v.kind, vendor: v.vendor, decision: v.decision, score: v.score, reasons: v.reasons, vendorRef: v.vendorRef };
}

export function toV2(v: Verification): VerificationV2 {
  const band = v.score >= 70 ? "high" : v.score >= 30 ? "medium" : "low";
  return { ...toV1(v), contract: "verification.v2", band, evidence: v.evidence };
}

export function isVerification(x: unknown): x is Verification {
  const v = x as Verification;
  return !!v && typeof v.vendor === "string" && ["kyb", "kyc", "aml", "fraud", "bank"].includes(v.kind)
    && ["pass", "review", "fail"].includes(v.decision) && Number.isFinite(v.score) && v.score >= 0 && v.score <= 100
    && Array.isArray(v.reasons) && Array.isArray(v.evidence) && typeof v.vendorRef === "string";
}
