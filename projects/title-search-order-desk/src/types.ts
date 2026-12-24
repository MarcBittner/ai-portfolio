export type Scenario =
  | "clean"
  | "slow-tax"
  | "open-mortgage"
  | "bad-payload"
  | "duplicate-callback"
  | "silent-recorder"
  | "lender-rejects";

export type Vendor = "recorder" | "tax" | "courts";

export interface OrderInput {
  id: string;
  fileNo: string;
  address: string;
  county: string;
  state: string;
  parcel: string;
  seller: string;
  buyer: string;
  lender: string;
  closingDate: string;
  scenario: Scenario;
}

export interface Exception {
  code: "OPEN_MORTGAGE" | "TAX_DELINQUENT" | "JUDGMENT_LIEN";
  text: string;
}

export interface Decision {
  action: "clear" | "resend" | "cancel";
  note: string;
}

export interface WorkflowView {
  status: string;
  waitingFor: "" | "recorder" | "examiner" | "resend";
}
