export const SAMPLES = [
  { label: "Clean applicant (auto-approve)", expect: "approve", app: { name: "Aisha Rahman", email: "aisha@example.com", country: "MY", birthYear: 1990, docType: "passport", docExpiry: "2030-05-01", monthlyVolumeUsd: 3000 } },
  { label: "Expired passport, high volume (manual review)", expect: "review", app: { name: "Daniel Lim", email: "daniel@example.com", country: "SG", birthYear: 1985, docType: "passport", docExpiry: "2025-01-01", monthlyVolumeUsd: 40000 } },
  { label: "Watchlist name (manual review)", expect: "review", app: { name: "Viktor PEP", email: "v@example.com", country: "TH", birthYear: 1970, docType: "national-id", docExpiry: "2031-01-01", monthlyVolumeUsd: 5000 } },
  { label: "Sanctioned country (reject)", expect: "reject", app: { name: "Test Person", email: "t@example.com", country: "KP", birthYear: 1980, docType: "passport", docExpiry: "2031-01-01", monthlyVolumeUsd: 100 } },
];
