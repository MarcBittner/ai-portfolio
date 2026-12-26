export const DOSES = ["off", "low", "medium", "high"] as const;
export type Dose = (typeof DOSES)[number];
export interface Port { name: string; mean_temp: number; swing: number; warmest: number; food: number; limit: Dose }
export interface Reading { id: string; ship: string; port: string; month: number; days: number; slime: number; source: "sensor" | "diver" }
export interface Stay { port: string; days: number; sea: number }
export interface Ship { name: string; fuel: number; budget: number; slime: number; month: number; stays: Stay[] }
export interface Costs { fuel_price: number; barnacles: number; low: number; medium: number; high: number }
export interface Fleet { ports: Port[]; ships: Ship[]; costs: Costs; readings: Reading[] }
export interface Sample extends Fleet { next: Reading[]; report: string; model: boolean }

export interface Judged extends Reading { state: "used" | "held" | "dropped" | "confirms"; why: string; expected: number; low: number; high: number }
export interface PortView { name: string; temp: number; limit: Dose; growth: number; days: number; soonest: number; latest: number; readings: number; ships: number }
export interface StayPlan { port: string; month: number; days: number; sea: number; dose: Dose; limit: Dose; slime: number; untreated: number; other: Record<Dose, number | null> }
export interface Plan {
  ship: string; cost: number; risk: number; units: number; budget: number; timer: number; timer_dose: Dose; untreated: number; untreated_risk: number; stays: StayPlan[];
}
export interface Believed { id: string; ship: string; doses: Dose[]; loss: number }
export interface Answer { month: number; ports: PortView[]; bad_sensors: string[]; readings: Judged[]; plans: Plan[]; believed: Believed | null }
export interface Found { port: string; days: number; slime: number; source: "model" | "rules"; why: string }

export const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
