export const SERVICES = ["internet", "renters-insurance", "air-filters", "pest-control"] as const;
export type Service = (typeof SERVICES)[number];

export const MONTHLY_CENTS: Record<Service, number> = {
  internet: 4500,
  "renters-insurance": 1200,
  "air-filters": 900,
  "pest-control": 700,
};

export interface MoveIn {
  id: string;
  unit: string;
  services: Service[];
}

export type ServiceState = "pending" | "active" | "needs-person";

export interface Enrollment {
  id: string;
  unit: string;
  services: Partial<Record<Service, ServiceState>>;
}

export function open(moveIn: MoveIn): Enrollment {
  const services: Enrollment["services"] = {};
  for (const s of moveIn.services) services[s] = "pending";
  return { id: moveIn.id, unit: moveIn.unit, services };
}

export function record(e: Enrollment, service: Service, state: ServiceState): Enrollment {
  const current = e.services[service];
  if (current === undefined) throw new Error(`${service} is not part of ${e.id}`);
  if (current === "active") return e;
  return { ...e, services: { ...e.services, [service]: state } };
}

export function status(e: Enrollment): "in-progress" | "ready" | "needs-person" {
  const states = Object.values(e.services);
  if (states.includes("pending")) return "in-progress";
  return states.includes("needs-person") ? "needs-person" : "ready";
}

/** A resident is billed only for what is actually switched on. */
export function monthlyCharge(e: Enrollment): number {
  return (Object.entries(e.services) as [Service, ServiceState][])
    .filter(([, state]) => state === "active")
    .reduce((sum, [service]) => sum + MONTHLY_CENTS[service], 0);
}
