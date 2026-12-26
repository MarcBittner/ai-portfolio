import type { HouseRules, Lot, Terms, Use } from "./engine";

export interface Offer {
  id: string;
  buyer: string;
  kind: string;
  deadlineWeeks: number;
  asked: Terms;
}

const lot = (l: Partial<Lot> & Pick<Lot, "id" | "collection" | "years" | "articles" | "agreement">): Lot => ({
  access: "subscription", partner: "", partnerShare: 0, partnerConsent: false, thirdPartyFigures: false, subscriptionRevenue: 0, ...l,
});

export const LOTS: Lot[] = [
  lot({ id: "qmr-new", collection: "Quantum Materials Record", years: "2024-2026", articles: 14_200, agreement: "transfer-ai", subscriptionRevenue: 1_400_000 }),
  lot({ id: "qmr-old", collection: "Quantum Materials Record", years: "1998-2023", articles: 88_000, agreement: "transfer", subscriptionRevenue: 3_400_000, thirdPartyFigures: true }),
  lot({ id: "lfl", collection: "Lattice and Field Letters", years: "1998-2026", articles: 52_000, agreement: "transfer", subscriptionRevenue: 2_600_000 }),
  lot({ id: "lfl-oa", collection: "Lattice and Field Letters, open access", years: "2014-2026", articles: 9_600, agreement: "license", access: "cc-by" }),
  lot({ id: "plasma", collection: "Applied Plasma Reports", years: "2010-2026", articles: 21_500, agreement: "transfer-ai", partner: "Orrin Plasma Institute", partnerShare: 40, subscriptionRevenue: 900_000 }),
  lot({ id: "archive", collection: "Scanned back archive", years: "1931-1977", articles: 64_000, agreement: "missing", subscriptionRevenue: 300_000, thirdPartyFigures: true }),
  lot({ id: "flows", collection: "Fluids and Flows Review", years: "2005-2026", articles: 7_800, agreement: "license", subscriptionRevenue: 600_000, thirdPartyFigures: true }),
  lot({ id: "edu", collection: "Physics Teaching Notes", years: "2012-2026", articles: 3_900, agreement: "license", access: "cc-by-nc-nd" }),
  lot({ id: "gov", collection: "Government-authored papers", years: "1998-2026", articles: 5_200, agreement: "none", access: "public-domain" }),
  lot({ id: "abstracts", collection: "Meeting abstracts", years: "1995-2026", articles: 240_000, agreement: "license" }),
];

export const RULES: HouseRules = {
  matrix: {
    "transfer-ai": { research: "yes", rag: "yes", training: "yes", resale: "yes" },
    transfer: { research: "yes", rag: "yes", training: "yes", resale: "ask" },
    license: { research: "yes", rag: "ask", training: "no", resale: "no" },
    missing: { research: "ask", rag: "ask", training: "ask", resale: "no" },
    none: { research: "no", rag: "no", training: "no", resale: "no" },
  },
  rates: { research: 0.2, rag: 0.9, training: 2.5, resale: 1.5, delivery: 0.1 },
  uplift: { anyModel: 1.5, keepCopy: 1.1, exclusive: 1.5, figures: 1.1 },
  loss: { research: 0, training: 0.5, ragLinked: 1, ragOpen: 4, resale: 6 },
  clearance: {
    "transfer-ai": { flat: 0, perArticle: 0, weeks: 0 },
    transfer: { flat: 25_000, perArticle: 0, weeks: 4 },
    license: { flat: 5_000, perArticle: 4, weeks: 30 },
    missing: { flat: 10_000, perArticle: 3, weeks: 26 },
    none: { flat: 0, perArticle: 0, weeks: 0 },
  },
  partner: { flat: 15_000, perArticle: 0, weeks: 8 },
  keepYears: 5,
  setup: 20_000,
  minNet: 50_000,
  minKept: 25,
  require: { nonExclusive: true, namedModel: true, deleteCopy: true, secureCopy: true, usageReports: true, corrections: true },
};

const ask = (ids: string[], uses: Use[]): Terms["scope"] => Object.fromEntries(ids.map((id) => [id, [...uses]]));

export const SAFE: Omit<Terms, "scope" | "fee" | "years"> = {
  clear: [], commercial: true, exclusive: false, anyModel: false, keepCopy: false, bulk: false,
  audit: true, namedHosts: true, usageReports: true, corrections: true, credit: true, figures: false,
};

export const OFFERS: Offer[] = [
  {
    id: "northlight", buyer: "Northlight Models", kind: "Builds large language models", deadlineWeeks: 10,
    asked: {
      ...SAFE, scope: ask(["qmr-new", "qmr-old", "lfl", "lfl-oa", "plasma", "archive", "flows"], ["rag", "training", "resale"]),
      fee: 5_400_000, years: 3, exclusive: true, anyModel: true, keepCopy: true, bulk: true,
      audit: false, namedHosts: false, usageReports: false, corrections: false, credit: false, figures: true,
    },
  },
  {
    id: "quarry", buyer: "Quarry Search", kind: "Answer engine for engineers", deadlineWeeks: 6,
    asked: { ...SAFE, scope: ask(["qmr-new", "qmr-old", "lfl", "gov"], ["rag"]), fee: 390_000, years: 2, usageReports: true, corrections: false, credit: false },
  },
  {
    id: "harrow", buyer: "Harrow Materials", kind: "Industrial research lab", deadlineWeeks: 4,
    asked: { ...SAFE, scope: ask(["qmr-new", "qmr-old"], ["research"]), fee: 145_000, years: 3, bulk: true },
  },
  {
    id: "cinder", buyer: "Cinder Data", kind: "Sells datasets to AI companies", deadlineWeeks: 3,
    asked: {
      ...SAFE, scope: ask(["archive", "flows", "edu", "abstracts"], ["training", "resale"]),
      fee: 1_900_000, years: 2, bulk: true, keepCopy: true, audit: false, usageReports: false, corrections: false,
    },
  },
];
