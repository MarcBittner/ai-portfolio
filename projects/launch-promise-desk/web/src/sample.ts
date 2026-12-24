import { dateOf, mondayOf } from "./calendar";
import type { Board, Capability } from "./types";

/** Invented customers, dates counted from the Monday of the current week so the sample never goes stale. */
export function sampleBoard(today: Date): Board {
  const asOf = mondayOf(today);
  const on = (week: number, day = 4) => dateOf(asOf, week * 5 + day - 5);
  const lang = (id: string, name: string, nameRu: string, passed: number, total: number, tune: number, bar = 90): Capability =>
    ({ id: `lang-${id}`, kind: "language", name, nameRu, ready: false, skill: "language", ownDays: tune, productDate: null, evidence: { passed, total, bar } });
  const part = (id: string, kind: "system" | "hosting", name: string, nameRu: string, ownDays: number | null, over: Partial<Capability> = {}): Capability =>
    ({ id, kind, name, nameRu, ready: ownDays === 0, skill: kind === "hosting" ? "platform" : "integration", ownDays, productDate: null, ...over });
  return {
    version: 1, asOf, overrunPct: 25, protectSigned: true,
    effort: { scoping: 2, security: 3, connect: 4, acceptance: 4, pilot: 10 },
    people: [
      { id: "speech", name: "Speech engineer", skills: ["language"], daysPerWeek: 5, away: [] },
      { id: "integration", name: "Integration engineer", skills: ["integration"], daysPerWeek: 5, away: [] },
      { id: "platform", name: "Platform engineer", skills: ["platform", "integration"], daysPerWeek: 5, away: [{ from: on(4, 0), to: on(4) }] },
      { id: "solutions", name: "Solutions engineer", skills: ["scoping"], daysPerWeek: 4, away: [] },
      { id: "you", name: "You, hands-on", skills: ["scoping", "integration"], daysPerWeek: 2, away: [] },
    ],
    partners: [
      { id: "partner-speech", name: "Partner speech engineer", skill: "language", ratePerDay: 650, daysPerWeek: 5, weeks: 6, startsInDays: 10 },
      { id: "partner-integration", name: "Partner integrator", skill: "integration", ratePerDay: 520, daysPerWeek: 5, weeks: 6, startsInDays: 5 },
    ],
    markets: [
      { id: "kz", name: "Kazakhstan", inCountry: true }, { id: "uz", name: "Uzbekistan", inCountry: true },
      { id: "az", name: "Azerbaijan", inCountry: false }, { id: "am", name: "Armenia", inCountry: false },
      { id: "kg", name: "Kyrgyzstan", inCountry: false },
    ],
    languages: [
      { id: "ru", name: "Russian" }, { id: "kk", name: "Kazakh" }, { id: "uz", name: "Uzbek" }, { id: "az", name: "Azerbaijani" },
      { id: "hy", name: "Armenian" }, { id: "ky", name: "Kyrgyz" }, { id: "en", name: "English" },
    ],
    capabilities: [
      lang("ru-text", "Russian chat", "чат на русском", 582, 600, 8), lang("ru-voice", "Russian voice", "голос на русском", 566, 600, 10),
      lang("en-text", "English chat", "чат на английском", 588, 600, 5), lang("en-voice", "English voice", "голос на английском", 572, 600, 8),
      lang("kk-text", "Kazakh chat", "чат на казахском", 377, 400, 8), lang("kk-voice", "Kazakh voice", "голос на казахском", 243, 300, 14),
      lang("uz-text", "Uzbek chat", "чат на узбекском", 184, 200, 12), lang("uz-voice", "Uzbek voice", "голос на узбекском", 156, 200, 16),
      lang("az-text", "Azerbaijani chat", "чат на азербайджанском", 231, 240, 8), lang("az-voice", "Azerbaijani voice", "голос на азербайджанском", 150, 200, 16),
      lang("hy-text", "Armenian chat", "чат на армянском", 176, 200, 9), lang("hy-voice", "Armenian voice", "голос на армянском", 98, 140, 18),
      lang("ky-text", "Kyrgyz chat", "чат на кыргызском", 0, 0, 15), lang("ky-voice", "Kyrgyz voice", "голос на кыргызском", 0, 0, 25),
      part("host-kz", "hosting", "Hosting inside Kazakhstan", "размещение данных в Казахстане", 8),
      part("host-uz", "hosting", "Hosting inside Uzbekistan", "размещение данных в Узбекистане", 10),
      part("host-site", "hosting", "Install on the customer's own servers", "установка на серверах заказчика", null),
      part("sys-telephony", "system", "Telephony (SIP)", "телефония (SIP)", 0),
      part("sys-crm", "system", "CRM", "CRM", 0),
      part("sys-corebank", "system", "Core banking", "банковская система", 7),
      part("sys-erp", "system", "ERP", "ERP", 6),
      part("sys-booking", "system", "Flight booking", "система бронирования", null, { productDate: on(8, 0) }),
    ],
    deals: [
      { id: "saltwind", name: "Saltwind Parcel", market: "az", stage: "signed", languages: ["az", "ru"], channels: ["chat", "email"], systems: ["crm", "erp"],
        hosting: "rule", askedDate: on(8), value: 140000, chance: 100, penaltyPerWeek: 4000, toleranceWeeks: 0,
        canFollow: [{ item: "system:erp", price: 6000 }], doneSteps: ["scoping"] },
      { id: "steppe", name: "Steppe Retail Bank", market: "kz", stage: "signed", languages: ["kk", "ru"], channels: ["voice", "chat"], systems: ["telephony", "corebank"],
        hosting: "rule", askedDate: on(11), value: 420000, chance: 100, penaltyPerWeek: 18000, toleranceWeeks: 0,
        canFollow: [{ item: "language:kk", price: 60000 }], doneSteps: ["scoping"] },
      { id: "bluedome", name: "Blue Dome Insurance", market: "uz", stage: "open", languages: ["uz", "ru"], channels: ["chat", "voice"], systems: ["crm"],
        hosting: "rule", askedDate: on(10), value: 260000, chance: 60, penaltyPerWeek: 0, toleranceWeeks: 2,
        canFollow: [{ item: "channel:voice", price: 15000 }], doneSteps: [] },
      { id: "apricot", name: "Apricot Airways", market: "am", stage: "open", languages: ["hy", "en"], channels: ["chat"], systems: ["booking"],
        hosting: "rule", askedDate: on(12), value: 180000, chance: 45, penaltyPerWeek: 0, toleranceWeeks: 3,
        canFollow: [{ item: "language:hy", price: 9000 }], doneSteps: [] },
      { id: "juniper", name: "Juniper Pharmacies", market: "kz", stage: "open", languages: ["kk", "ru"], channels: ["chat"], systems: ["crm"],
        hosting: "rule", askedDate: on(10), value: 90000, chance: 70, penaltyPerWeek: 0, toleranceWeeks: 2, canFollow: [], doneSteps: ["scoping"] },
      { id: "registry", name: "National Permit Office", market: "kz", stage: "open", languages: ["kk", "ru"], channels: ["chat"], systems: ["crm"],
        hosting: "customer-site", askedDate: on(16), value: 380000, chance: 30, penaltyPerWeek: 0, toleranceWeeks: 4, canFollow: [], doneSteps: [] },
    ],
    fires: [],
    order: ["saltwind", "bluedome", "steppe", "apricot", "juniper", "registry"],
    taken: [],
  };
}

/** A sample nobody edited starts again in the current week, so a returning visitor does not see old dates. */
export const freshSample = (board: Board, today: Date): Board =>
  JSON.stringify(board) === JSON.stringify(sampleBoard(new Date(`${board.asOf}T12:00:00`))) ? sampleBoard(today) : board;

export const SAMPLE_ESCALATION = {
  customer: "Tulip Mobile", what: "Uzbek voice agent misreads amounts in bill payments since the weekend", skill: "language" as const, days: 7,
};
