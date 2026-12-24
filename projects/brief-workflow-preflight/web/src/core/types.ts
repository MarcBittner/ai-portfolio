export type Level = 0 | 1 | 2 | 3;
export const LEVELS = ["Public", "Internal", "Confidential", "Embargoed"] as const;

export interface FlowNode {
  id?: string;
  name: string;
  type: string;
  typeVersion?: number;
  position?: [number, number];
  parameters: Record<string, unknown>;
  disabled?: boolean;
  onError?: string;
  continueOnFail?: boolean;
  retryOnFail?: boolean;
  maxTries?: number;
  waitBetweenTries?: number;
  alwaysOutputData?: boolean;
  credentials?: unknown;
  [other: string]: unknown;
}

export interface Target {
  node: string;
  type: string;
  index: number;
}

export interface Workflow {
  name: string;
  nodes: FlowNode[];
  connections: Record<string, Record<string, (Target[] | null)[]>>;
  settings?: Record<string, unknown>;
  [other: string]: unknown;
}

export interface FieldRow {
  name: string;
  level: Level;
  /** An embargoed field becomes public on this date. */
  liftsOn?: string;
}

export interface ToolRow {
  key: string;
  name: string;
  /** One of the agency's own accounts, such as mail or chat. */
  workspace: boolean;
  agreement: boolean;
  trains: boolean;
  keepsDays: number;
  /** Its replies are AI-written text or images. */
  writes: boolean;
  reaches: "inside" | "outside" | "recipient";
}

export interface SourceRow {
  node: string;
  holds: "all" | "one";
  /** How sensitive the records are, whoever they belong to. */
  level: Level;
  clientColumn: string;
  rows: Record<string, string>[];
}

export interface Setup {
  goLive: string;
  clientField: string;
  contactField: string;
  ownDomain: string;
  fields: FieldRow[];
  tools: ToolRow[];
  sources: SourceRow[];
}

export type Brief = Record<string, string>;
