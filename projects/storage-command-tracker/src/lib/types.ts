export type Link = "healthy" | "replies_lost" | "slow" | "offline";
export type Mode = "discharge" | "charge" | "standby";
export type Status = "waiting" | "applied" | "rejected" | "no_answer" | "superseded" | "expired";

export interface Site { id: string; name: string; loadKw: number; limitKw: number }

export interface UnitState { mode: Mode; kw: number; version: number; commandId: string | null }

export interface Unit {
  id: string;
  siteId: string;
  kind: "flywheel" | "battery";
  ratedKw: number;
  chargePct: number;
  link: Link;
  /** what the cloud asked for */
  desired: UnitState;
  /** what the unit last told the cloud */
  reported: UnitState;
  /** what the unit is physically doing; the cloud cannot see this directly */
  actual: UnitState;
}

export interface LogEntry { at: number; text: string }

export interface Command {
  id: string;
  unitId: string;
  mode: Mode;
  kw: number;
  version: number;
  status: Status;
  reason: string;
  attempts: number;
  lastSentAt: number;
  expiresAt: number;
  log: LogEntry[];
}

export interface Message {
  to: "unit" | "cloud";
  commandId: string;
  deliverAt: number;
  outcome?: { ok: boolean; reason: string; state: UnitState };
}

export interface Fleet {
  now: number;
  sites: Site[];
  units: Unit[];
  commands: Command[];
  inFlight: Message[];
  idempotency: Record<string, { fingerprint: string; commandId: string }>;
}
