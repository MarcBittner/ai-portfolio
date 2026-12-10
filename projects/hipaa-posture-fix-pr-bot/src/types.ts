export type Severity = 'critical' | 'high' | 'medium' | 'low';
export type Files = Record<string, string>;

export interface Block {
  type: string;
  labels: string[];
  start: number;
  end: number;
  attrs: Record<string, { value: string; line: number }>;
  heredocs: Record<string, { text: string; start: number; end: number }>;
  nested: Block[];
}

export interface Resource extends Block {
  file: string;
  address: string;
}

export interface Finding {
  id: string;
  rule: string;
  title: string;
  severity: Severity;
  soc2: string;
  cis: string;
  hipaa: string;
  phi: boolean;
  file: string;
  line: number;
  address: string;
  detail: string;
  exception?: string;
}

export interface Usage {
  actions: string[];
  resources: string[];
}

export interface Inventory {
  adminCidr: string;
  trustedAccounts: Record<string, string>;
  usage: Record<string, Usage>;
}

export interface Fix {
  files: Files;
  summary: string;
}
