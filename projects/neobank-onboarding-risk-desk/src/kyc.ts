import type { Application, Assessment, Decision } from "./domain";

const SANCTIONED = new Set(["IR", "KP", "SY", "CU"]);
const ELEVATED = new Set(["NG", "PK", "MM", "AF"]);
const WATCHLIST = ["viktor pep", "dmitri test-pep"];
const DISPOSABLE = ["mailinator.com", "tempmail.io", "10minutemail.com"];

export function assess(a: Application, today = new Date("2026-12-20")): Assessment {
  const reasons: string[] = [];
  let score = 0;
  const country = a.country.toUpperCase();
  const age = today.getUTCFullYear() - a.birthYear;

  if (SANCTIONED.has(country)) return { score: 100, decision: "reject", reasons: [`Sanctioned jurisdiction (${country}); cannot onboard.`] };
  if (age < 18) return { score: 100, decision: "reject", reasons: [`Applicant is ${age}; minimum age is 18.`] };

  if (new Date(a.docExpiry) < today) {
    score += 40;
    reasons.push(`${a.docType} expired ${a.docExpiry}; a fresh scan is needed.`);
  }
  if (WATCHLIST.some((w) => a.name.toLowerCase().includes(w))) {
    score += 45;
    reasons.push("Name matches a politically-exposed-person watchlist entry.");
  }
  if (ELEVATED.has(country)) {
    score += 25;
    reasons.push(`Elevated-risk jurisdiction (${country}).`);
  }
  if (DISPOSABLE.some((d) => a.email.toLowerCase().endsWith("@" + d))) {
    score += 20;
    reasons.push("Disposable email domain.");
  }
  if (a.monthlyVolumeUsd > 20000) {
    score += 20;
    reasons.push(`Declared monthly volume $${a.monthlyVolumeUsd.toLocaleString("en-US")} is above the $20,000 auto-approval ceiling.`);
  }
  const decision: Decision = score >= 70 ? "reject" : score >= 30 ? "review" : "approve";
  if (!reasons.length) reasons.push("No risk signals; identity and volume within auto-approval policy.");
  return { score: Math.min(score, 100), decision, reasons };
}

export function validateApplication(b: any): Application | string {
  const s = (v: unknown, max = 120) => (typeof v === "string" && v.trim().length > 0 && v.length <= max ? v.trim() : null);
  const name = s(b?.name);
  const email = s(b?.email);
  const country = s(b?.country, 2);
  const docExpiry = s(b?.docExpiry, 10);
  if (!name) return "name is required";
  if (!email || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return "a valid email is required";
  if (!country || country.length !== 2) return "country must be a 2-letter code";
  if (!["passport", "national-id", "driving-licence"].includes(b.docType)) return "unknown document type";
  if (!docExpiry || Number.isNaN(Date.parse(docExpiry))) return "docExpiry must be YYYY-MM-DD";
  const birthYear = Number(b.birthYear);
  if (!Number.isInteger(birthYear) || birthYear < 1900 || birthYear > 2026) return "birthYear is out of range";
  const monthlyVolumeUsd = Number(b.monthlyVolumeUsd);
  if (!Number.isFinite(monthlyVolumeUsd) || monthlyVolumeUsd < 0 || monthlyVolumeUsd > 1e7) return "monthlyVolumeUsd is out of range";
  return { name, email, country: country.toUpperCase(), birthYear, docType: b.docType, docExpiry, monthlyVolumeUsd };
}
