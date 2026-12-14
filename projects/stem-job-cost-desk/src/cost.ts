export const RATES = {
  gpuMicroUsdPerSec: 310,
  r2PutMicroUsd: 4.5,
  r2GetMicroUsd: 0.36,
  queueOpMicroUsd: 0.4,
  egressMicroUsdPerGb: 0,
} as const;

export type Kind = "gpu" | "r2_put" | "r2_get" | "queue" | "egress";

export function price(kind: Kind, units: number): number {
  switch (kind) {
    case "gpu": return Math.round(units * RATES.gpuMicroUsdPerSec);
    case "r2_put": return Math.round(units * RATES.r2PutMicroUsd);
    case "r2_get": return Math.round(units * RATES.r2GetMicroUsd);
    case "queue": return Math.round(units * RATES.queueOpMicroUsd);
    case "egress": return Math.round((units / 1e9) * RATES.egressMicroUsdPerGb);
    default: {
      const never: never = kind;
      throw new Error(`unknown cost kind ${never}`);
    }
  }
}

export const usd = (micro: number) => `$${(micro / 1e6).toFixed(5)}`;
