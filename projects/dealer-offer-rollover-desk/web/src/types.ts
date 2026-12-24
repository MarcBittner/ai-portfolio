export type Numbers = { price: number | null; finance: number | null; lease: number | null };
export type Sheet = Numbers & { priceTerms: string; financeTerms: string; leaseTerms: string };
export type RowState = "Right" | "Ready" | "Held" | "Gone";
export type LiveError = "None" | "TooLow" | "TooHigh" | "FinePrint" | "NotShown";
export type Hold = { code: string; why: string; canApprove: boolean };
export type Row = {
  dealer: string; stock: string; vin: string; year: number; model: string; trim: string;
  state: RowState; error: LiveError; live: Numbers | null; next: Numbers | null;
  holds: Hold[]; takeDown: boolean; reason: string; loss: number; job: "queued" | "sending" | "unconfirmed" | null;
};
export type Dealer = { id: string; name: string; city: string; region: string; mode: string; lastResult: string };
export type Desk = {
  version: number; revision: number; adDate: string; newRevision: boolean; financeTerm: number; leaseTerm: number;
  dealers: Dealer[]; rows: Row[]; events: { at: string; text: string }[];
};
export type Deal = {
  deal: "Price" | "Finance" | "Lease"; amount: number | null;
  programs: { id: string; what: string; use: "Used" | "Beaten" | "NeedsProof" | "DoesNotApply"; why: string }[];
  math: { label: string; amount: string }[];
};
export type Offer = {
  vehicle: { vin: string; msrp: number; price: number; gone: boolean };
  deals: Deal[]; live: Sheet | null; next: Sheet | null; approval: string | null;
};
export type Effect = {
  changed: number; holdsCleared: number; holdsAdded: number; tooLow: number;
  rows: { dealer: string; stock: string; model: string; trim: string; state: RowState; before: Numbers | null; after: Numbers | null; why: string; loss: number }[];
};
export type LineError = { line: number; message: string };
