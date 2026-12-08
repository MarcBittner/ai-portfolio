import { AGE_BANDS, INSURANCE, LANGUAGES, RACES, SEXES, SITES } from "./data";
import { DIMENSIONS, Dimension, MEASURE_IDS, MeasureId, Spec } from "./measures";

export const VALUES: Record<Dimension, readonly string[]> = {
  race_ethnicity: RACES, language: LANGUAGES, insurance: INSURANCE, site: SITES, age_band: AGE_BANDS, sex: SEXES,
};

const PATIENT_LEVEL: [RegExp, string][] = [
  [/\bmrn\b|\bmedical record\b|\bssn\b|social security/i, "identifier"],
  [/\b(19|20)\d{2}-\d{2}-\d{2}\b|\b\d{1,2}\/\d{1,2}\/\d{2,4}\b/, "date of birth or visit date"],
  [/\b(list|show|name|give me)\b[^.?]*\b(patients|people|individuals)\b/i, "a patient list"],
  [/\b(for|of|about)\s+(patient|mr\.?|mrs\.?|ms\.?|dr\.?)\s+[A-Z][a-z]+/, "a named patient"],
  [/\b[A-Z][a-z]+ [A-Z][a-z]+'s\b/, "a named patient"],
  [/\bP\d{5}\b/, "a patient id"],
];

export function guard(question: string): string | null {
  for (const [re, what] of PATIENT_LEVEL) if (re.test(question)) return `This tool answers aggregate questions only; the question asks for ${what}.`;
  return null;
}

const MEASURE_WORDS: [RegExp, MeasureId][] = [
  [/a1c|diabet|glucose|blood sugar|sugar control/i, "diabetes_a1c_poor_control"],
  [/blood pressure|hypertens|\bbp\b/i, "blood_pressure_control"],
  [/cervical|\bpap\b/i, "cervical_cancer_screening"],
  [/colorectal|colon|\bcrc\b/i, "colorectal_cancer_screening"],
];

const BY_WORDS: [RegExp, Dimension][] = [
  [/\b(by|across|per|between)\s+(race|ethnic)/i, "race_ethnicity"],
  [/\b(by|across|per|between)\s+(preferred\s+)?language/i, "language"],
  [/\b(by|across|per|between)\s+(insurance|payer|coverage)/i, "insurance"],
  [/\b(by|across|per|between)\s+(site|clinic|location)/i, "site"],
  [/\b(by|across|per|between)\s+age/i, "age_band"],
  [/\b(by|across|per|between)\s+(sex|gender)/i, "sex"],
];

const FILTER_WORDS: [RegExp, Dimension, string][] = [
  [/spanish[- ]speak|speak(s|ing)? spanish/i, "language", "Spanish"],
  [/vietnamese[- ]speak|speak(s|ing)? vietnamese/i, "language", "Vietnamese"],
  [/\buninsured\b/i, "insurance", "Uninsured"],
  [/\bmedicaid\b/i, "insurance", "Medicaid"],
  [/\bmedicare\b/i, "insurance", "Medicare"],
  [/\bat (the )?eastside|eastside (clinic|site)/i, "site", "Eastside"],
  [/\bat (the )?riverbend|riverbend (clinic|site)/i, "site", "Riverbend"],
  [/\bat (the )?harbor|harbor (clinic|site)/i, "site", "Harbor"],
  [/\b(black|african american) (patients|adults)\b/i, "race_ethnicity", "Black/African American"],
  [/\b(latino|latina|hispanic) (patients|adults)\b/i, "race_ethnicity", "Hispanic/Latino"],
  [/\bseniors?\b|\b65\+|\bolder adults\b/i, "age_band", "65+"],
];

export interface Parsed { spec: Spec | null; missing: string }

export function ruleParse(question: string): Parsed {
  const measure = MEASURE_WORDS.find(([re]) => re.test(question))?.[1];
  if (!measure) return { spec: null, missing: "no measure recognised" };
  const by = BY_WORDS.find(([re]) => re.test(question))?.[1] ?? "none";
  const filters: Spec["filters"] = {};
  for (const [re, dim, val] of FILTER_WORDS) if (re.test(question) && dim !== by) filters[dim] = val;
  return { spec: { measure, by, filters }, missing: "" };
}

export function validate(raw: unknown): { spec: Spec | null; error: string } {
  if (!raw || typeof raw !== "object") return { spec: null, error: "not a JSON object" };
  const o = raw as Record<string, unknown>;
  if (typeof o.measure !== "string" || !(MEASURE_IDS as string[]).includes(o.measure)) return { spec: null, error: `unknown measure ${JSON.stringify(o.measure)}` };
  const by = o.by ?? "none";
  if (by !== "none" && !(DIMENSIONS as readonly string[]).includes(by as string)) return { spec: null, error: `unknown grouping ${JSON.stringify(by)}` };
  const filters: Spec["filters"] = {};
  const f = o.filters ?? {};
  if (typeof f !== "object" || Array.isArray(f)) return { spec: null, error: "filters must be an object" };
  for (const [k, v] of Object.entries(f as Record<string, unknown>)) {
    if (!(DIMENSIONS as readonly string[]).includes(k)) return { spec: null, error: `unknown filter ${k}` };
    if (typeof v !== "string" || !VALUES[k as Dimension].includes(v)) return { spec: null, error: `filter ${k} has no value ${JSON.stringify(v)}` };
    if (k === by) return { spec: null, error: `cannot group and filter by ${k}` };
    filters[k as Dimension] = v;
  }
  return { spec: { measure: o.measure as MeasureId, by: by as Spec["by"], filters }, error: "" };
}

export function extractJson(text: string): unknown {
  const start = text.indexOf("{");
  const end = text.lastIndexOf("}");
  if (start < 0 || end <= start) throw new Error("no JSON object in the reply");
  return JSON.parse(text.slice(start, end + 1));
}

export const PARSE_SYSTEM =
  "You turn a question about community health center quality measures into JSON. Reply with one JSON object only, no prose.\n" +
  `measure is one of: ${MEASURE_IDS.join(", ")}.\n` +
  `by is "none" or one of: ${DIMENSIONS.join(", ")}.\n` +
  Object.entries(VALUES).map(([d, v]) => `${d} values: ${v.join(", ")}`).join("\n") +
  "\nUse by for 'broken down by X'. Use filters for 'among X patients'. Never use the same dimension in by and filters.\n" +
  'Example: "Cervical screening for Medicaid patients by site" -> {"measure":"cervical_cancer_screening","by":"site","filters":{"insurance":"Medicaid"}}\n' +
  'Example: "Colorectal screening by language" -> {"measure":"colorectal_cancer_screening","by":"language","filters":{}}';
