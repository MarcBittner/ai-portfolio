export const STEPS = ["heat", "shell", "furnace", "hip", "heat_treat"] as const;
export type Step = (typeof STEPS)[number];

export const STEP_NAME: Record<Step, string> = {
  heat: "Alloy heat",
  shell: "Ceramic shell lot",
  furnace: "Casting furnace",
  hip: "HIP load",
  heat_treat: "Heat-treat load",
};

export interface Blade {
  serial: string;
  part: string;
  heat: string;
  shell: string;
  furnace: string;
  run: number;
  hip: string;
  heat_treat: string;
  location: "in_house" | "shipped";
  customer: string;
  reported: boolean;
}

export interface Inspection {
  serial: string;
  station: string;
  at: string;
  after: Step;
  result: "accept" | "reject";
}

export interface Check {
  station: string;
  at: string;
  result: "pass" | "fail";
}

export interface Capability {
  station: string;
  mode: string;
  hits: number;
  trials: number;
}

export interface CauseLink {
  mode: string;
  step: Step;
}

export interface Order {
  id: string;
  customer: string;
  part: string;
  qty: number;
  late_cost: number;
  released: boolean;
}

export interface Dataset {
  blades: Blade[];
  inspections: Inspection[];
  checks: Check[];
  capability: Capability[];
  causes: CauseLink[];
  orders: Order[];
}

export interface Settings {
  mode: string;
  /** A bad batch is assumed to show the defect in at least 1 blade in this many. */
  oneIn: number;
  /** Largest chance, in percent, that a bad batch slips through as ruled out. */
  wrongCallPct: number;
  station: string;
  hours: number;
  hoursPerBlade: number;
  /** Causes a person took off the list without evidence. */
  removed: Step[];
}
