export type Variation = "on" | "off";

export interface Flag {
  key: string;
  name: string;
  enabled: boolean;
  percent: number;
}

export interface Arm {
  users: number;
  used: number;
  errored: number;
  buyers: number;
  p95: number | null;
}

export type Health = "broken" | "healthy" | "waiting";

export interface Release {
  arms: Record<Variation, Arm>;
  health: Health;
  healthText: string;
  usageText: string;
  series: { on: (number | null)[]; off: (number | null)[] };
}

export interface Delivery {
  version: number;
  change: string;
  received: number;
  slowestMs: number | null;
  medianMs: number | null;
  afterReconnect: number;
}

export interface FleetState {
  total: number;
  connected: number;
  current: number;
  deliveries: Delivery[];
}

export interface State {
  version: number;
  flags: Flag[];
  releases: Record<string, Release>;
  fleet: FleetState;
  autoOff: boolean;
}

export interface Check {
  name: string;
  quirk: string;
  passed: boolean;
  got: string;
  want: string;
}

export interface SqlView {
  dialect: string;
  runsHere: boolean;
  sql: string;
  quirks: string[];
  rows: Record<string, unknown>[] | null;
}
