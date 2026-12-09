export type Outcome = 'Approve' | 'ApproveWithConditions' | 'Decline' | 'Refer';
export type Verdict = 'Pass' | 'Refer' | 'Fail';
export type ExceptionKind = 'PullFailure' | 'DataConflict' | 'PolicyReferral' | 'DeclineOverride';
export type PullStatus = 'Ok' | 'Failed' | 'TimedOut' | 'CircuitOpen';
export type ReviewStatus = 'Open' | 'InfoRequested' | 'AwaitingSecondReview' | 'Approved' | 'Declined';
export type ReviewActionKind = 'Approve' | 'Decline' | 'RequestInfo';

export interface SubmitRequest {
  applicantName: string;
  ssn: string;
  loanAmountCents: number;
  termMonths: number;
  collateralValueCents: number;
  statedMonthlyIncomeCents: number;
}
export interface Preset { id: string; label: string; description: string; application: SubmitRequest; }
export interface ReasonCode { code: string; text: string; }
export interface Config {
  store: string;
  demo: boolean;
  leaseSeconds: number;
  reviewers: string[];
  reasonCodes: ReasonCode[];
  presets: Preset[];
}

export interface RuleDefinition {
  id: string;
  name: string;
  metric: string;
  direction: 'AtLeast' | 'AtMost';
  declineBound: number | null;
  referBound: number | null;
  conditionBound: number | null;
  condition: string | null;
  reasonCode: string;
  rank: number;
}
export interface RiskTier { name: string; minScore: number; aprMinBps: number; aprMaxBps: number; }
export interface RuleSet { version: number; effectiveFrom: string; rules: RuleDefinition[]; tiers: RiskTier[]; }
export interface Rules { current: RuleSet; versions: { version: number; effectiveFrom: string }[]; }

export interface LoanRequest {
  loanAmountCents: number;
  termMonths: number;
  collateralValueCents: number;
  statedMonthlyIncomeCents: number;
}
export interface RuleInputs extends LoanRequest {
  creditScore: number | null;
  tradelineCount: number | null;
  derogatoryCount: number | null;
  bankruptcyCount: number | null;
  monthlyDebtCents: number | null;
  verifiedMonthlyIncomeCents: number | null;
  employmentMonths: number | null;
  identity: 'Mismatch' | 'Partial' | 'Match' | null;
  fraudAlertCount: number | null;
}
export interface PullResult { source: string; status: PullStatus; attempts: number; durationMs: number; detail: string | null; }
export interface RuleOutcome {
  ruleId: string;
  name: string;
  verdict: Verdict;
  observed: number | null;
  limit: number | null;
  reasonCode: string | null;
}
export interface DecisionResult {
  outcome: Outcome;
  riskTier: string | null;
  aprMinBps: number | null;
  aprMaxBps: number | null;
  monthlyPaymentCents: number;
  rules: RuleOutcome[];
  adverseActionReasons: string[];
  conditions: string[];
  exception: ExceptionKind | null;
  unavailableSources: string[];
}
export interface DecisionRecord {
  inputs: RuleInputs;
  pulls: PullResult[];
  ruleSetVersion: number;
  result: DecisionResult;
  decidedAt: string;
}

export interface ReviewView {
  id: number;
  applicationId: number;
  kind: ExceptionKind;
  status: ReviewStatus;
  requiresSecondReviewer: boolean;
  reasons: string[];
  createdAt: string;
  slaDueAt: string;
  claimedBy: string | null;
  leaseExpiresAt: string | null;
  firstReviewer: string | null;
  resolvedBy: string | null;
  resolvedAt: string | null;
  reasonCodes: string[];
  version: number;
  applicantName: string;
  loanAmountCents: number;
  claimed: boolean;
  overdue: boolean;
}
export interface AuditEntry {
  id: number;
  at: string;
  applicationId: number;
  caseId: number | null;
  actor: string;
  action: string;
  detail: string;
}
export interface ApplicationSummary {
  id: number;
  applicantName: string;
  loanAmountCents: number;
  systemOutcome: Outcome;
  finalOutcome: Outcome | null;
  submittedAt: string;
}
export interface ApplicationDetail {
  id: number;
  applicantName: string;
  ssnLast4: string;
  submittedAt: string;
  loan: LoanRequest;
  decision: DecisionRecord;
  finalOutcome: Outcome | null;
  review: ReviewView | null;
  audit: AuditEntry[];
}
export interface SubmitResponse { application: ApplicationDetail; duplicate: boolean; }
export interface ReplayResponse { matches: boolean; ruleSetVersion: number; recorded: DecisionResult; replayed: DecisionResult; }
export interface ProviderSettings { source: string; outage: boolean; failNext: number; latencyMs: number; }
