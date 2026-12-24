export interface Partner {
  id: string;
  name: string;
  /** The partner's own word for the account, used in the customer's form. */
  product: string;
  ownerThresholdBps: number;
  checkReuseDays: number;
  agreementVersion: string;
  oldFormCloses: string;
}

/** One codebase, one entry per partner build. Colors sit in style.css under the same id. */
export const PARTNERS: Partner[] = [
  {
    id: "juniper",
    name: "Juniper Till",
    product: "Business investing account",
    ownerThresholdBps: 2500,
    checkReuseDays: 90,
    agreementVersion: "2026-04",
    oldFormCloses: "2027-01-29",
  },
  {
    id: "quayside",
    name: "Quayside Ledger",
    product: "Company reserve account",
    ownerThresholdBps: 1000,
    checkReuseDays: 30,
    agreementVersion: "2027-01",
    oldFormCloses: "2027-01-22",
  },
];

export const partnerOf = (id: string) => PARTNERS.find((partner) => partner.id === id);

/** The sample data is dated, so the sample has its own today. */
export const TODAY = "2027-01-12";
