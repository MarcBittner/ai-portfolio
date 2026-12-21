import { Mode, Tenant } from "./types";
import { TENANTS } from "./data";

export interface Profile {
  mode: Mode; tenants: Tenant[]; modelEgress: boolean; telemetry: "shared-collector" | "local-only"; storage: string;
}

export function profileFor(mode: Mode, all: Tenant[] = TENANTS): Profile {
  if (mode === "onprem") {
    return { mode, tenants: all.slice(0, 1), modelEgress: false, telemetry: "local-only", storage: "local volume, one customer" };
  }
  return { mode, tenants: all, modelEgress: true, telemetry: "shared-collector", storage: "per-tenant partition in shared store" };
}

export const modeFromEnv = (v = process.env.DEPLOY_MODE): Mode => (v === "onprem" ? "onprem" : "saas");
