export type ServiceId = "manifest" | "entitlements" | "scores" | "checkout";
export type Journey = "watch" | "buy";

export interface Service {
  id: ServiceId;
  name: string;
  journey: Journey;
  replicas: number;
  maxReplicas: number;
  rpsPerReplica: number;
  requestsPerViewer: number;
  cacheHit: number;
  baseLatencyMs: number;
  latencyTargetMs: number;
  costPerReplicaHour: number;
}

export type Services = Record<ServiceId, Service>;

export const MATCH = { name: "Championship final", forecastViewers: 120_000 };
export const LIMITS = { saturation: 0.8, costPerHour: 20, surgeCostPerHour: 30, errorRate: 0.001, budgetFreeze: 0.2 };
export const BUDGETS: Record<Journey, { label: string; target: number; remaining: number }> = {
  watch: { label: "Watch the stream", target: 99.9, remaining: 0.62 },
  buy: { label: "Buy a pass", target: 99.5, remaining: 0.08 },
};

export function freshServices(): Services {
  return {
    manifest: { id: "manifest", name: "Playback manifest", journey: "watch", replicas: 8, maxReplicas: 30, rpsPerReplica: 250, requestsPerViewer: 0.25, cacheHit: 0.9, baseLatencyMs: 40, latencyTargetMs: 250, costPerReplicaHour: 0.4 },
    entitlements: { id: "entitlements", name: "Entitlements", journey: "watch", replicas: 10, maxReplicas: 24, rpsPerReplica: 200, requestsPerViewer: 0.02, cacheHit: 0, baseLatencyMs: 30, latencyTargetMs: 200, costPerReplicaHour: 0.35 },
    scores: { id: "scores", name: "Live scores", journey: "watch", replicas: 6, maxReplicas: 20, rpsPerReplica: 150, requestsPerViewer: 0.1, cacheHit: 0.95, baseLatencyMs: 25, latencyTargetMs: 200, costPerReplicaHour: 0.2 },
    checkout: { id: "checkout", name: "Pass checkout", journey: "buy", replicas: 8, maxReplicas: 16, rpsPerReplica: 60, requestsPerViewer: 0.003, cacheHit: 0, baseLatencyMs: 120, latencyTargetMs: 600, costPerReplicaHour: 0.5 },
  };
}

export function costPerHour(services: Services): number {
  const total = Object.values(services).reduce((sum, s) => sum + s.replicas * s.costPerReplicaHour, 0);
  return Math.round(total * 100) / 100;
}
