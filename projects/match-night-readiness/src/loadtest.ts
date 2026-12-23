import { LIMITS, MATCH, costPerHour, type Service, type ServiceId, type Services } from "./model.js";

export interface Signals {
  id: ServiceId;
  name: string;
  rps: number;
  saturation: number;
  p95Ms: number;
  errorRate: number;
  ok: boolean;
}

export function measure(service: Service, viewers: number, extraErrors = 0): Signals {
  const rps = viewers * service.requestsPerViewer * (1 - service.cacheHit);
  const saturation = rps / (service.replicas * service.rpsPerReplica);
  const p95Ms = service.baseLatencyMs / (1 - Math.min(saturation, 0.97));
  const shed = saturation > 1 ? (saturation - 1) / saturation : 0;
  const errorRate = Math.min(1, shed + extraErrors);
  return {
    id: service.id,
    name: service.name,
    rps: Math.round(rps),
    saturation: Math.round(saturation * 1000) / 1000,
    p95Ms: Math.round(p95Ms),
    errorRate: Math.round(errorRate * 10000) / 10000,
    ok: saturation <= LIMITS.saturation + 1e-9 && p95Ms <= service.latencyTargetMs && errorRate <= LIMITS.errorRate,
  };
}

export const STAGES = [0.25, 0.5, 0.75, 1, 1.25];

export interface LoadReport {
  stages: { viewers: number; share: number; services: Signals[] }[];
  ready: boolean;
  costPerHour: number;
}

export function loadTest(services: Services, forecast = MATCH.forecastViewers): LoadReport {
  const stages = STAGES.map((share) => {
    const viewers = Math.round(forecast * share);
    return { share, viewers, services: Object.values(services).map((s) => measure(s, viewers)) };
  });
  const atForecast = stages.find((s) => s.share === 1)!;
  return { stages, ready: atForecast.services.every((s) => s.ok), costPerHour: costPerHour(services) };
}

export function k6Script(services: Services, forecast = MATCH.forecastViewers): string {
  const scenarios = Object.values(services)
    .map((s) => {
      const peak = Math.max(1, Math.round(forecast * s.requestsPerViewer * (1 - s.cacheHit)));
      const stages = STAGES.map((share) => `        { target: ${Math.round(peak * share)}, duration: "2m" },`).join("\n");
      return `    ${s.id}: {
      executor: "ramping-arrival-rate",
      exec: "${s.id}",
      startRate: 0,
      timeUnit: "1s",
      preAllocatedVUs: ${Math.min(2000, peak)},
      stages: [
${stages}
      ],
    },`;
    })
    .join("\n");
  const thresholds = Object.values(services)
    .map((s) => `    "http_req_duration{scenario:${s.id}}": ["p(95)<${s.latencyTargetMs}"],
    "http_req_failed{scenario:${s.id}}": ["rate<${LIMITS.errorRate}"],`)
    .join("\n");
  const funcs = Object.values(services)
    .map((s) => `export function ${s.id}() {\n  http.get(\`\${__ENV.TARGET}/${s.id}\`);\n}`)
    .join("\n\n");
  return `// ${MATCH.name}: ${forecast.toLocaleString("en-US")} forecast viewers
import http from "k6/http";

export const options = {
  scenarios: {
${scenarios}
  },
  thresholds: {
${thresholds}
  },
};

${funcs}
`;
}
