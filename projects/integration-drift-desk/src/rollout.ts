export const REGIONS = ["internal", "ap-south-1", "eu-west-1", "us-east-1"];
export const SLO_ERROR_RATE = 0.001;
const BURN_LIMIT = 10;

export interface Stage {
  region: string;
  errorRate: number;
  burn: number;
  action: "promoted" | "rolled-back" | "not-started";
}

export function canary(errorRates: Record<string, number>): Stage[] {
  let stopped = false;
  return REGIONS.map((region) => {
    const errorRate = errorRates[region] ?? 0.0004;
    const burn = Math.round((errorRate / SLO_ERROR_RATE) * 10) / 10;
    if (stopped) return { region, errorRate, burn, action: "not-started" };
    stopped = burn >= BURN_LIMIT;
    return { region, errorRate, burn, action: stopped ? "rolled-back" : "promoted" };
  });
}
