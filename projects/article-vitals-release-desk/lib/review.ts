export type Change = {
  lcpCostMs: number;
  reservesAdHeight: boolean;
  adsAfterLeadImage: boolean;
  consentBeforeBidding: boolean;
  cacheSeconds: number;
  secretInDiff: boolean;
  aiWritten: boolean;
  humanReviewer: string;
  hasTest: boolean;
};

export const PROPOSED: Change = {
  lcpCostMs: 420,
  reservesAdHeight: false,
  adsAfterLeadImage: true,
  consentBeforeBidding: false,
  cacheSeconds: 0,
  secretInDiff: false,
  aiWritten: true,
  humanReviewer: "",
  hasTest: false,
};

export type Check = { area: string; rule: string; pass: boolean };

export function review(c: Change): Check[] {
  return [
    { area: "Performance", rule: "Adds no more than 100 ms to the largest paint", pass: c.lcpCostMs <= 100 },
    { area: "Performance", rule: "Ad code loads after the lead image", pass: c.adsAfterLeadImage },
    { area: "Revenue", rule: "Ad slot keeps its height before the ad arrives", pass: c.reservesAdHeight },
    { area: "Privacy", rule: "No bid request before the reader's consent choice", pass: c.consentBeforeBidding },
    { area: "Caching", rule: "Article page is cached at the edge for at least 60 s", pass: c.cacheSeconds >= 60 },
    { area: "Security", rule: "No key or token in the diff", pass: !c.secretInDiff },
    { area: "AI-written code", rule: "A named engineer read it", pass: !c.aiWritten || c.humanReviewer.trim() !== "" },
    { area: "AI-written code", rule: "A test covers the change", pass: !c.aiWritten || c.hasTest },
  ];
}

export const approvable = (c: Change) => review(c).every((check) => check.pass);

export function fixed(c: Change): Change {
  return { ...c, lcpCostMs: 60, adsAfterLeadImage: true, reservesAdHeight: true, consentBeforeBidding: true, cacheSeconds: 120, hasTest: true };
}
