export type Id = "vouchers" | "grants";

export interface Mapping { source: string; target: string; rule: string }

export interface Interface {
  id: Id;
  name: string;
  source: string;
  target: string;
  dateField: "AccountingDate";
  amountField: "InvoiceAmount" | "EnteredDr";
  mappings: Mapping[];
  checks: string[];
}

export const INTERFACES: Interface[] = [
  {
    id: "vouchers",
    name: "Travel vouchers to Payables invoices",
    source: "Travel system XML file, daily",
    target: "Fusion Payables invoice import",
    dateField: "AccountingDate",
    amountField: "InvoiceAmount",
    mappings: [
      { source: "VoucherNumber", target: "InvoiceNumber", rule: "Prefix TRV-" },
      { source: "Traveler/PayeeId", target: "SupplierId", rule: "Trim; must exist in supplier master" },
      { source: "Total", target: "InvoiceAmount", rule: "Number" },
      { source: "ApprovedOn", target: "AccountingDate", rule: "Must fall in an open period" },
      { source: "@component", target: "Account segments", rule: "Component crosswalk" },
    ],
    checks: ["Payee exists in the supplier master", "Accounting date is in an open period", "Component has a fund and cost center mapping", "Record was not posted before"],
  },
  {
    id: "grants",
    name: "Grant disbursements to General Ledger",
    source: "Grants system XML file, daily",
    target: "Fusion General Ledger journal import",
    dateField: "AccountingDate",
    amountField: "EnteredDr",
    mappings: [
      { source: "@id", target: "Reference", rule: "Idempotency key with the file id" },
      { source: "Ussgl", target: "UssglAccount", rule: "Copy" },
      { source: "Amount", target: "EnteredDr", rule: "Number" },
      { source: "Date", target: "AccountingDate", rule: "Must fall in an open period" },
      { source: "Component", target: "Account segments", rule: "Component crosswalk" },
    ],
    checks: ["Accounting date is in an open period", "Component has a fund and cost center mapping", "Record was not posted before"],
  },
];
