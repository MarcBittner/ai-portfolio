export type Tone = "risk" | "good";

export interface DealRow {
  id: string;
  account: string;
  amount_k: number;
  stage: string;
  close_date: string;
  next_step: string | null;
  industry: string;
  locked: boolean;
  score: number;
  label: "Healthy" | "Watch" | "At risk";
  top_risk: string | null;
}

export interface Signal {
  kind: string;
  tone: Tone;
  label: string;
  points: number;
  detail: string;
  cites: string[];
}

export interface Snippet {
  id: string;
  call: string;
  day: string;
  speaker: string;
  side: "buyer" | "seller";
  text: string;
}

export interface Contact {
  name: string;
  role: string;
  engaged: boolean;
  last_touch_days: number;
}

export interface DealDetail extends DealRow {
  locked_reason: string | null;
  signals: Signal[];
  contacts: Contact[];
  snippets: Snippet[];
  base: number;
}

export interface DealsPayload {
  as_of: string;
  items: DealRow[];
}

export interface ScoreItem {
  id: string;
  label: string;
  target: string;
  value: number;
  max: number;
  ok: boolean;
  weight: number;
  invert?: boolean;
}

export interface PracticeResult {
  score: number;
  passed: boolean;
  mood: number;
  turns: number;
  notes: string[];
  scorecard: ScoreItem[];
  certified_all?: boolean;
}

export interface PersonaTurn {
  seller: string;
  buyer: string;
  mood: number;
}

export interface Persona {
  id: string;
  name: string;
  title: string;
  company: string;
  difficulty: string;
  goal: string;
  suggestions: string[];
  opener: string;
  result: PracticeResult | null;
  turns: PersonaTurn[];
  mood: number;
  scorecard: ScoreItem[];
}

export interface PersonasPayload {
  items: Persona[];
  pass_score: number;
}

export interface AssetRow {
  id: string;
  title: string;
  type: string;
  product: string;
  status: string;
  updated_days: number;
  owner: string;
}

export interface Asset extends AssetRow {
  industry: string;
  theme: string;
  facts: string[];
}

export interface LibraryPayload {
  total: number;
  items: AssetRow[];
}

export interface DraftSentence {
  text: string;
  status: "ok" | "unsupported";
  source: string | null;
  kind: string;
}

export interface BuildInfo {
  available: boolean;
  built_at?: string;
  chunks?: { file: string; kind: string; bytes: number; gzip: number; initial: boolean }[];
  tests?: {
    available: boolean;
    total?: number;
    passed?: number;
    failed?: number;
    files?: { name: string; passed: number; total: number }[];
    a11y?: { name: string; ok: boolean }[];
  };
  backend_tests?: number;
}
