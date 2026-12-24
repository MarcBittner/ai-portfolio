export type Airport = { code: string; city: string; lat: number; lon: number; runway_ft: number };
export type Aircraft = { id: number; tail: string; base: string; category: string; seats: number; range_nm: number };
export type Flight = { id: number; aircraft_id: number; kind: "passenger" | "ferry" | "empty"; origin: string; destination: string; departs_at: string; arrives_at: string; eta: string };
export type Desk = {
  clock: string; airports: Airport[]; aircraft: Aircraft[]; flights: Flight[];
  conflicts: { flight_id: number; caused_by: number; minutes_short: number }[];
  reports: { id: number; route: string; reported_at: string; eta: string; outcome: string }[];
  booked: { id: number; origin: string; destination: string; departs_at: string; price: number; aircraft_id: number }[];
};
export type Leg = { from: string; to: string; nm: number; hours: number };
export type Option = {
  aircraft_id: number; tail: string; category: string; seats: number; available: boolean; reason?: string;
  quote_id?: number; price?: number; cost?: number; floor?: number; backhaul?: boolean;
  lines?: { label: string; amount: number; why: string }[];
  live?: Leg[]; ferry?: Leg[]; back?: Leg[]; fuel_stops?: string[]; departs_at?: string; arrives_at?: string; position?: string; home?: string;
};
