export type Verdict = "SILENT" | "LATE" | "UNWANTED" | "EARLY" | "ON_TIME";
export type RepairKind = "RESEND" | "REISSUE" | "RING_TIMES" | "PHONE";

export interface Ring {
  alarmId: string;
  promised: string | null;
  actual: string | null;
  verdict: Verdict;
  minutesOff: number;
  words: string;
  covered: boolean;
}

export interface Alarm {
  id: string;
  time: string;
  days: string[];
  on: boolean;
  skip: string[];
}

export interface Option {
  repair: RepairKind;
  label: string;
  works: boolean;
  why: string;
}

export interface Row {
  thing: string;
  place: string;
  zone: string;
  firmware: string;
  online: boolean;
  phonePush: boolean;
  docVersion: number;
  heldVersion: number;
  state: "WRONG" | "COVERED" | "RIGHT" | "NOTHING_DUE";
  rings: Ring[];
  causes: string[];
  alarms: Alarm[];
  compare: { what: string; sent: string; held: string; same: boolean }[];
  options: Option[];
  repair: RepairKind | null;
  delivery: { version: number; kind: string; status: string; attempts: number } | null;
}

export interface Summary {
  due: number;
  wrong: number;
  covered: number;
  wrongButSynced: number;
  behindButRight: number;
  waiting: number;
}

export interface NightAnswer {
  night: { summary: Summary; rows: Row[] };
  bench: Record<string, { powered: boolean; toLose: number }>;
  broker: boolean;
}

export interface CheckResult {
  rings: { words: string; wrong: boolean }[];
  causes: string[];
  options: Option[];
  send: unknown;
}

export interface ThingEvent {
  at: string;
  text: string;
}
