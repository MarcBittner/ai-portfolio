import { readByRules } from "./request";
import type { Ask, Category, Patient, Visit } from "./rules";

export const APPS = { sleep: "Sleep app", menopause: "Menopause app", alcohol: "Drink-less app" } as const;
export type App = keyof typeof APPS;

export const SAMPLES: Record<App, { program: string; message: string }> = {
  sleep: {
    program: "Wind-down program",
    message:
      "After each visit, please post the diagnosis, the medication and the next appointment to our server. We want to show them on the home screen. If a sleeping pill is prescribed, the app has to pause the wind-down program. The sleep tracker should take over the goal the doctor sets. Send a push when the visit notes are ready. Marketing would like the insomnia score for offers.",
  },
  menopause: {
    program: "Symptom coaching",
    message:
      "Our coaches need the full visit summary so they can adjust the coaching. Show the medication and the dose on the patient's home screen. Remind the patient of the next appointment with a push. The hot flash tracker should switch to the doctor's target. We also need the symptom score in the monthly dashboard.",
  },
  alcohol: {
    program: "Drink-less course",
    message:
      "Send us the diagnosis and the questionnaire score. When someone gets a prescription, the course has to change to the medication track. The drink tracker should start with the goal from the visit. Show the next appointment on the home screen.",
  },
};

export const sampleAsks = (app: App): Ask[] => readByRules(SAMPLES[app].message).map((w) => ({ ...w, road: "post" as const }));

const DAY = 86_400_000;
const V: Category = "visits", C: Category = "conditions", M: Category = "medications", P: Category = "plan", S: Category = "substance";
type Row = { name: string; categories: Category[]; ends?: number; substance?: boolean; unsigned?: boolean; next: number } & Pick<Visit, "care_path" | "diagnosis" | "medication" | "dose" | "score" | "tracker.goal" | "note" | "action">;

const ROWS: Record<App, Row[]> = {
  sleep: [
    { name: "Ana R.", categories: [V, C, M, P], next: 14, care_path: "Trouble falling asleep", diagnosis: "Chronic insomnia", medication: "Doxepin", dose: "3 mg at bedtime", score: "17 of 28", "tracker.goal": "In bed 23:30, up 06:30", note: "Sleeps five hours. Tired at work.", action: "pause" },
    { name: "Ben T.", categories: [V], next: 28, care_path: "Early waking", diagnosis: "Early waking insomnia", medication: null, dose: null, score: "12 of 28", "tracker.goal": "In bed 23:00, up 06:00", note: "Wakes at four. No medication wanted.", action: "continue" },
    { name: "Chloe M.", categories: [V, C, M, P], unsigned: true, next: 7, care_path: "Trouble falling asleep", diagnosis: "Chronic insomnia", medication: "Doxepin", dose: "3 mg at bedtime", score: "19 of 28", "tracker.goal": "In bed 00:00, up 07:00", note: "Draft. Check for snoring.", action: "pause" },
    { name: "Dev S.", categories: [], next: 21, care_path: "Night shifts", diagnosis: "Shift work sleep disorder", medication: "Melatonin", dose: "2 mg before day sleep", score: "15 of 28", "tracker.goal": "In bed 08:30, up 15:00", note: "Rotating nights.", action: "pause" },
    { name: "Elif K.", categories: [V, C, M, P], ends: -3, next: 10, care_path: "Trouble falling asleep", diagnosis: "Chronic insomnia", medication: "Doxepin", dose: "6 mg at bedtime", score: "21 of 28", "tracker.goal": "In bed 23:45, up 06:45", note: "Better on the higher dose.", action: "pause" },
    { name: "Frank O.", categories: [V, C, M, P], substance: true, next: 5, care_path: "Coming off sleeping pills", diagnosis: "Sleeping pill dependence", medication: "Zolpidem taper", dose: "5 mg, then 2.5 mg", score: "22 of 28", "tracker.goal": "In bed 23:30, up 06:00", note: "Takes more than prescribed.", action: "pause" },
    { name: "Grace L.", categories: [V, C, M, P], next: 30, care_path: "Trouble falling asleep", diagnosis: "Short-term insomnia", medication: null, dose: null, score: "10 of 28", "tracker.goal": "In bed 22:45, up 06:15", note: "New baby at home. Coaching is enough.", action: "continue" },
    { name: "Hugo B.", categories: [V, M, P], next: 14, care_path: "Trouble staying asleep", diagnosis: "Chronic insomnia", medication: "Doxepin", dose: "3 mg at bedtime", score: "18 of 28", "tracker.goal": "In bed 23:15, up 06:15", note: "Asked to keep the diagnosis out of the app.", action: "pause" },
  ],
  menopause: [
    { name: "Irma V.", categories: [V, C, M, P], next: 42, care_path: "Hot flashes", diagnosis: "Perimenopause", medication: "Estradiol patch", dose: "0.05 mg a day", score: "24 of 44", "tracker.goal": "Fewer than 4 hot flashes a day", note: "Mother had breast cancer at 71.", action: "lighter_week" },
    { name: "Jana P.", categories: [V, P], next: 28, care_path: "Night sweats", diagnosis: "Menopause", medication: "Fezolinetant", dose: "45 mg once a day", score: "19 of 44", "tracker.goal": "Fewer than 2 night wakings", note: "Liver tests before the next visit.", action: "keep_plan" },
    { name: "Kim D.", categories: [], next: 21, care_path: "Mood changes", diagnosis: "Perimenopause", medication: null, dose: null, score: "28 of 44", "tracker.goal": "Walk 20 minutes a day", note: "Partner moved out in May.", action: "keep_plan" },
    { name: "Lena W.", categories: [V, C, M, P], unsigned: true, next: 14, care_path: "Hot flashes", diagnosis: "Menopause", medication: "Estradiol patch", dose: "0.025 mg a day", score: "21 of 44", "tracker.goal": "Fewer than 5 hot flashes a day", note: "Draft.", action: "lighter_week" },
    { name: "Mara H.", categories: [V, C, M, P], ends: -12, next: 60, care_path: "Yearly review", diagnosis: "Menopause", medication: "Estradiol patch", dose: "0.05 mg a day", score: "9 of 44", "tracker.goal": "Fewer than 2 hot flashes a day", note: "Doing well.", action: "keep_plan" },
  ],
  alcohol: [
    { name: "Nils F.", categories: [V, C, M, P, S], substance: true, next: 14, care_path: "Wants to drink less", diagnosis: "Alcohol use disorder, mild", medication: "Naltrexone", dose: "50 mg once a day", score: "AUDIT 16", "tracker.goal": "4 dry days a week", note: "Drinks alone in the evening.", action: "medication_track" },
    { name: "Olga C.", categories: [V, C, M, P], substance: true, next: 7, care_path: "Wants to stop drinking", diagnosis: "Alcohol use disorder, moderate", medication: "Naltrexone", dose: "50 mg once a day", score: "AUDIT 22", "tracker.goal": "7 dry days a week", note: "Employer does not know.", action: "medication_track" },
    { name: "Pete J.", categories: [V, P, S], substance: true, next: 28, care_path: "Wants to drink less", diagnosis: "Risky drinking", medication: null, dose: null, score: "AUDIT 11", "tracker.goal": "3 dry days a week", note: "Weekend drinking.", action: "standard_track" },
    { name: "Rosa N.", categories: [], substance: true, next: 21, care_path: "Wants to drink less", diagnosis: "Risky drinking", medication: null, dose: null, score: "AUDIT 9", "tracker.goal": "5 dry days a week", note: "Asked who can see this.", action: "standard_track" },
  ],
};

export function samplePatients(app: App, now: Date): Patient[] {
  return ROWS[app].map((r) => ({
    id: `${app}-${r.name.split(" ")[0].toLowerCase()}`,
    name: r.name,
    signedAt: r.categories.length ? new Date(now.getTime() - 60 * DAY).toISOString() : null,
    expiresAt: r.categories.length ? new Date(now.getTime() + (r.ends ?? 300) * DAY).toISOString() : null,
    withdrawnAt: null,
    categories: r.categories,
    substanceVisit: !!r.substance,
    doctorSigned: !r.unsigned,
    visit: {
      visit_status: "Visit is done",
      care_path: r.care_path,
      diagnosis: r.diagnosis,
      medication: r.medication,
      dose: r.dose,
      next_visit: new Date(now.getTime() + r.next * DAY).toISOString().slice(0, 10),
      score: r.score,
      "tracker.goal": r["tracker.goal"],
      note: r.note,
      action: r.action,
    },
  }));
}
