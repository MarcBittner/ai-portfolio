import { Benefit, Code, Member, Plan, Scenario } from "./types";

export const BENEFITS: Benefit[] = [
  { code: "EXAM", name: "Wellness exam", listCents: 6500, allowanceCents: 6500 },
  { code: "VAX_RABIES", name: "Rabies vaccine", listCents: 2800, allowanceCents: 2800 },
  { code: "VAX_DHPP", name: "DHPP vaccine (dog)", listCents: 3500, allowanceCents: 3500 },
  { code: "VAX_FVRCP", name: "FVRCP vaccine (cat)", listCents: 3200, allowanceCents: 3200 },
  { code: "VAX_BORD", name: "Bordetella vaccine", listCents: 3000, allowanceCents: 3000 },
  { code: "FECAL", name: "Fecal parasite test", listCents: 3600, allowanceCents: 3600 },
  { code: "HW_TEST", name: "Heartworm and tick-disease test", listCents: 4800, allowanceCents: 4800 },
  { code: "DENTAL", name: "Dental cleaning", listCents: 28000, allowanceCents: 20000 },
  { code: "MICROCHIP", name: "Microchip implant", listCents: 4500, allowanceCents: 4500 },
  { code: "BLOOD_SENIOR", name: "Senior blood panel", listCents: 9500, allowanceCents: 9500 },
];
export const BENEFIT_BY_CODE = new Map<Code, Benefit>(BENEFITS.map((b) => [b.code, b]));
export const CODES = BENEFITS.map((b) => b.code);

export const PLANS: Plan[] = [
  { id: "starter", name: "Puppy and kitten plan", monthlyCents: 3900, discountPct: 10, benefits: [
    { code: "EXAM", limit: 3 }, { code: "VAX_DHPP", limit: 3 }, { code: "VAX_FVRCP", limit: 3 }, { code: "VAX_RABIES", limit: 1 },
    { code: "FECAL", limit: 2 }, { code: "MICROCHIP", limit: 1 }] },
  { id: "adult", name: "Adult plan", monthlyCents: 4900, discountPct: 10, benefits: [
    { code: "EXAM", limit: 2 }, { code: "VAX_RABIES", limit: 1 }, { code: "VAX_DHPP", limit: 1 }, { code: "VAX_FVRCP", limit: 1 },
    { code: "VAX_BORD", limit: 1 }, { code: "FECAL", limit: 1 }, { code: "HW_TEST", limit: 1 }, { code: "DENTAL", limit: 1 }] },
  { id: "senior", name: "Senior plan", monthlyCents: 6900, discountPct: 15, benefits: [
    { code: "EXAM", limit: 2 }, { code: "BLOOD_SENIOR", limit: 1 }, { code: "VAX_RABIES", limit: 1 }, { code: "HW_TEST", limit: 1 },
    { code: "DENTAL", limit: 1 }] },
];
export const GRACE_DAYS = 10;

export const MEMBERS: Member[] = [
  { id: "m-biscuit", pet: "Biscuit (dog, 4 months)", species: "dog", planId: "starter", standing: "active", daysPastDue: 0, used: { EXAM: 1, VAX_DHPP: 2 } },
  { id: "m-miso", pet: "Miso (cat, 5 years)", species: "cat", planId: "adult", standing: "active", daysPastDue: 0, used: {} },
  { id: "m-pepper", pet: "Pepper (dog, 3 years)", species: "dog", planId: "adult", standing: "past_due", daysPastDue: 6, used: { VAX_RABIES: 1 } },
  { id: "m-waffles", pet: "Waffles (dog, 11 years)", species: "dog", planId: "senior", standing: "past_due", daysPastDue: 16, used: {} },
];

export const SCENARIOS: Scenario[] = [
  { id: "puppy-visit", title: "Puppy booster visit (clean mapping)", memberId: "m-biscuit",
    story: "Third puppy visit. Every line is a normal front-desk phrase the rules know. The amoxicillin line is a named service outside the plan, so it is billed to the owner at list price.",
    lines: [
      { text: "Puppy wellness exam", qty: 1, unitCents: 6500 },
      { text: "DHPP #3 booster", qty: 1, unitCents: 3500 },
      { text: "Fecal float", qty: 1, unitCents: 3600 },
      { text: "Amoxicillin 250mg x14", qty: 1, unitCents: 2400 }] },
  { id: "messy-cat", title: "Cat annual with messy invoice text", memberId: "m-miso",
    story: "Abbreviations from three different clinic systems. Rules map most lines; 'Cardiac eval' and the dental line with extractions are not safe to map by rules, so they stop for staff and get priced at full cost until someone confirms them.",
    lines: [
      { text: "Annual PE", qty: 1, unitCents: 6500 },
      { text: "Rabies 1yr", qty: 1, unitCents: 2800 },
      { text: "FVRCP booster", qty: 1, unitCents: 3200 },
      { text: "4DX snap", qty: 1, unitCents: 4800 },
      { text: "Cardiac eval", qty: 1, unitCents: 14000 },
      { text: "Dental prophy w/ 2 extractions", qty: 1, unitCents: 41000 }] },
  { id: "grace-and-limit", title: "Payment late, limit already used", memberId: "m-pepper",
    story: "A monthly payment is 6 days late, inside the 10 day grace window, so benefits still apply and the desk is told. The yearly rabies vaccine was already used, so the second one is billed to the owner at the plan discount.",
    lines: [
      { text: "Rabies 3yr vaccine", qty: 1, unitCents: 2800 },
      { text: "Bordetella intranasal", qty: 1, unitCents: 3000 },
      { text: "Rabies titer", qty: 1, unitCents: 9000 }] },
  { id: "paused-senior", title: "Plan paused for non-payment", memberId: "m-waffles",
    story: "Payment is 16 days late, past grace. Coverage is paused: nothing is applied and the owner pays list price. Code decides this, not the model.",
    lines: [
      { text: "Senior wellness exam", qty: 1, unitCents: 6500 },
      { text: "Senior bloodwork panel", qty: 1, unitCents: 9500 }] },
];
