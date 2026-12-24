import { hasPhrase, words } from "./text";
import type { ClaimCheck, Section } from "./types";

// Diseases and the plain phrases people use for them. A supplement may not claim an effect on any of these.
const DISEASES = [
  "diabetes", "prediabetes", "cancer", "insomnia", "hypertension", "high blood pressure", "blood pressure", "arthritis", "depression",
  "anxiety", "alzheimer", "alzheimers", "dementia", "heart disease", "stroke", "asthma", "osteoporosis", "fatty liver", "cirrhosis",
  "kidney disease", "kidney stones", "gout", "eczema", "psoriasis", "acne", "migraine", "migraines", "ibs", "crohns", "colitis", "obesity",
  "high cholesterol", "cholesterol", "infection", "flu", "covid", "autoimmune", "hypothyroidism", "hashimotos", "pcos", "neuropathy",
  "anemia", "gerd", "acid reflux", "epilepsy"
].map((d) => words(d));
// Not diseases a supplement is barred from naming, but still a reason for a medical reviewer.
const MEDICAL = ["deficiency", "symptoms", "signs of", "insulin resistance", "blood sugar", "dosage", "pregnancy", "medication"];
const PROMISES = ["cure", "cures", "cured", "curing", "reverse", "reverses", "reversed", "reversing", "eliminate", "eliminates", "eradicate", "eradicates", "heal", "heals"];
const EFFECTS = [
  "treat", "treats", "treating", "treatment", "prevent", "prevents", "preventing", "lower", "lowers", "lowering", "reduce", "reduces", "reducing", "fight", "fights",
  "stop", "stops", "relieve", "relieves", "fix", "fixes", "helps with", "remedy", "remedies",
];
const PROOF = ["clinically proven", "scientifically proven", "guaranteed", "miracle", "doctor approved", "fda approved", "no side effects"];
const NEGATIONS = ["no", "not", "never", "cannot", "without", "isn", "doesn", "don", "can"];
const NORMAL = ["normal range", "already normal", "already healthy"];

const SAFER: [string, string][] = [
  ["insomnia", "restful sleep"],
  ["blood pressure", "blood pressure already in the normal range"],
  ["cholesterol", "cholesterol already in the normal range"],
  ["anxiety", "a calm mood"], ["depression", "a balanced mood"], ["arthritis", "joint comfort and mobility"],
  ["osteoporosis", "strong bones"], ["infection", "normal immune function"], ["flu", "normal immune function"],
  ["diabetes", "healthy glucose metabolism"], ["fatty liver", "normal liver function"], ["migraine", "normal nerve function"],
];

/** `text` is what someone plans to publish. `topic` is what the page is about and can never block it. */
export function checkClaims(text: string, topic: string, section: Section): ClaimCheck {
  // "Keto flu" is the trade's name for the first low-carb days, not an infection.
  const t = words(text.replace(/keto flu/gi, "keto start"));
  const find = (list: string[]) => list.filter((p) => hasPhrase(t, words(p)));
  const normal = find(NORMAL).length > 0;
  const diseases = DISEASES.filter((d) => hasPhrase(t, d) && !(normal && ["blood pressure", "cholesterol"].includes(d.join(" ")))).map((d) => d.join(" "));
  const promises = find(PROMISES);
  const effects = find(EFFECTS);
  const proof = find(PROOF);
  const negated = t.some((w, i) => NEGATIONS.includes(w) && (w !== "can" || t[i + 1] === "t")
    && t.slice(i + 1, i + 4).some((x) => promises.includes(x) || effects.includes(x)));
  const reasons: string[] = [];

  if (diseases.length && negated) return { level: "amber", hours: 3, reasons: [`Names ${diseases.join(", ")} next to a denial. A person has to read it.`] };
  if (section === "shop" && diseases.length) reasons.push(`Names a disease (${diseases.join(", ")}) on a page that sells a supplement.`);
  if (section === "learn" && diseases.length && promises.length) reasons.push(`Says “${promises[0]}” about a disease (${diseases.join(", ")}).`);
  if (section === "shop" && proof.length) reasons.push(`"${proof[0]}" needs evidence this page does not show.`);
  if (reasons.length) {
    const normals = [...new Set(SAFER.filter(([d]) => diseases.some((x) => x.includes(d))).map(([, s]) => s))];
    const suggestion = section === "shop" && normals.length ? "Supports " + normals.join(" and ") : undefined;
    return { level: "red", hours: 0, reasons, suggestion };
  }

  if (section === "shop") return { level: "amber", hours: 3, reasons: ["Copy on a page that sells a supplement. Claims review checks the wording and the disclaimer."] };
  const about = words(topic.replace(/keto flu/gi, "keto start") + " ; " + t.join(" "));
  const topics = [...DISEASES, ...MEDICAL.map(words)].filter((d) => hasPhrase(about, d)).map((d) => d.join(" "));
  if (diseases.length || topics.length) return { level: "amber", hours: 3, reasons: [`About ${[...new Set([...diseases, ...topics])].join(", ")}. A medical reviewer signs before it goes live.`] };
  if (proof.length) return { level: "amber", hours: 3, reasons: [`"${proof[0]}" needs a source.`] };
  return { level: "green", hours: 0, reasons: ["No disease named and no claim found."] };
}
