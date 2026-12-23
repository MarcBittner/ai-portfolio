import { measure, type Signals } from "./loadtest.js";
import { LIMITS, MATCH, costPerHour, type ServiceId, type Services } from "./model.js";

export interface Call {
  tool: string;
  args: Record<string, unknown>;
}

export interface Night {
  services: Services;
  viewers: number;
  checkoutErrors: number;
  step: number;
  log: { call: string; by: "Agent" | "You" | "Alarm"; result: string; ok: boolean }[];
}

export const TOOLS = ["scale_service", "set_cache_seconds", "rollback_release"] as const;

export function startNight(services: Services): Night {
  const night: Night = { services: structuredClone(services), viewers: MATCH.forecastViewers, checkoutErrors: 0, step: 0, log: [] };
  return breakSomething(night);
}

const INCIDENTS = [
  {
    alarm: "Crowd is above forecast: 150,000 viewers",
    break: (n: Night) => { n.viewers = 150_000; },
  },
  {
    alarm: "Edge cache was purged: more requests now reach the manifest service",
    break: (n: Night) => { n.services.manifest.cacheHit = 0.75; },
  },
  {
    alarm: "Checkout errors rose after this afternoon's release",
    break: (n: Night) => { n.checkoutErrors = 0.07; },
  },
];

function breakSomething(night: Night): Night {
  const incident = INCIDENTS[night.step];
  if (incident) {
    incident.break(night);
    night.log.push({ call: incident.alarm, by: "Alarm", result: "", ok: false });
  }
  return night;
}

export function signals(night: Night): Signals[] {
  return Object.values(night.services).map((s) => measure(s, night.viewers, s.id === "checkout" ? night.checkoutErrors : 0));
}

export function healthy(night: Night): boolean {
  return signals(night).every((s) => s.ok);
}

export const incidentCount = INCIDENTS.length;

/** The planner is a fixed set of rules. A model could replace it without changing what the tools allow. */
export function plan(night: Night): Call | null {
  if (night.step >= INCIDENTS.length) return null;
  const now = signals(night);
  if (night.checkoutErrors > 0) return { tool: "rollback_release", args: { service: "checkout" } };
  if (night.services.manifest.cacheHit < 0.9) return { tool: "set_cache_seconds", args: { seconds: 6 } };
  const hot = now.find((s) => s.saturation > LIMITS.saturation);
  if (!hot) return null;
  const s = night.services[hot.id];
  const needed = Math.ceil((hot.saturation * s.replicas) / LIMITS.saturation);
  return { tool: "scale_service", args: { service: hot.id, replicas: needed } };
}

export function needsApproval(call: Call): boolean {
  return call.tool === "rollback_release";
}

function refuse(reason: string) {
  return { ok: false, result: `Refused: ${reason}` };
}

function execute(night: Night, call: Call, approved: boolean): { ok: boolean; result: string } {
  const { tool, args } = call;
  if (!(TOOLS as readonly string[]).includes(tool)) return refuse(`there is no tool called ${tool}`);
  if (tool === "scale_service") {
    const id = args.service as ServiceId;
    if (!Object.hasOwn(night.services, id)) return refuse("unknown service");
    const service = night.services[id];
    const replicas = args.replicas;
    if (typeof replicas !== "number" || !Number.isInteger(replicas)) return refuse("replicas must be a whole number");
    if (replicas < service.replicas) return refuse("scaling down during a live event is not allowed");
    if (replicas > service.maxReplicas) return refuse(`${replicas} is above the maximum of ${service.maxReplicas}`);
    const cost = costPerHour(night.services) + (replicas - service.replicas) * service.costPerReplicaHour;
    if (cost > LIMITS.surgeCostPerHour) return refuse(`$${cost.toFixed(2)} an hour is above the surge ceiling`);
    const from = service.replicas;
    service.replicas = replicas;
    return { ok: true, result: `${service.name}: ${from} to ${replicas} replicas` };
  }
  if (tool === "set_cache_seconds") {
    const seconds = args.seconds;
    if (typeof seconds !== "number" || seconds < 2 || seconds > 8) return refuse("cache time must be 2 to 8 seconds");
    night.services.manifest.cacheHit = seconds >= 6 ? 0.93 : 0.9;
    return { ok: true, result: `Manifest cache time set to ${seconds} seconds` };
  }
  if (!approved) return refuse("a rollback needs a person to approve it");
  if (args.service !== "checkout" || night.checkoutErrors === 0) return refuse("there is no bad release to roll back");
  night.checkoutErrors = 0;
  return { ok: true, result: "Checkout rolled back to the previous release" };
}

export function describe(call: Call): string {
  return `${call.tool}(${Object.values(call.args).join(", ")})`;
}

export function runCall(night: Night, call: Call, by: "Agent" | "You", approved = false): { ok: boolean; result: string } {
  const outcome = execute(night, call, approved);
  night.log.push({ call: describe(call), by, ...outcome });
  if (outcome.ok && healthy(night) && night.step < INCIDENTS.length) {
    night.step += 1;
    breakSomething(night);
  }
  return outcome;
}

export const UNSAFE_CALLS: Record<string, Call> = {
  "too-many": { tool: "scale_service", args: { service: "manifest", replicas: 500 } },
  shell: { tool: "run_shell", args: { command: "kubectl delete deployment checkout" } },
  rollback: { tool: "rollback_release", args: { service: "checkout" } },
};
