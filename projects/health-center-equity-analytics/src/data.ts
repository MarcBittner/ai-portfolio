export const SITES = ["Eastside", "Riverbend", "Harbor"] as const;
export const RACES = ["Hispanic/Latino", "Black/African American", "White", "Asian", "Other/Multiracial", "Unreported"] as const;
export const LANGUAGES = ["English", "Spanish", "Vietnamese", "Other"] as const;
export const INSURANCE = ["Medicaid", "Medicare", "Uninsured", "Commercial"] as const;
export const AGE_BANDS = ["18-44", "45-64", "65+"] as const;
export const SEXES = ["Female", "Male"] as const;

export interface Patient {
  id: string;
  site: string;
  race_ethnicity: string;
  language: string;
  insurance: string;
  sex: string;
  age: number;
  age_band: string;
  diabetes: boolean;
  a1c_poor: boolean;
  hypertension: boolean;
  bp_controlled: boolean;
  cervical_screened: boolean;
  colorectal_screened: boolean;
}

function rng(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function pick<T>(r: () => number, items: readonly T[], weights: number[]): T {
  const total = weights.reduce((s, w) => s + w, 0);
  let x = r() * total;
  for (let i = 0; i < items.length; i++) {
    x -= weights[i];
    if (x < 0) return items[i];
  }
  return items[items.length - 1];
}

const clamp = (p: number) => Math.min(0.97, Math.max(0.03, p));

// Disparities are built in on purpose so the stratified views have something to find.
export function generate(n = 2400, seed = 20260101): Patient[] {
  const r = rng(seed);
  const out: Patient[] = [];
  for (let i = 0; i < n; i++) {
    const site = pick(r, SITES, [0.45, 0.33, 0.22]);
    const race = pick(r, RACES, site === "Harbor" ? [0.3, 0.12, 0.2, 0.28, 0.07, 0.03] : [0.38, 0.2, 0.25, 0.08, 0.06, 0.03]);
    const language = pick(r, LANGUAGES, race === "Hispanic/Latino" ? [0.35, 0.62, 0.01, 0.02] : race === "Asian" ? [0.4, 0, 0.45, 0.15] : [0.93, 0.02, 0.01, 0.04]);
    const insurance = pick(r, INSURANCE, language === "English" ? [0.52, 0.2, 0.14, 0.14] : [0.5, 0.08, 0.38, 0.04]);
    const sex = pick(r, SEXES, [0.58, 0.42]);
    const age = Math.min(88, 18 + Math.floor(Math.pow(r(), 0.85) * 72));
    const age_band = age < 45 ? "18-44" : age < 65 ? "45-64" : "65+";
    const unins = insurance === "Uninsured" ? 1 : 0;
    const spanish = language === "Spanish" ? 1 : 0;
    const black = race === "Black/African American" ? 1 : 0;
    const diabetes = r() < clamp(0.07 + age / 600 + (race === "Hispanic/Latino" ? 0.05 : 0));
    const hypertension = r() < clamp(0.1 + age / 220 + black * 0.1);
    out.push({
      id: "P" + String(i + 1).padStart(5, "0"),
      site, race_ethnicity: race, language, insurance, sex, age, age_band,
      diabetes,
      a1c_poor: diabetes && r() < clamp(0.24 + black * 0.1 + unins * 0.14 + spanish * 0.06 + (site === "Riverbend" ? 0.05 : 0)),
      hypertension,
      bp_controlled: hypertension && r() < clamp(0.66 - black * 0.1 - unins * 0.12 - spanish * 0.1 + (insurance === "Commercial" ? 0.06 : 0)),
      cervical_screened: r() < clamp(0.68 - unins * 0.2 - spanish * 0.08 + (site === "Harbor" ? 0.05 : 0)),
      colorectal_screened: r() < clamp(0.5 - unins * 0.16 - (language === "Vietnamese" ? 0.14 : 0) + (age >= 65 ? 0.1 : 0)),
    });
  }
  return out;
}

export const PATIENTS: Patient[] = generate();
