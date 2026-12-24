export type Mode = 'rolling' | 'window';

export interface Release {
  name: string; oldVersion: string; newVersion: string;
  tables: string; oldQueries: string; newQueries: string; migration: string;
}

export interface Options {
  rows: Record<string, number>; mode: Mode;
  maxBlockSeconds: number; longestQuerySeconds: number;
  scanRowsPerSecond: number; writeRowsPerSecond: number; windowMinutes: number;
}

export interface Sample { id: string; label: string; release: Release; rows: Record<string, number>; }

export interface TableWork { table: string; rehearsalRows: number; read: number; written: number; rewritten: boolean; }
export interface QueryResult { query: string; ok: boolean; error: string | null; }

export interface Step {
  index: number; unit: number; afterRollout: boolean; inTransaction: boolean; sql: string; why: string | null;
  lockTimeoutSeconds: number; concurrent: boolean; batchRows: number; milliseconds: number; error: string | null;
  locks: { table: string; mode: string }[]; blocked: string[]; work: TableWork[];
  old: QueryResult[]; new: QueryResult[]; estimatedSeconds: number; hidesNewWrites: boolean; locksRows: boolean;
}

export interface Finding { kind: string; step: number | null; lastStep: number | null; title: string; detail: string; fix: string; }

export interface Cut { step: number; leftBehind: string[]; running: QueryResult[]; recovery: string[]; recovered: boolean; }

export interface Result {
  ship: boolean; findings: Finding[]; steps: Step[];
  firstAfterStep: number | null; noWayBackAt: number | null; hidesNewWrites: boolean;
  notCompared: string[]; worstBlockSeconds: number; worstQueueSeconds: number; totalSeconds: number;
  rehearsalRows: Record<string, number>; cut: Cut | null;
}

export interface Plan { script: string; notes: string[]; }
