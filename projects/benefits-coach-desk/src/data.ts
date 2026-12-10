export const SERVICES = ["therapy", "psychiatry", "coaching", "eap"] as const;
export type Service = (typeof SERVICES)[number];
export const MODES = ["any", "virtual", "in_person"] as const;
export type Mode = (typeof MODES)[number];

export interface Coverage {
  id: string;
  covered: boolean;
  copay?: number;
  virtualCopay?: number;
  coinsurance?: number;
  deductibleFirst?: boolean;
  allowed?: number;
  yearlySessions?: number;
  priorAuth: boolean;
  text: string;
}

export interface Plan { name: string; deductible: number; coverage: Record<Service, Coverage> }

export const PLANS: Record<string, Plan> = {
  cedar: {
    name: "Cedar PPO (fictional)",
    deductible: 500,
    coverage: {
      therapy: { id: "CED-BH-1", covered: true, copay: 25, virtualCopay: 10, yearlySessions: 30, priorAuth: false, text: "Outpatient therapy with an in-network provider: $25 copay in person, $10 copay by video. Up to 30 sessions per plan year. No prior authorization." },
      psychiatry: { id: "CED-BH-2", covered: true, copay: 40, virtualCopay: 20, priorAuth: false, text: "Psychiatry visits including medication management: $40 copay in person, $20 copay by video. No prior authorization." },
      coaching: { id: "CED-WB-1", covered: true, copay: 0, virtualCopay: 0, yearlySessions: 12, priorAuth: false, text: "Wellbeing coaching by video or chat: $0, up to 12 sessions per plan year." },
      eap: { id: "CED-EAP-1", covered: true, copay: 0, virtualCopay: 0, yearlySessions: 6, priorAuth: false, text: "Employee assistance program: 6 counseling sessions per plan year at $0, before any other benefit is used." },
    },
  },
  harbor: {
    name: "Harbor HDHP (fictional)",
    deductible: 1600,
    coverage: {
      therapy: { id: "HAR-BH-1", covered: true, coinsurance: 20, deductibleFirst: true, allowed: 140, yearlySessions: 20, priorAuth: false, text: "Outpatient therapy: you pay the plan rate of $140 per session until the $1600 deductible is met, then 20% coinsurance. Up to 20 sessions per plan year." },
      psychiatry: { id: "HAR-BH-2", covered: true, coinsurance: 20, deductibleFirst: true, allowed: 220, priorAuth: true, text: "Psychiatry: you pay the plan rate of $220 per visit until the $1600 deductible is met, then 20% coinsurance. Prior authorization is required." },
      coaching: { id: "HAR-WB-1", covered: false, priorAuth: false, text: "Wellbeing coaching is not a covered benefit on this plan." },
      eap: { id: "HAR-EAP-1", covered: true, copay: 0, virtualCopay: 0, yearlySessions: 3, priorAuth: false, text: "Employee assistance program: 3 counseling sessions per plan year at $0. The deductible does not apply." },
    },
  },
};

export interface Member { id: string; plan: string; first: string; last: string; deductibleMet: number; used: Partial<Record<Service, number>> }

export const MEMBERS: Record<string, Member> = {
  m1: { id: "m1", plan: "cedar", first: "Jordan", last: "Avery", deductibleMet: 500, used: { therapy: 7, eap: 2 } },
  m2: { id: "m2", plan: "harbor", first: "Sam", last: "Okafor", deductibleMet: 420, used: { therapy: 3 } },
};

export interface Provider { name: string; plan: string; service: Service; mode: "virtual" | "in_person"; nextOpening: string }

export const PROVIDERS: Provider[] = [
  { name: "Northlight Counseling", plan: "cedar", service: "therapy", mode: "in_person", nextOpening: "next week" },
  { name: "Quiet Harbor Video Therapy", plan: "cedar", service: "therapy", mode: "virtual", nextOpening: "tomorrow" },
  { name: "Lumen Psychiatry Online", plan: "cedar", service: "psychiatry", mode: "virtual", nextOpening: "this week" },
  { name: "Stepwise Coaching", plan: "cedar", service: "coaching", mode: "virtual", nextOpening: "tomorrow" },
  { name: "Cedar Assistance Line Counselors", plan: "cedar", service: "eap", mode: "virtual", nextOpening: "today" },
  { name: "Bayside Therapy Group", plan: "harbor", service: "therapy", mode: "in_person", nextOpening: "next week" },
  { name: "Openroom Video Therapy", plan: "harbor", service: "therapy", mode: "virtual", nextOpening: "this week" },
  { name: "Meridian Psychiatry", plan: "harbor", service: "psychiatry", mode: "in_person", nextOpening: "in two weeks" },
  { name: "Harbor Assistance Counselors", plan: "harbor", service: "eap", mode: "virtual", nextOpening: "today" },
];
