export interface Case {
  id: string;
  customer: string;
  merchant: string;
  amount: number;
  reason: string;
  message: string;
  guided: boolean;
}

export interface RunEvent {
  type: string;
  actor?: string;
  seq?: number;
  hash?: string;
  detail?: Record<string, any>;
  verdict?: string;
  approval?: string;
  executed?: boolean;
  head?: string;
  entries?: Record<string, any>[];
  detail_text?: string;
}

export interface EvalReport {
  n: number;
  per_class: Record<string, { n: number; accuracy: number }>;
  citation_recall: number;
  retrieval_recall: number;
  approval_gate_accuracy: number;
  verdict_accuracy: number;
}
