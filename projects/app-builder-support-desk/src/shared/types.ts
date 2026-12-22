export type TicketStatus = "open" | "verified" | "resolved";

export interface TraceStep {
  who: "builder" | "agent" | "tool";
  text: string;
}

export interface TicketSummary {
  id: string;
  subject: string;
  customer: string;
  app: string;
  kind: string;
  status: TicketStatus;
}

export interface Check {
  name: string;
  pass: boolean;
  detail: string;
}

export type Preview =
  | { type: "table"; title: string; columns: string[]; rows: (string | number | null)[][] }
  | { type: "badges"; title: string; badges: { label: string; classes: string }[] }
  | { type: "error"; title: string; message: string };

export interface RunResult {
  passed: boolean;
  checks: Check[];
  preview: Preview;
}

export interface Ticket extends TicketSummary {
  message: string;
  trace: TraceStep[];
  file: string;
  source: string;
  suggestedFix: string;
  rootCause: string;
  draftReply: string;
  rule: string;
  lastRun: RunResult | null;
  sentReply: string | null;
}

export interface PromptRule {
  ticketId: string;
  text: string;
  guardedBy: string;
}

export interface Desk {
  tickets: TicketSummary[];
  basePrompt: string[];
  rules: PromptRule[];
}
