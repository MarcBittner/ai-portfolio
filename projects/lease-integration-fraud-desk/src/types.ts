export type Doc = {
  kind: "paystub" | "bank_statement" | "id";
  hash: string;
  tool: string;
  created: string;
  modified: string;
  gross?: number;
  deductions?: number;
  net?: number;
};

export type Canonical = {
  source: string;
  externalId: string;
  property: string;
  unit: string;
  applicant: string;
  email: string;
  monthlyIncome: number;
  docs: Doc[];
};

export class FeedError extends Error {
  constructor(public source: string, message: string) {
    super(message);
  }
}
